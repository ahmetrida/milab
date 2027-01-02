"""Launch only the newly extracted process on a disposable Windows desktop."""

from contextlib import closing
import ctypes
from ctypes import wintypes
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from time import monotonic, sleep

from localinferencelab.history import History

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
from history_profile import exact_checks, legacy_comparison
from recovery_profile import seed
from smoke import Session

user32 = ctypes.WinDLL("user32", use_last_error=True)
visit_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [visit_type, wintypes.LPARAM]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]


def window(pid: int, validation: bool):
    found = []

    @visit_type
    def visit(handle, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
        if pid == owner.value and user32.IsWindowVisible(handle):
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(handle, title, len(title))
            if "Meridian Inference Lab" in title.value and ("Windows test build" in title.value) == validation:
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


def launch(exe: Path, home: Path, history: Path, key=None, *, validation=True, review=None):
    if review and (not validation or history.exists() or review not in {"decline", "accept"}):
        raise ValueError("The package review requires a fresh disposable test profile.")
    env = {**os.environ, "LOCALAPPDATA": str(home)}
    app = subprocess.Popen([str(exe)], env=env, cwd=home)
    try:
        deadline = monotonic() + 75
        while monotonic() < deadline:
            if app.poll() is not None:
                raise RuntimeError(f"Test window exited before opening history ({app.returncode}).")
            handle = window(app.pid, validation)
            if handle and review:
                if history.exists():
                    raise RuntimeError("The test opened history before review.")
                script = Path(__file__).with_name("review.ps1")
                subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script),
                                "-Handle", str(handle), "-ProcessId", str(app.pid), "-Choice", review],
                               check=True, timeout=60, env=env)
                if review == "decline":
                    if app.wait(timeout=25) != 0 or history.parents[1].exists():
                        raise RuntimeError("Declining must close without opening the test profile.")
                    return
                review = None
                deadline = monotonic() + 75
            if handle and reached(history, key):
                if key is None:
                    subprocess.run([str(exe)], cwd=home, env=env, check=True, timeout=20)
                    if window(app.pid, validation) != handle:
                        raise RuntimeError("The second launch lost the original test window.")
                # Send a normal close request to this exact process and window only.
                if not user32.PostMessageW(handle, 0x0010, 0, 0):
                    raise ctypes.WinError(ctypes.get_last_error())
                if app.wait(timeout=25) != 0:
                    raise RuntimeError("Desktop did not exit cleanly.")
                return
            sleep(.25)
        raise TimeoutError(f"Windows startup timed out. Window found {bool(window(app.pid, validation))}, "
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
    launch(exe, home, profile, review="decline")
    launch(exe, home, profile, review="accept")
    revision = sha256((bundle / "documents/01-terms.txt").read_bytes()).hexdigest()
    receipt = profile.parents[1] / f"windows-terms-{revision}.txt"
    if receipt.read_text(encoding="ascii") != revision:
        raise ValueError("Expected the tested conditions revision in the isolated profile.")
    print("Windows terms review declined without history, then recorded the accepted revision.", flush=True)
    print("Extracted Windows executable opened a fresh profile, focused the first window and closed.", flush=True)
    # Use the extracted worker and the host's test profile. Keep both windows closed
    # while preparing the offline comparison so the two sessions never overlap.
    worker = bundle / "resources/worker/meridian-worker.exe"
    store = History(profile)
    ids = exact_checks(store)
    earlier = legacy_comparison(store, ids)
    with closing(Session(str(profile.parents[1]), program=worker)) as app:
        pair = app.call("compare", ids=ids)["pairs"][0]
        saved = app.call("save_comparison", title="Output limit check", ids=ids, method=pair["method_version"])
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
    with closing(Session(str(profile.parents[1]), program=worker)) as app:
        result = app.call("open_comparison", id=saved["id"])["comparison"]
        if [row["run_id"] for row in result["runs"]] != ids:
            raise ValueError("The comparison reference changed after restart.")
        if [row["output_token_limit"] for row in result["runs"]] != [128, 1]:
            raise ValueError("The original output limits were lost.")
        if result["pairs"][0]["delta_blockers"] != ["The generation settings differ."]:
            raise ValueError("The reason for withholding differences changed.")
        if [row["evaluation_summary"]["scored"] for row in result["runs"]] != [9, 0]:
            raise ValueError("An ineligible answer was scored or an eligible answer was omitted.")
        old = app.call("open_comparison", id=earlier)["comparison"]
        if not old["legacy_notice"] or result["legacy_notice"]:
            raise ValueError("The original comparison method was lost.")
        for comparison, expected in ((old, 1_000_000), (result, None)):
            prompts = comparison["pairs"][0]["prompts"]
            speeds = [p["metrics"]["generation_tokens_per_second"]["right"]["median"] for p in prompts]
            if speeds != [expected] * 3:
                raise ValueError("Single-token speeds did not follow the saved method.")
        trials = app.call("detail", id=ids[1])["samples"]
        if len(trials) != 12 or any(row["generation_tokens_per_second"] is not None
                                    or row["generation_ns"] != 1000 for row in trials):
            raise ValueError("Reopened trials must preserve the counter and withhold single-token speed.")
        memory = app.call("detail", id=ids[0])["memory"]
        if (memory["resident_bytes"] != 422000000 or memory["vram_bytes"] != 0
                or not memory["runtime_at"] or memory["preflight_at"] is not None):
            raise ValueError("Reopened memory evidence must preserve the saved amounts and times.")
        if app.call("detail", id=ids[1])["memory"]["vram_bytes"] is not None:
            raise ValueError("A missing allocation cannot be treated as a measured zero.")
        content = app.call("export", id=ids[0], format="json")["content"]
        if any(value in content for value in ("422000000", "vram_bytes", "resident_bytes", memory["runtime_at"])):
            raise ValueError("A private amount or time escaped into a shared report.")
    print("Saved memory readings survived restart and stayed out of the Windows JSON export.", flush=True)
    print("Both saved methods retained their generation speed rules after restart.", flush=True)
    print("The extracted Windows worker reopened the ordered comparison with both output limits.", flush=True)
    if original.read_bytes() != untouched or list(original.parent.iterdir()) != [original]:
        raise ValueError("A validation launch touched the ordinary history folder.")
    print("Windows restart recovered two committed trials and left ordinary history intact.", flush=True)
