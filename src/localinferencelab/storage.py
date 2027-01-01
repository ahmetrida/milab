"""Private files and stable timestamps shared by the local SQLite stores."""

from datetime import datetime, timezone
import os
from pathlib import Path
import stat


def ensure_database(path: Path) -> None:
    """Create a private regular file without following existing links."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("History database must be a regular file without links.")
    else:
        os.close(descriptor)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
