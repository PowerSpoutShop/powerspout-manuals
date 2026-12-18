"""Build the document list pages in docs/ from the inventory.

Usage:
    python tools/build_pages.py

Reads inventory/document-index.csv (every link on the old index page) and
inventory/pdf-files.csv (what tools/fetch_pdfs.py downloaded), and writes one
Markdown page per entry in PAGES below. The pages it writes are overwritten
every run: change the inventory or this script, not the pages.

Hand-written pages (the home page, converted manuals) are not touched.
"""

import csv
import hashlib
import html
import re
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

# page file -> (page title, [(section on the old index page, heading here)])
PAGES = {
    "turbines.md": ("Turbine install & maintenance", [
        ("Turbine Manuals (Essential For Both User & Installer)", "Turbine manuals (for both user and installer)"),
        ("Unboxing Documents (2 Page Vital Reminders)", "Unboxing documents (2-page vital reminders)"),
        ("Installer Checklists", "Installer checklists"),
        ("Turbine Operation & Maintenance", "Operation & maintenance"),
    ]),
    "planning.md": ("Planning a system", [
        ("Planning Your Powerspout Micro-Hydro System", "Planning your PowerSpout micro-hydro system"),
    ]),
    "electrical.md": ("Electrical system", [
        ("Technical Guides To Electrical System Design & Installation", "Electrical system design & installation"),
        ("Approved MPPT Charge Controller Guides", "Approved MPPT charge controllers"),
        ("Approved GTI (Grid Tied Inverter) Guides", "Approved grid-tied inverters (GTI)"),
        ("Approved Hybrid PCE Guides", "Approved hybrid PCE"),
        ("DIY Hybrid PCE Guides", "DIY hybrid PCE"),
    ]),
    "case-studies.md": ("Case studies", [
        ("PowerSpout Case Studies", "Case studies"),
        ("Automatic Valves", "Automatic valves"),
        ("PowerSpout Turbines Used With Pumps", "PowerSpout turbines used with pumps"),
    ]),
    "react-pump.md": ("React Pump", [
        ("React Pump (Formerly SHP-Triplex - Rebranded Aug. 2020)", "React Pump documents (formerly SHP-Triplex)"),
        ("Installation", "Installation videos"),
        ("Service", "Service videos"),
    ]),
    "videos.md": ("Videos", [
        ("Installations", "PLT installed examples"),
        ("PLT", "PLT"),
        ("TRG", "TRG"),
        ("LH", "LH"),
        ("Older PLT Videos", "Older PLT videos"),
        ("Smart Drive & General Interest", "Smart Drive"),
        ("General Interest", "General interest"),
    ]),
    "articles.md": ("Articles & presentations", [
        ("General Micro Hydro Articles", "Micro-hydro articles"),
        ("Presentations", "Presentations"),
        ("DIY Applications of Smart Drives", "DIY applications of Smart Drives"),
    ]),
    "reference.md": ("Company & compliance", [
        ("PowerSpout Reference Documents", "Reference documents"),
        ("PowerSpout Compliance Documents", "Compliance"),
        ("PowerSpout Environmental Documents", "Environmental"),
        ("Newsletters", "Newsletters"),
    ]),
}

# Pages that show their YouTube videos as a grid of thumbnails, not a list.
# Clicking a tile (or any YouTube link on the site) plays it in a pop-up
# player: docs/js/videos.js.
GRID_PAGES = {"videos.md", "react-pump.md"}

# Sections of the old index page that aren't shown as sections here. This is
# a reference site, not a news feed. Every link in them must appear on some
# page, either because it's listed in another section too, or through PLACE.
RETIRED_SECTIONS = ["New Release Documents", "New Release"]

# Links only found in a retired section: drive id or url -> (page, heading).
PLACE = {
    "1nPmmXwlnJU8TmLtyU70WfL2zewV5L_cb": ("turbines.md", "Operation & maintenance"),
    "1zeiO1Q053h0DTCeCr-jSw2ebNcL7b8rS": ("electrical.md", "Electrical system design & installation"),
    "https://water-to-wire.blogspot.com/": ("case-studies.md", "Case studies"),
    "1mbR0XC2ksMhNcj16qMjZBtvKox22m80t": ("case-studies.md", "Case studies"),
    "1cYofk5XvdrKSXxwwD10qEfrydvreA9ti": ("reference.md", "Environmental"),
    "http://reactpump.com": ("react-pump.md", "React Pump documents (formerly SHP-Triplex)"),
    "https://www.reactpump.com/_files/ugd/9a3592_5d4584095b5f408fa06f45db71163f61.pdf":
        ("react-pump.md", "React Pump documents (formerly SHP-Triplex)"),
}

MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
MONTH_NAMES = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DATE_RE = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*(\d{4}|\d{2})(?!\d)",
    re.IGNORECASE)


