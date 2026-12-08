"""Reads the day's checklist from a Markdown directory. Files are named like `2026-11-9 Checklist.md` or `2026-11-24.md`."""
import re
from datetime import date
from pathlib import Path

BOX = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+(.*?)\s*$")


def find_file(directory: Path, d: date) -> Path | None:
    directory = Path(directory)
    if not directory.is_dir():
        return None
    prefixes = {f"{d.year}-{d.month}-{d.day}", d.isoformat()}
    for f in sorted(directory.glob("*.md")):
        for p in prefixes:
            rest = f.name[len(p):]
            if f.name.startswith(p) and (rest == ".md" or rest[:1] in (" ", "_", "-") and not rest[1:2].isdigit()):
                return f
    return None


def todos(directory: Path, d: date) -> dict | None:
    f = find_file(directory, d)
    if f is None:
        return None
    items = []
    for line in f.read_text(errors="replace").splitlines():
        m = BOX.match(line)
        if m and m.group(2):
            items.append({"text": m.group(2), "done": m.group(1) in "xX"})
    return {"file": f.name, "items": items}
