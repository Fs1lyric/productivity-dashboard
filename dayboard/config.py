"""Where dayboard reads from and writes to. Every path can be overridden with an env var (tests and CI use that)."""
import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo


def _local_tz_name() -> str:
    if os.environ.get("DAYBOARD_TZ"):
        return os.environ["DAYBOARD_TZ"]
    real = os.path.realpath("/etc/localtime")
    if "zoneinfo/" in real:
        return real.split("zoneinfo/", 1)[1]
    return "UTC"


def _path(env: str, default: Path) -> Path:
    return Path(os.environ[env]).expanduser() if os.environ.get(env) else default


@dataclass
class Config:
    tz_name: str
    day_start_hour: int
    port: int
    calendio_db: Path
    wellbeing_dir: Path
    todo_dir: Path
    repos_root: Path
    data_dir: Path
    config_dir: Path
    claude_cmd: str

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.tz_name)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "dayboard.db"

    @property
    def goals_file(self) -> Path:
        return self.config_dir / "goals.md"

    @property
    def rules_file(self) -> Path:
        return self.config_dir / "rules.md"

    @classmethod
    def from_env(cls) -> "Config":
        home = Path.home()
        state = _path("XDG_STATE_HOME", home / ".local/state")
        share = _path("XDG_DATA_HOME", home / ".local/share")
        conf = _path("XDG_CONFIG_HOME", home / ".config")
        return cls(
            tz_name=_local_tz_name(),
            day_start_hour=int(os.environ.get("DAYBOARD_DAY_START", "4")),
            port=int(os.environ.get("DAYBOARD_PORT", "5292")),
            calendio_db=_path("DAYBOARD_CALENDIO_DB", share / "calendio/cal.db"),
            wellbeing_dir=_path("DAYBOARD_WELLBEING_DIR", state / "fluidity/wellbeing"),
            todo_dir=_path("DAYBOARD_TODO_DIR", home / "notes/checklists"),
            repos_root=_path("DAYBOARD_REPOS_ROOT", home / "Projects"),
            data_dir=_path("DAYBOARD_DATA_DIR", share / "dayboard"),
            config_dir=_path("DAYBOARD_CONFIG_DIR", conf / "dayboard"),
            claude_cmd=os.environ.get("DAYBOARD_CLAUDE", "claude"),
        )