def edition(drive_name: str) -> str:
    """Month and year from a Drive file name such as 'PS PLT install manual Nov 18.pdf'."""
    m = DATE_RE.search(drive_name)
    if not m:
        return ""
    year = int(m.group(2))
    if year < 100:
        year += 2000
    return f"{MONTH_NAMES[MONTHS[m.group(1)[:3].lower()] - 1]} {year}"


def clean_title(title: str) -> str:
    return title.replace("▶", "").strip(" -")


def size(n: str) -> str:
    b = int(n)
    return f"{b / 1e6:.1f} MB" if b >= 1e6 else f"{round(b / 1e3)} kB"


def key_of(r: dict) -> str:
    return r["drive_id"] or r["url"]


def load_changes() -> dict[str, dict]:
    """inventory/changes.csv: Drive files fetched from elsewhere, or superseded."""
    path = ROOT / "inventory" / "changes.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {r["drive_id"]: r for r in csv.DictReader(f)}


CHANGES = load_changes()


def render(r: dict, files: dict, title: str | None = None) -> str | None:
    """One list line for a link, or None if the link is broken."""
    change = CHANGES.get(r["drive_id"]) if r["drive_id"] else None
    if change and change["action"] == "superseded":
        # replaced by a page on the store: link there instead
        return f"- :material-open-in-new: [{change['title']}]({change['value']})"
    text = title or clean_title(r["title"])
    if r["kind"] == "video":
        return f"- :fontawesome-brands-youtube:{{ .yt }} [{text}]({r['url']})"
    if r["kind"] == "external":
        return f"- :material-open-in-new: [{text}]({r['url']})"
    info = files.get(r["drive_id"], {})
    if info.get("type") == "pdf":
        name = Path(info["file"]).name
        meta = " · ".join(x for x in (edition(info["drive_name"]), size(info["bytes"])) if x)
        return f"- :material-file-pdf-box: [{text}](pdf/{name}) <small>{meta}</small>"
    if info.get("result", "").startswith("failed"):
        return None  # the Drive link is broken: leave it out
    # a folder, or a file not yet in PDF form
    return f"- :material-google-drive: [{text}]({r['url']}) <small>Google Drive</small>"


def youtube_id(url: str) -> str | None:
    """The video id of a YouTube link, or None (a playlist, or not YouTube)."""
    u = urllib.parse.urlsplit(url)
    host = u.hostname or ""
    if host == "youtu.be":
        return u.path.strip("/").split("/")[0] or None
    if host.endswith("youtube.com") and u.path == "/watch":
        return (urllib.parse.parse_qs(u.query).get("v") or [None])[0]
    return None


def is_playlist(url: str) -> bool:
    u = urllib.parse.urlsplit(url)
    return (u.hostname or "").endswith("youtube.com") and u.path == "/playlist"


TILE = "<a class=\"vtile"


def tile(r: dict, title: str | None = None) -> str:
    """One thumbnail tile for a YouTube link, for the pages in GRID_PAGES."""
    text = html.escape(title or clean_title(r["title"]))
    url = html.escape(r["url"])
    vid = youtube_id(r["url"])
    if vid:
        thumb = (f'<img src="https://i.ytimg.com/vi/{html.escape(vid)}/hqdefault.jpg" '
                 f'alt="" loading="lazy">')
        return (f'{TILE}" href="{url}" title="{text}">{thumb}'
                f'<span class="vtile__title"><span>{text}</span></span></a>')
    # a playlist has no single thumbnail
    return (f'{TILE} vtile--list" href="{url}" title="{text}"><span class="vtile__badge">Playlist</span>'
            f'<span class="vtile__title"><span>{text}</span></span></a>')


# Links left off the site, by url or drive id, with the reason. They stay in
# the inventory, which records the old index page as it was.
HIDE = {
    # removed from YouTube (checked 2026-12-18)
    "https://www.youtube.com/watch?v=VXRcgjssuzg&feature=youtu.be": "video deleted",
    # its owner blocks playing it on other sites, so the pop-up player can't
    # show it. Hidden until it's sorted out: see notes/next-steps.md.
    "https://youtu.be/HRTRzoDXXYo": "can't be embedded",
}


# Titles that read badly once taken out of their old section.
TITLES = {
    "http://reactpump.com": "reactpump.com",
    "https://www.reactpump.com/_files/ugd/9a3592_5d4584095b5f408fa06f45db71163f61.pdf":
        "React Pump Quick Start Guide (reactpump.com)",
    "1zeiO1Q053h0DTCeCr-jSw2ebNcL7b8rS": "PowerClamp 3 User Manual",
    "1nPmmXwlnJU8TmLtyU70WfL2zewV5L_cb": "Operations and Maintenance Manual: an example",
    "https://water-to-wire.blogspot.com/":
        "Bill's blog: 12+ years of owning a PowerSpout PLT200 turbine",
}


