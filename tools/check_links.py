"""Check that every link to a file inside the site points at a file that exists.

Usage:
    python tools/check_links.py

Looks at each Markdown link and image in docs/ whose target is a relative
path (not http:, mailto: or #anchor), and exits with an error listing any
target that is missing. The publish workflow runs it before building, because
Zensical's --strict mode doesn't yet flag broken links (checked with 0.1.7).
"""

import re
import sys
import urllib.parse
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


def main() -> int:
    broken = []
    for md in sorted(DOCS.rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        for m in LINK.finditer(text):
            target = m.group(1)
            if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
                continue
            path = urllib.parse.unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not path:
                continue
            resolved = (DOCS / path.lstrip("/")) if path.startswith("/") else (md.parent / path)
            if not resolved.exists():
                line = text.count("\n", 0, m.start()) + 1
                broken.append(f"{md.relative_to(DOCS.parent).as_posix()}:{line}: {target}")
    if broken:
        print("Broken links:")
        print("\n".join(f"  {b}" for b in broken))
        return 1
    print("Links OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
