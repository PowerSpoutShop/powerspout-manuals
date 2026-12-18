"""Download the Word master of each PDF into source/word/ (never committed).

Usage:
    python -I tools/fetch_word.py [--force]

Reads source/word/word-files.csv, the private list matching each PDF to its
Word master in Drive (word_id, word_title, word_modified, word_owner ...). It
lives in source/ because it names private Drive files and their owners.

Files shared by link download directly. Private files are fetched with rclone,
signed in to Google as the person running it (a read-only remote named
"gdrive": `rclone config create gdrive drive scope=drive.readonly`). Without
rclone, they are listed in source/word/download-by-hand.md with their Drive
links, to download by hand and save under the name shown.
Writes the result of each into the `fetched` column of word-files.csv.
"""

import csv
import glob
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORD = ROOT / "source" / "word"
LIST = WORD / "word-files.csv"
BY_HAND = WORD / "download-by-hand.md"
USER_AGENT = "Mozilla/5.0 (manuals-inventory script)"


def fetch(word_id: str, resourcekey: str) -> bytes | None:
    rk = f"&resourcekey={resourcekey}" if resourcekey else ""
    url = f"https://drive.usercontent.google.com/download?id={word_id}&export=download&confirm=t{rk}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = resp.read()
    except Exception:
        return None
    return data if data[:2] == b"PK" else None  # a .docx is a zip; anything else is a sign-in page


def find_rclone() -> str | None:
    """rclone on PATH, or where winget puts it (PATH may not be refreshed yet)."""
    found = shutil.which("rclone")
    if found:
        return found
    pattern = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Rclone.Rclone_*\rclone-*\rclone.exe")
    hits = sorted(glob.glob(pattern))
    return hits[-1] if hits else None


def rclone_fetch(rclone: str, word_id: str, target: Path) -> bool:
    """Copy one Drive file by id to target, signed in through the 'gdrive' remote."""
    result = subprocess.run([rclone, "backend", "copyid", "gdrive:", word_id, str(target)],
                            capture_output=True, text=True)
    return result.returncode == 0 and target.exists() and target.read_bytes()[:2] == b"PK"


def main(argv: list[str]) -> int:
    rclone = find_rclone()
    if rclone:
        remotes = subprocess.run([rclone, "listremotes"], capture_output=True, text=True).stdout
        if "gdrive:" not in remotes.split():
            rclone = None
    force = "--force" in argv
    with LIST.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    by_hand = []
    for r in rows:
        if not r["word_id"]:
            r["fetched"] = ""
            continue
        target = WORD / r["word_file"]
        if target.exists() and not force:
            r["fetched"] = "already here"
            continue
        data = fetch(r["word_id"], r.get("resourcekey", ""))
        if data:
            target.write_bytes(data)
            r["fetched"] = "downloaded"
        elif rclone and rclone_fetch(rclone, r["word_id"], target):
            r["fetched"] = "downloaded (rclone)"
        else:
            r["fetched"] = "private: download by hand"
            rk = f"?resourcekey={r['resourcekey']}" if r.get("resourcekey") else ""
            by_hand.append(f"| [{r['word_title']}](https://drive.google.com/file/d/{r['word_id']}/view{rk}) "
                           f"| {r['word_owner']} | {r['word_modified']} | `{r['word_file']}` |")
        print(f"{r['fetched']:28} {r['word_file']}")

    fields = list(rows[0].keys())
    if "fetched" not in fields:
        fields.append("fetched")
    with LIST.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    lines = ["# Word files to download by hand", "",
             "These are private in Drive, so the script can't fetch them.",
             "Open each link, choose File → Download, and save it into `source/word/` under the name in the last column.",
             "Then run `python -I tools/fetch_word.py` again to update the list.", "",
             "| Word file in Drive | Owner | Last changed | Save as |", "|---|---|---|---|", *by_hand, ""]
    BY_HAND.write_text("\n".join(lines), encoding="utf-8")
    got = sum(1 for r in rows if r.get("fetched", "").startswith(("downloaded", "already")))
    print(f"\nWord files here: {got} of {sum(1 for r in rows if r['word_id'])}. "
          f"To download by hand: {len(by_hand)} (see {BY_HAND.relative_to(ROOT).as_posix()})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
