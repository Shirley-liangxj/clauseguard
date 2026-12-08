"""Strip web_fetch header + page-nav boilerplate from a raw contract sample.

Keeps the document title and the body (from the 'Published' line onward),
drops the 'Fetched ...' / 'External web content follows' header lines and the
giant navigation/menu line that web_fetch captured at the top.
"""
import sys
from pathlib import Path

def clean(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    # Locate the first "Published" line; keep from there. If absent, keep all
    # but the standard 4-line web_fetch header.
    start = None
    for i, ln in enumerate(lines):
        if ln.strip().startswith("Published:"):
            start = i
            break
    if start is None:
        # Fallback: drop the standard header (Fetched..., blank, External..., blank)
        start = 4
    keep = lines[start:]
    out = "\n".join(keep).rstrip() + "\n"
    path.write_text(out, encoding="utf-8")
    print(f"{path.name}: {len(lines)} lines -> {len(keep)} lines, "
          f"{len(out.encode('utf-8'))} bytes")

if __name__ == "__main__":
    for arg in sys.argv[1:]:
        clean(Path(arg))
