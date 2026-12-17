"""Download the file behind every Google Drive link in the inventory.

Usage:
    python tools/fetch_pdfs.py [inventory/document-index.csv] [--force]

- PDFs are saved to docs/pdf/<short-name>.pdf, which the site serves as /pdf/<short-name>.pdf.
- Google Docs and Slides are exported as PDF.
- Anything else (Word, PowerPoint, ...) is saved to source/drive-downloads/,
  which is not committed, so it can be converted to PDF later.
- Files already downloaded are skipped unless --force is given.
- Writes inventory/pdf-files.csv: one row per unique Drive file, with the
  short name, the file name in Drive, the type, the size and the result.

The short names come from the title on the document index page (the longest
title when a file is listed more than once), or from NAME_OVERRIDES below.
Once published, a name must not change: links will point at it.
"""

import csv
import io
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF_DIR = ROOT / "docs" / "pdf"
OTHER_DIR = ROOT / "source" / "drive-downloads"
MANIFEST = ROOT / "inventory" / "pdf-files.csv"

# drive_id -> short name, where the title on the index page makes a poor name.
# No dates in names: a newer edition keeps the same name.
NAME_OVERRIDES: dict[str, str] = {
    "1nPmmXwlnJU8TmLtyU70WfL2zewV5L_cb": "operations-and-maintenance-manual-exemplar",
    "1zeiO1Q053h0DTCeCr-jSw2ebNcL7b8rS": "powerclamp-3-user-manual",
    "1r9GF0B18v68u_0_yHonlVaxxquyRr-rS": "automatic-valves-case-study",
    "1mbR0XC2ksMhNcj16qMjZBtvKox22m80t": "mohari-village-nepal-50000-hour-report",
    "1lVp1lsmbuBpXHHI66kSkTm93tJjY1Fjz": "imaki-village-tanna-island",
    "14tQMj8ty87Hrv60cYVXxVyfnzmkkONSX": "victron-easysolar-5kva-guide",
    "11WxGurGdYN082Lbx0FZLSTf6SM-woKUg": "5kva-stackable-inverter-charger-guide",
    "11r_FalyhJPxKxHEeqcz3GtJTTFk7Tt1M": "5kw-inverter-charger-guide",
    "0BzVDBix3S_qbc2s3NHBvM2FDRkk": "trg-automatic-valves-real-world-example",
    "0BzVDBix3S_qbZ3ZLZ1VBRmpqMWc": "trg-automatic-valves-intern-project",
    "0BzVDBix3S_qbVlV6SEdJVGhZVXc": "plt-case-study-1",
    "0BzVDBix3S_qbSm9KVllXX2xicGs": "plt-case-study-2",
    "0BzVDBix3S_qbUUVxQ1VfOHBVdG8": "plt-case-study-3",
    "0BzVDBix3S_qbM1VYS0dBajl5NEE": "plt-case-study-4",
    "0BzVDBix3S_qbNHRlSEJyS2RkX2c": "plt-case-study-5",
    "0BzVDBix3S_qbdmh4VjhEdkxsaTg": "plt-case-study-6",
    "0BzVDBix3S_qbUzF3em9uMGhzZkU": "plt-case-study-7",
    "1LVXAWfcVz2MJ1d_oGH9rgf4Rm6NGluPb": "plt-case-study-8",
    "1uxy2UcwJxbOyjc6YlOJHB63vSLNGN14W": "plt-case-study-9",
    "1wAgo8kJheuKOhW63D4ePj1YGq_kq8lCR": "plt-case-study-10",
    "0BzVDBix3S_qbX2JuenI3LWpMRmM": "trg-case-study-1",
    "0BzVDBix3S_qbSU5Mc0hHMTA0dGs": "lh-case-study-1",
    "0BzVDBix3S_qbMHJSOG40bE1hUVQzQmdVaEY3TzFRcndMckRV": "lh-case-study-2",
    "0BzVDBix3S_qbYXdYQjNabW9xeW8": "community-mini-grid-vanuatu-eden-tehan",
    "0BzVDBix3S_qbTE5IbU1JNngzQ2M": "besi-village-solomon-islands",
    "1mv_eDXCYQrNEv1Hzh13m97VjUwIp-2gB": "pce-overview-and-selection-guide",
}

MAX_SLUG = 60
previous: dict[str, dict] = {}  # the last run's manifest rows, by drive id
USER_AGENT = "Mozilla/5.0 (manuals-inventory script)"


def slugify(title: str) -> str:
    s = title.lower().replace("&", " and ").replace("’", "").replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > MAX_SLUG:
        s = s[:MAX_SLUG].rsplit("-", 1)[0]
    return s


def load_changes() -> dict[str, dict]:
    """inventory/changes.csv: Drive files to fetch from elsewhere, or to drop."""
    path = ROOT / "inventory" / "changes.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {r["drive_id"]: r for r in csv.DictReader(f)}


def load_items(inventory: Path) -> list[dict]:
    """One item per unique Drive id, in the order first seen."""
    changes = load_changes()
    items: dict[str, dict] = {}
    with inventory.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["kind"] not in ("drive-file", "google-doc/slides"):
                continue
            did = row["drive_id"]
            item = items.setdefault(did, {"drive_id": did, "titles": [], "urls": []})
            item["titles"].append(row["title"].strip(" -"))
            item["urls"].append(row["url"])
            item.setdefault("kind", row["kind"])
    out = list(items.values())
    used: set[str] = set()
    for item in out:
        title = max(item["titles"], key=len)
        item["title"] = title
        name = NAME_OVERRIDES.get(item["drive_id"]) or slugify(title)
        base, n = name, 2
        while name in used:
            name, n = f"{base}-{n}", n + 1
        used.add(name)
        item["name"] = name
        item["resourcekey"] = ""
        for url in item["urls"]:
            rk = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("resourcekey")
            if rk:
                item["resourcekey"] = rk[0]
        item["is_folder"] = any("folderview" in u or "/folders/" in u for u in item["urls"])
        change = changes.get(item["drive_id"], {})
        item["fetch_id"] = change["value"] if change.get("action") == "replace" else item["drive_id"]
        item["superseded"] = change.get("action") == "superseded"
    return out


