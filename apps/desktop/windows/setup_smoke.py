"""Exercise the exact x64 installer on the disposable Windows Actions desktop."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
from time import monotonic, sleep
import winreg

from portable import digest, files
from window import History, launch, seed


NAME = "Meridian Inference Lab"
KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\com.ahmetrida.meridian"


def registration() -> tuple[str, str] | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            return tuple(winreg.QueryValueEx(key, name)[0] for name in ("InstallLocation", "UninstallString"))
    except FileNotFoundError:
        return None


def uninstall(path: Path, shortcut: Path, *, keep_folder: bool):
    subprocess.run([path / "Uninstall.exe", "/S"], check=True, timeout=90)
    # NSIS relaunches its uninstaller from a separate directory.
    deadline = monotonic() + 60
    while monotonic() < deadline:
        if (not (path / "Uninstall.exe").exists() and not shortcut.exists()
                and not registration() and (keep_folder or not path.exists())):
            return
        sleep(.25)
    raise TimeoutError(f"Uninstall did not finish. Program present {(path / 'Meridian.exe').exists()}, "
                       f"shortcut {shortcut.exists()}, uninstaller {(path / 'Uninstall.exe').exists()}, "
                       f"registration {bool(registration())}.")


def exercise(installer: Path, payload: Path, work: Path):
    if os.environ.get("MERIDIAN_RUNNER_ENVIRONMENT") != "github-hosted" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("The installer smoke test requires a disposable Windows Actions runner.")
    home = Path(os.environ["LOCALAPPDATA"])
    path = home / "Programs" / NAME
    shortcut = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs" / (NAME + ".lnk")
    if path.exists() or shortcut.exists() or registration() or (home / "LocalInferenceLab").exists():
        raise RuntimeError("Expected an unused Windows installation and profile.")
    # Use the runner's real history location so the uninstall test catches accidental deletion.
    history = home / "LocalInferenceLab/history.sqlite3"
    expected = {f.relative_to(payload): digest(f) for f in files(payload)}
    custom = work / "Unused destination"

    def install():
        subprocess.run([installer, "/S", f"/D={custom}"], check=True, timeout=120)
        if custom.exists() or not shortcut.is_file() or not (path / "Uninstall.exe").is_file():
            raise RuntimeError("Incorrect shortcut, installation folder or uninstaller.")
        if registration() != (str(path), f'"{path / "Uninstall.exe"}"'):
            raise RuntimeError("Missing or incorrect current-user uninstall entry.")
        installed = {f.relative_to(path): digest(f) for f in files(path) if f != path / "Uninstall.exe"}
        if installed != expected:
            raise RuntimeError("Installed content differs from the reviewed payload.")

    # An unregistered directory can contain user files. Never adopt or overwrite it.
    path.mkdir(parents=True)
    original = path / "Meridian.exe"
    original.write_bytes(b"unrelated file")
    collision = subprocess.run([installer, "/S"], timeout=45)
    if (not collision.returncode or original.read_bytes() != b"unrelated file"
            or registration() or shortcut.exists()):
        raise RuntimeError("Setup did not protect an existing, unregistered folder.")
    original.unlink()
    path.rmdir()
    print("An existing folder and file were left intact.", flush=True)

    install()
    if history.exists():
        raise RuntimeError("Setup started the app before an explicit launch.")
    print("Installed the per-user package and verified every payload file.", flush=True)
    exe = path / "Meridian.exe"
    launch(exe, home, history, validation=False)
    key = seed(History(history))
    with closing(sqlite3.connect(history)) as db, db:
        db.execute("UPDATE runs SET heartbeat=0 WHERE id=?", (key,))
    saved = digest(history)
    marker = path / "unrelated-file.txt"
    marker.write_bytes(b"keep this user file")
    repeat = subprocess.run([installer, "/S"], timeout=45)
    if repeat.returncode == 0 or digest(history) != saved or not marker.exists():
        raise RuntimeError("Setup must refuse to replace an existing installation.")
    uninstall(path, shortcut, keep_folder=True)
    if digest(history) != saved or marker.read_bytes() != b"keep this user file":
        raise RuntimeError("Uninstall affected history or an unrelated file.")
    # Only remove the sentinel created above. rmdir fails if any other file remains.
    marker.unlink()
    path.rmdir()
    install()
    if digest(history) != saved:
        raise RuntimeError("Reinstallation changed the profile before launch.")
    launch(exe, home, history, key, validation=False)
    with closing(sqlite3.connect(history)) as db:
        if (db.execute("PRAGMA integrity_check").fetchone() != ("ok",)
                or db.execute("SELECT count(*) FROM trials WHERE run_id=?", (key,)).fetchone() != (2,)):
            raise RuntimeError("Reinstallation lost the saved evidence.")
    saved = digest(history)
    uninstall(path, shortcut, keep_folder=False)
    if digest(history) != saved or (home / "MeridianValidation").exists():
        raise RuntimeError("Installer affected saved evidence or crossed into the test profile.")
    print("Uninstall preserved history and an unrelated file. Reinstall recovered both trials.", flush=True)
