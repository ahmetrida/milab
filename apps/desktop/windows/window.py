"""Launch only the newly extracted process on a disposable Windows desktop."""

from contextlib import closing
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from time import monotonic, sleep

from localinferencelab.history import History

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from recovery_profile import seed

user32 = ctypes.WinDLL("user32", use_last_error=True)
visit_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [visit_type, wintypes.LPARAM]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]


def window(pid: int):
    found = []

    @visit_type
    def visit(handle, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
        if pid == owner.value and user32.IsWindowVisible(handle):
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(handle, title, len(title))
            if "Windows test build" in title.value:
                found.append(handle)
        return True

    user32.EnumWindows(visit, 0)
    return found[0] if found else None


def reached(path: Path, key: str | None):
    if not path.is_file():
        return False
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            if key is None:
                return (db.execute("SELECT count(*) FROM runs").fetchone() == (0,)
                        and path.with_name("history.sqlite3.downloads.sqlite3").is_file())
            return db.execute("SELECT status FROM runs WHERE id=?", (key,)).fetchone() == ("interrupted",)
    except sqlite3.OperationalError:
        return False


def launch(exe: Path, home: Path, history: Path, key=None):
    env = {**os.environ, "LOCALAPPDATA": str(home)}
    app = subprocess.Popen([str(exe)], env=env, cwd=home)
    try:
        deadline = monotonic() + 75
        while monotonic() < deadline:
            if app.poll() is not None:
                raise RuntimeError(f"Test window exited before opening history ({app.returncode}).")
            handle = window(app.pid)
            if handle and reached(history, key):
                if key is None:
                    subprocess.run([str(exe)], cwd=home, env=env, check=True, timeout=20)
                    if window(app.pid) != handle:
                        raise RuntimeError("The second launch lost the original test window.")
                # Send a normal close request to this exact process and window only.
                if not user32.PostMessageW(handle, 0x0010, 0, 0):
                    raise ctypes.WinError(ctypes.get_last_error())
                if app.wait(timeout=25) != 0:
                    raise RuntimeError("Desktop did not exit cleanly.")
                return
            sleep(.25)
        raise TimeoutError(f"Windows startup timed out. Window found {bool(window(app.pid))}, "
                           f"test history ready {reached(history, key)}.")
    finally:
        if app.poll() is None:
            app.terminate()
            app.wait(timeout=10)


def exercise(bundle: Path, work: Path):
    home = work / "Test profile"
    original = home / "LocalInferenceLab/history.sqlite3"
    History(original)
    untouched = original.read_bytes()
    profile = home / "MeridianValidation/LocalInferenceLab/history.sqlite3"
    exe = bundle / "Meridian.exe"
    launch(exe, home, profile)
    print("Extracted Windows executable opened a fresh profile, focused the first window and closed.", flush=True)
    # Reserve work only inside the temporary test profile and simulate an expired owner.
    key = seed(History(profile))
    with closing(sqlite3.connect(profile)) as db, db:
        db.execute("UPDATE runs SET heartbeat=0 WHERE id=?", (key,))
    launch(exe, home, profile, key)
    with closing(sqlite3.connect(profile)) as db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("The reopened profile failed its integrity check.")
        if db.execute("SELECT count(*) FROM trials WHERE run_id=?", (key,)).fetchone() != (2,):
            raise ValueError("Saved trials changed after restart.")
    if original.read_bytes() != untouched or list(original.parent.iterdir()) != [original]:
        raise ValueError("A validation launch touched the ordinary history folder.")
    print("Windows restart recovered two committed trials and left ordinary history intact.", flush=True)