def fetch(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=300) as resp:
        data = resp.read()
        disp = resp.headers.get("Content-Disposition", "")
    m = re.search(r"filename\*=UTF-8''([^;]+)", disp)
    if m:
        name = urllib.parse.unquote(m.group(1))
    else:
        m = re.search(r'filename="([^"]+)"', disp)
        name = m.group(1) if m else ""
        try:  # the header arrives as Latin-1; Drive sends UTF-8 bytes
            name = name.encode("latin-1").decode("utf-8")
        except UnicodeError:
            pass
    return data, name


def sniff(data: bytes) -> str:
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:2] == b"PK":
        try:
            names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        except zipfile.BadZipFile:
            return "zip"
        if any(n.startswith("word/") for n in names):
            return "docx"
        if any(n.startswith("ppt/") for n in names):
            return "pptx"
        if any(n.startswith("xl/") for n in names):
            return "xlsx"
        return "zip"
    if data[:8] == bytes.fromhex("D0CF11E0A1B11AE1"):
        return "doc"  # old Office format: .doc, .ppt or .xls
    head = data[:500].lstrip().lower()
    if head.startswith(b"<!doctype html") or head.startswith(b"<html"):
        return "html"
    return "unknown"


def candidate_urls(item: dict) -> list[str]:
    did = item["fetch_id"]
    if item["kind"] == "google-doc/slides":
        return [f"https://docs.google.com/presentation/d/{did}/export/pdf"]
    rk = f"&resourcekey={item['resourcekey']}" if item["resourcekey"] else ""
    return [
        f"https://drive.usercontent.google.com/download?id={did}&export=download&confirm=t{rk}",
        # Google-native files can't be downloaded, only exported.
        f"https://docs.google.com/document/d/{did}/export?format=pdf",
        f"https://docs.google.com/presentation/d/{did}/export/pdf",
        f"https://docs.google.com/spreadsheets/d/{did}/export?format=pdf",
    ]


def existing(item: dict) -> Path | None:
    pdf = PDF_DIR / f"{item['name']}.pdf"
    if pdf.exists():
        return pdf
    for p in OTHER_DIR.glob(f"{item['name']}.*"):
        return p
    return None


def process(item: dict, force: bool) -> dict:
    row = {
        "drive_id": item["drive_id"],
        "title": item["title"],
        "file": "",
        "drive_name": "",
        "type": "",
        "bytes": "",
        "result": "",
    }
    if item["is_folder"]:
        row["result"] = "skipped: a folder, not a file"
        return row
    if item["superseded"]:
        old = PDF_DIR / f"{item['name']}.pdf"
        if old.exists():
            old.unlink()
        row["result"] = "superseded: see inventory/changes.csv"
        return row
    found = None if force else existing(item)
    if found:
        before = previous.get(item["drive_id"], {})
        row.update(file=found.relative_to(ROOT).as_posix(), type=found.suffix[1:],
                   drive_name=before.get("drive_name", ""),
                   bytes=found.stat().st_size, result="already downloaded")
        return row
    errors = []
    for url in candidate_urls(item):
        try:
            data, drive_name = fetch(url)
        except urllib.error.HTTPError as e:
            errors.append(f"HTTP {e.code}")
            continue
        except Exception as e:  # network trouble: report it, carry on
            errors.append(type(e).__name__)
            continue
        kind = sniff(data)
        if kind in ("html", "unknown"):
            errors.append(kind)
            continue
        if kind == "doc" and drive_name:
            kind = drive_name.rsplit(".", 1)[-1].lower() or kind
        if kind == "pdf":
            path = PDF_DIR / f"{item['name']}.pdf"
        else:
            OTHER_DIR.mkdir(parents=True, exist_ok=True)
            path = OTHER_DIR / f"{item['name']}.{kind}"
        path.write_bytes(data)
        row.update(file=path.relative_to(ROOT).as_posix(), drive_name=drive_name,
                   type=kind, bytes=len(data), result="downloaded")
        return row
    row["result"] = "failed: " + ", ".join(errors)
    return row


def main(argv: list[str]) -> int:
    force = "--force" in argv
    args = [a for a in argv if not a.startswith("--")]
    inventory = Path(args[0]) if args else ROOT / "inventory" / "document-index.csv"
    items = load_items(inventory)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    if MANIFEST.exists():  # keep what an earlier run learnt about files it won't fetch again
        with MANIFEST.open(encoding="utf-8", newline="") as f:
            previous.update({r["drive_id"]: r for r in csv.DictReader(f)})

    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda it: process(it, force), items))

    with MANIFEST.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    pdf_bytes = sum(int(r["bytes"]) for r in rows if r["type"] == "pdf")
    other = [r for r in rows if r["file"] and r["type"] != "pdf"]
    bad = [r for r in rows if not r["file"]]
    print(f"{len(rows)} unique Drive items")
    print(f"PDFs: {sum(r['type'] == 'pdf' for r in rows)}, total {pdf_bytes / 1e6:.1f} MB")
    print(f"Other files (to convert): {len(other)}")
    for r in other:
        print(f"  {r['type']:5} {r['file']}")
    print(f"Not downloaded: {len(bad)}")
    for r in bad:
        print(f"  {r['title']}: {r['result']}")
    print(f"Manifest: {MANIFEST.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
