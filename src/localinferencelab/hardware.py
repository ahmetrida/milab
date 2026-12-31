"""Best-effort local hardware and model storage observations."""

import csv
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from .preflight import host_memory, processor_name

MIB = 1024 ** 2
GIB = 1024 ** 3


def _gpu_readings() -> tuple[list[dict], str]:
    executable = shutil.which("nvidia-smi")
    if executable is None:
        return [], "not_found"
    try:
        result = subprocess.run(
            [executable, "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"],
            check=True, capture_output=True, text=True, timeout=2,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        readings = []
        incomplete = False
        for row in csv.reader(result.stdout.splitlines(), skipinitialspace=True):
            if len(row) != 3:
                incomplete = True
                continue
            name, total, free = (part.strip() for part in row)
            if (not name or not name.isprintable() or len(name) > 160
                    or not all(0 < len(value) <= 10 and value.isascii() and value.isdecimal()
                               for value in (total, free))
                    or not 0 < int(total) * MIB < 2**53 or int(free) > int(total)):
                incomplete = True
                continue
            readings.append({"name": name, "total": int(total) * MIB, "free": int(free) * MIB})
        if not readings:
            return [], "unavailable"
        return readings, "partial" if incomplete else "reported"
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error):
        return [], "error"


def gpu_memory() -> list[dict]:
    return _gpu_readings()[0]


def _group_memory() -> dict | None:
    """Observe the current Linux cgroup v2 separately from physical memory.

    Usage includes reclaimable cache. Ollama can belong to a different group.
    """
    if not sys.platform.startswith("linux"):
        return None
    try:
        lines = Path("/proc/self/cgroup").read_text(encoding="utf-8").splitlines()
        group = next((line[3:] for line in lines if line.startswith("0::/")), None)
        if group is None or ".." in Path(group).parts:
            return None
        root = Path("/sys/fs/cgroup")
        path = root / group.lstrip("/")
        cap = (path / "memory.max").read_text(encoding="ascii").strip()
        if cap == "max":
            return None
        limit = int(cap)
        usage = int((path / "memory.current").read_text(encoding="ascii"))
        if 0 < limit < 2**53 and 0 <= usage < 2**53:
            return {"limit": limit, "usage": usage}
    except (OSError, ValueError):
        pass
    return None


def machine_snapshot() -> dict:
    total, available = host_memory()
    gpus, status = _gpu_readings()
    return {
        "os": platform.system(), "machine": platform.machine(), "cpu": processor_name(),
        "ram_total": total, "ram_available": available, "group_memory": _group_memory(),
        "gpus": gpus, "gpu_status": status,
    }


def model_disk_free() -> int | None:
    """Check the inherited Ollama path or the default model location as an estimate."""
    try:
        configured = os.environ.get("OLLAMA_MODELS")
        path = Path(configured).expanduser() if configured else Path.home() / ".ollama" / "models"
        if not path.is_absolute():
            return None
        while not path.exists() and path.parent != path:
            path = path.parent
        if not path.is_dir():
            return None
        return shutil.disk_usage(path).free
    except (OSError, RuntimeError, ValueError):
        return None


def size_label(byte_count: int | None) -> str:
    if byte_count is None:
        return "Unavailable"
    if byte_count >= GIB:
        return f"{byte_count / GIB:.1f} GiB"
    return f"{byte_count / MIB:.0f} MiB"
