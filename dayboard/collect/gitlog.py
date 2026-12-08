"""Commits made during the day, across every git repo directly under repos_root (~/claude)."""
import subprocess
from datetime import datetime
from pathlib import Path

SEP = "\x1e"


def _repo_commits(repo: Path, start: datetime, end: datetime) -> list[dict]:
    out = subprocess.run(
        ["git", "-C", str(repo), "log", "--all", "--no-merges",
         f"--since={start.isoformat()}", f"--until={end.isoformat()}",
         f"--pretty=format:{SEP}%H%x09%ct%x09%s", "--name-only"],
        capture_output=True, text=True, timeout=20,
    )
    if out.returncode != 0:
        return []
    result = []
    lo, hi = start.timestamp(), end.timestamp()
    for chunk in out.stdout.split(SEP):
        lines = [l for l in chunk.splitlines() if l.strip()]
        if not lines:
            continue
        sha, ct, subject = (lines[0].split("\t", 2) + ["", ""])[:3]
        if not ct.isdigit() or not lo <= int(ct) < hi:
            continue
        result.append({"repo": repo.name, "sha": sha[:8], "time": int(ct), "subject": subject, "files": lines[1:]})
    return result


def commits(root: Path, start: datetime, end: datetime) -> list[dict]:
    root = Path(root)
    if not root.is_dir():
        return []
    found = []
    for repo in sorted(p for p in root.iterdir() if (p / ".git").exists()):
        found.extend(_repo_commits(repo, start, end))
    found.sort(key=lambda c: c["time"])
    return found
