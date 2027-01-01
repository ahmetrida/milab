"""Create five failed preflight records in an empty, test-owned directory only."""

import os
from pathlib import Path
import tempfile

from localinferencelab.history import History, default_history_path, utc_now


def create() -> None:
    root = Path.cwd().resolve()
    if (root.parent != Path(tempfile.gettempdir()).resolve() or not root.name.startswith("meridian-history-")
            or any(root.iterdir())):
        raise RuntimeError("The history fixture needs its own empty temporary profile.")
    for key in ("HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_DATA_HOME"):
        os.environ[key] = str(root)
    path = default_history_path()
    if not path.resolve().is_relative_to(root):
        raise RuntimeError("Refusing to write outside the test profile.")
    store = History(path)
    for _ in range(5):
        key = store.start({"model": "unavailable:local", "created_at": utc_now(), "prompt_count": 1,
                           "repeats": 3, "engine": "ollama", "model_identity": "unavailable"})
        store.finish(key, "failed", "The test runtime was unavailable.")


if __name__ == "__main__":
    create()
