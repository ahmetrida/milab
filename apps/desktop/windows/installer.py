"""Build the standard Windows desktop installer in an isolated CI directory."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

if __package__:
    from .portable import DESKTOP, MANIFEST, NAME, build, checksums, digest, files
else:
    from portable import DESKTOP, MANIFEST, NAME, build, checksums, digest, files

NSIS = "https://github.com/tauri-apps/binary-releases/releases/download/nsis-3.13/nsis-3.13.zip"
NSIS_HASH = "ba63dffc4410ee89193e1cb5a41989991bd77c61068da17e3156d136b7b0b3d8"
WINDOWS = DESKTOP / "windows"
VERSION = json.loads((DESKTOP / "package.json").read_bytes())["version"]
SETUP = f"Meridian-{VERSION}-windows-x64-setup.exe"
REVIEW = "Meridian-Windows-review.zip"
PAPERS = ("BUILD.txt", "LICENSE.txt", "START-HERE.md", "SOURCES.txt", "THIRD-PARTY-NOTICES.txt",
          MANIFEST, "build-inputs.cdx.json")


def compiler(work: Path) -> Path:
    archive = work / "compiler.zip"
    with urlopen(NSIS, timeout=60) as response, archive.open("xb") as target:
        shutil.copyfileobj(response, target)
    if digest(archive) != NSIS_HASH:
        raise ValueError("NSIS toolchain checksum mismatch.")
    with ZipFile(archive) as source:
        source.extractall(work / "tools")
    return work / "tools/nsis-3.13"


def instructions(work: Path) -> None:
    """Only allow packaged files. No wildcard deletion, installer commands or runtime paths."""
    payload = work / "payload"
    install, remove, folders = [], [], set()
    seen = set()
    for path in files(payload):
        rel = path.relative_to(payload)
        if any(not re.fullmatch(r"[a-zA-Z0-9_.+-]+", name) or name.endswith(".")
               for name in rel.parts):
            raise ValueError("Unsafe character in installer file list.")
        name = "\\".join(rel.parts)
        if name.lower() in seen or name.lower() == "uninstall.exe":
            raise ValueError("Conflicting installer file name.")
        seen.add(name.lower())
        folders.update("\\".join(p.parts) for p in rel.parents if p.parts)
        directory = "\\" + "\\".join(rel.parent.parts) if rel.parent.parts else ""
        install += [f'SetOutPath "$INSTDIR{directory}"', f'File "payload\\{name}"']
        if name != "Meridian.exe":  # Removed first, while failure can still stop the uninstall.
            remove.append(f'Delete "$INSTDIR\\{name}"')
    if not {"meridian.exe", MANIFEST.lower(), "resources\\worker\\.meridian-worker"} <= seen:
        raise ValueError("Missing desktop executable, manifest or worker marker.")
    if not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", VERSION):
        raise ValueError("A numeric desktop version is required.")
    folders = sorted(folders)
    sections = {
        "version": [f'!define VERSION "{VERSION}"'],
        "install-files": install,
        "check-folders": [f'!insertmacro CheckDirectory "$INSTDIR\\{d}"' for d in folders],
        "remove-files": remove,
        "remove-folders": [f'RMDir "$INSTDIR\\{d}"' for d in reversed(folders)],
    }
    for key, lines in sections.items():
        (work / f"{key}.nsh").write_text("\n".join(lines) + "\n", encoding="ascii")
    terms = (payload / "documents/01-terms.txt").read_text(encoding="utf-8")
    project = (payload / "LICENSE.txt").read_text(encoding="utf-8")
    (work / "conditions.txt").write_text(terms + "\n\nMIT Licence\n\n" + project, encoding="utf-16")
    shutil.copyfile(WINDOWS / "setup.nsi", work / "setup.nsi")
    shutil.copyfile(DESKTOP / "src-tauri/icons/icon.ico", work / "meridian.ico")


def review_archive(output: Path, payload: Path, installer: Path, portable: Path):
    """Provide both inventories and all eight user-facing documents before installation."""
    with ZipFile(portable) as validation, ZipFile(output, "x", ZIP_DEFLATED) as review:
        if validation.read("Meridian.exe") == (payload / "Meridian.exe").read_bytes():
            raise ValueError("The test and ordinary hosts must be distinct.")
        for path in sorted((payload / "documents").iterdir()):
            name = "documents/" + path.name
            if validation.read(name) != path.read_bytes():
                raise ValueError("Installer and test ZIP have different documents.")
            review.write(path, name)
        for name in PAPERS:
            review.writestr("test-zip/" + name, validation.read(name))
            review.write(payload / name, "setup/" + name)
        review.writestr("ARTIFACTS.sha256", "".join(f"{digest(f)}  {f.name}\n" for f in (installer, portable)))


def main():
    if (sys.platform != "win32" or os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("MERIDIAN_RUNNER_ENVIRONMENT") != "github-hosted"):
        raise SystemExit("Use only a disposable GitHub-hosted Windows validation runner.")
    from setup_smoke import exercise

    output = Path(os.environ["RUNNER_TEMP"])
    installer, portable = output / SETUP, output / NAME
    if not portable.is_file() or installer.exists() or (output / REVIEW).exists():
        raise ValueError("Expected the validated test ZIP and unused setup output names.")
    with TemporaryDirectory(prefix="meridian-setup-") as temp:
        work = Path(temp)
        tools = compiler(work)
        stage = work / "payload"
        stage.mkdir()
        build(stage, os.environ["SOURCE_COMMIT"], compiler_notice=tools / "COPYING")
        manifest = checksums(stage)
        (stage / MANIFEST).write_text(manifest, encoding="utf-8", newline="\n")
        instructions(work)
        subprocess.run([tools / "makensis.exe", "-V3", "-WX", "setup.nsi"], cwd=work, check=True)
        shutil.copyfile(work / "Meridian-Setup.exe", installer)
        exercise(installer, stage, work)
        review_archive(output / REVIEW, stage, installer, portable)
    for artifact in (installer, output / REVIEW):
        print(f"{digest(artifact)}  {artifact.name}", flush=True)


if __name__ == "__main__":
    main()
