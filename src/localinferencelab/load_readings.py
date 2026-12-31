"""Optional local host observations around measured desktop calls. No process enumeration."""

import ctypes
import math
from pathlib import Path
import statistics
import sys

from .evidence import is_measured
from .hardware import byte_count
from .preflight import host_memory

SOURCE = "host-request-v1"


def linux_times(line: str) -> tuple[int, int] | None:
    fields = line.split()
    if (len(fields) < 9 or fields[0] != "cpu"
            or any(not field.isdecimal() for field in fields[1:9])):
        return None
    # The guest counters appear again in user/nice. Treat iowait as non-busy.
    ticks = list(map(int, fields[1:9]))
    return sum(ticks), ticks[3] + ticks[4]


def cpu_times() -> tuple[int, int] | None:
    """Return cumulative total and idle time in platform-native units."""
    try:
        if sys.platform.startswith("linux"):
            with Path("/proc/stat").open(encoding="ascii") as src:
                return linux_times(src.readline(1024))
        if sys.platform == "win32":
            idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
            if ctypes.windll.kernel32.GetSystemTimes(
                ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
            ):
                # On Windows kernel time includes idle time.
                return kernel.value + user.value, idle.value
    except (AttributeError, OSError, ValueError):
        pass
    return None


def cpu_percent(start: tuple[int, int] | None, end: tuple[int, int] | None) -> float | None:
    if start is None or end is None:
        return None
    total, idle = end[0] - start[0], end[1] - start[1]
    if total <= 0 or not 0 <= idle <= total or start[1] > start[0] or end[1] > end[0]:
        return None
    return 100 * (total - idle) / total


def after_request(start: tuple[int, int] | None) -> dict:
    percent = cpu_percent(start, cpu_times())
    # macOS currently exposes only the total via a subprocess. Never spawn one per request.
    available = host_memory()[1] if sys.platform.startswith("linux") or sys.platform == "win32" else None
    return {"source": SOURCE, "busy_percent": percent, "available_ram": available}


def load_summary(report: dict) -> dict | None:
    """Validate stored observations and summarise only completed measured requests."""
    if report.get("observe_runtime") is not True:
        return None
    cpus, ram = [], []
    seen = 0
    for sample in report.get("samples", []):
        if not is_measured(sample) or sample.get("status") != "complete":
            continue
        row = sample.get("host_reading")
        if not isinstance(row, dict) or row.get("source") != SOURCE:
            continue
        seen += 1
        cpu = row.get("busy_percent")
        if type(cpu) in (float, int) and 0 <= cpu <= 100 and math.isfinite(cpu):
            cpus.append(cpu)
        free = byte_count(row.get("available_ram"))
        if free is not None:
            ram.append(free)
    if not seen:
        return None
    return {
        "cpu_intervals": len(cpus), "median_busy": statistics.median(cpus) if cpus else None,
        "ram_samples": len(ram), "lowest_available": min(ram, default=None),
    }