def entry(page: str, r: dict, files: dict, title: str | None = None) -> str | None:
    """A thumbnail tile for a video or playlist on a grid page, otherwise a
    list line (a YouTube channel link, for one, stays a list line)."""
    if key_of(r) in HIDE:
        return None
    if (page in GRID_PAGES and r["kind"] == "video"
            and (youtube_id(r["url"]) or is_playlist(r["url"]))):
        return tile(r, title)
    return render(r, files, title)


def main() -> None:
    with (ROOT / "inventory" / "document-index.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    with (ROOT / "inventory" / "pdf-files.csv").open(encoding="utf-8", newline="") as f:
        files = {r["drive_id"]: r for r in csv.DictReader(f)}

    by_section: dict[str, list[dict]] = {}
    for r in rows:
        by_section.setdefault(r["section"], []).append(r)

    used_sections = {s for _, sections in PAGES.values() for s, _ in sections}
    missing = set(by_section) - used_sections - set(RETIRED_SECTIONS)
    if missing:
        raise SystemExit(f"Sections not placed on any page: {sorted(missing)}")

    # page -> heading -> lines, and what each page already lists
    built: dict[str, dict[str, list[str]]] = {}
    seen: dict[str, set[str]] = {}
    for page, (_, sections) in PAGES.items():
        built[page] = {}
        seen[page] = set()
        for section, heading in sections:
            lines = built[page].setdefault(heading, [])
            for r in by_section.get(section, []):
                if key_of(r) in seen[page]:
                    continue
                seen[page].add(key_of(r))
                line = entry(page, r, files, TITLES.get(key_of(r)))
                if line:
                    lines.append(line)

    placed_anywhere = set().union(*seen.values())
    for section in RETIRED_SECTIONS:
        for r in by_section.get(section, []):
            k = key_of(r)
            if k in placed_anywhere:
                continue
            if k not in PLACE:
                raise SystemExit(f"'{r['title']}' ({k}) from retired section "
                                 f"'{section}' has no home: add it to PLACE")
            page, heading = PLACE[k]
            line = entry(page, r, files, TITLES.get(k))
            if line:
                built[page][heading].append(line)
            seen[page].add(k)
            placed_anywhere.add(k)

    for page, (title, _) in PAGES.items():
        # grid pages hide the (empty) left menu, so more tiles fit across
        out = ["---", "hide:", "  - navigation", "---", ""] if page in GRID_PAGES else []
        out += [
            "<!-- Generated by tools/build_pages.py from inventory/. "
            "Edit the inventory or the script, not this page. -->",
            "",
            f"# {title}",
            "",
        ]
        for heading, lines in built[page].items():
            if not lines:
                continue
            out += [f"## {heading}", ""]
            tiles = [x for x in lines if x.startswith(TILE)]
            if tiles:
                out += ['<div class="vgrid">', *tiles, "</div>", ""]
            rest = [x for x in lines if not x.startswith(TILE)]
            if rest:
                out += [*rest, ""]
        # newline="\n": the same bytes on Windows and on the Linux CI check
        (DOCS / page).write_text("\n".join(out), encoding="utf-8", newline="\n")
        print(f"docs/{page}")

    write_pdf_sitemap()
    stamp_assets()


# Our own CSS and script, as zensical.toml names them. GitHub Pages lets
# browsers keep a file for 10 minutes, so without a stamp that changes with
# the file, a visitor could get a new page with the old stylesheet.
ASSETS = ["css/extra.css", "js/videos.js"]


def stamp_assets() -> None:
    """Add ?v=<hash of the file> to each asset in zensical.toml."""
    path = ROOT / "zensical.toml"
    with path.open(encoding="utf-8", newline="") as f:
        toml = f.read()
    for asset in ASSETS:
        # the same hash on Windows (CRLF checkout) and on the Linux CI check
        data = (DOCS / asset).read_bytes().replace(b"\r\n", b"\n")
        stamp = hashlib.sha1(data).hexdigest()[:8]
        toml, n = re.subn(rf'"{re.escape(asset)}(\?v=[0-9a-f]*)?"', f'"{asset}?v={stamp}"', toml)
        if n != 1:
            raise SystemExit(f"zensical.toml should name {asset} once, found {n}")
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(toml)
    print("zensical.toml: asset stamps")


SITE_URL = "https://manuals.powerspout.com/"


def write_pdf_sitemap() -> None:
    """docs/sitemap-pdfs.xml: every PDF, so search engines index them directly.

    Zensical's own sitemap.xml lists only the web pages. robots.txt names both.
    """
    urls = [f"  <url><loc>{SITE_URL}pdf/{p.name}</loc></url>"
            for p in sorted((DOCS / "pdf").glob("*.pdf"))]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
           *urls, "</urlset>", ""]
    (DOCS / "sitemap-pdfs.xml").write_text("\n".join(xml), encoding="utf-8", newline="\n")
    print(f"docs/sitemap-pdfs.xml ({len(urls)} PDFs)")


if __name__ == "__main__":
    main()
