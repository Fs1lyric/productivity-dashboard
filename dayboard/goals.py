"""Goals live in a small markdown file (~/.config/dayboard/goals.md). This tags the day's activity with them."""
import re
from dataclasses import dataclass, field


@dataclass
class Goal:
    id: str
    title: str
    color: str = "#adb5bd"
    keywords: list[str] = field(default_factory=list)
    apps: list[str] = field(default_factory=list)
    repos: list[str] = field(default_factory=list)
    exts: list[str] = field(default_factory=list)
    metric: str | None = None

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "color": self.color, "metric": self.metric}


def _pattern(words: list[str]) -> re.Pattern | None:
    words = [w for w in words if w]
    if not words:
        return None
    alts = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"(?<![a-z0-9])(?:{alts})(?![a-z0-9])")


class Goals:
    def __init__(self, items: list[Goal]):
        self.items = items
        self._kw = [(g.id, _pattern(g.keywords)) for g in items]

    def get(self, gid: str) -> Goal | None:
        return next((g for g in self.items if g.id == gid), None)

    def ids(self) -> list[str]:
        return [g.id for g in self.items]

    def tag(self, text: str) -> str | None:
        low = (text or "").lower()
        for gid, pat in self._kw:
            if pat and pat.search(low):
                return gid
        return None

    def app_goals(self, app: str) -> list[str]:
        """Every goal that lists this app. A terminal can serve Python and C++ alike."""
        app = app.lower()
        return [g.id for g in self.items if app in g.apps]

    def tag_app(self, app: str) -> str | None:
        """The goal an app serves on its own, outside any block. None when no goal or several goals claim it."""
        found = self.app_goals(app)
        return found[0] if len(found) == 1 else None

    def tag_commit(self, repo: str, files: list[str]) -> str | None:
        for g in self.items:
            if repo.lower() in g.repos:
                return g.id
        counts: dict[str, int] = {}
        for f in files:
            ext = f.rsplit(".", 1)[-1].lower() if "." in f else ""
            for g in self.items:
                if ext and ext in g.exts:
                    counts[g.id] = counts.get(g.id, 0) + 1
                    break
        if not counts:
            return None
        return max(counts, key=lambda gid: (counts[gid], -self.ids().index(gid)))


def parse_goals(text: str) -> Goals:
    items: list[Goal] = []
    cur: dict | None = None

    def flush():
        if cur and cur.get("id"):
            items.append(Goal(
                id=cur["id"], title=cur["title"], color=cur.get("color", "#adb5bd"),
                keywords=cur.get("keywords", []), apps=cur.get("apps", []),
                repos=cur.get("repos", []), exts=cur.get("exts", []), metric=cur.get("metric") or None,
            ))

    for line in text.splitlines():
        if line.startswith("## "):
            flush()
            cur = {"title": line[3:].strip()}
            continue
        if cur is None or ":" not in line:
            continue
        key, _, val = line.partition(":")
        key, val = key.strip().lower(), val.strip()
        if key in ("keywords", "apps", "repos", "exts"):
            cur[key] = [v.strip().lower().lstrip(".") for v in val.split(",") if v.strip()]
        elif key in ("id", "color", "metric"):
            cur[key] = val
    flush()
    return Goals(items)
