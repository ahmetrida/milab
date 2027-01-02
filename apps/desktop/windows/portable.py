"""Build and exercise a portable Windows x64 development ZIP from this checkout."""

from hashlib import file_digest
import os
from pathlib import Path
import re
import shutil
import stat
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

if __package__:
    from .inventory import collect, DESKTOP
else:
    from inventory import collect, DESKTOP

NATIVE = DESKTOP / "src-tauri"
ROOT = DESKTOP.parents[1]
NAME = "Meridian-Windows-x64-test.zip"
TARGET = "x86_64-pc-windows-msvc"
MANIFEST = "SHA256SUMS.txt"


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def check_executable(path: Path):
    with path.open("rb") as source:
        if source.read(2) == b"MZ":
            source.seek(60)
            source.seek(int.from_bytes(source.read(4), "little"))
            if source.read(6) == b"PE\0\0\x64\x86":
                return
    raise ValueError(f"Expected a Windows x64 executable for {path.name}")


def files(root: Path):
    info = root.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Package links and redirected folders are not supported.")
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError("Expected an ordinary package directory.")
    for path in sorted(root.iterdir()):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            yield from files(path)
        elif stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            if (path.name.lower() in {"direct_url.json", ".env", ".git", "credentials"}
                    or path.suffix.lower() in {".sqlite3", ".db", ".log", ".pdb", ".pem", ".key", ".gguf"}):
                raise ValueError("Unexpected local data or build output in the application.")
            yield path
        else:
            raise ValueError("Expected ordinary package files.")


def checksums(root: Path) -> str:
    return "".join(f"{digest(path)}  {path.relative_to(root).as_posix()}\n"
                   for path in files(root) if path != root / MANIFEST)


def archive(stage: Path, output: Path, unpack: Path):
    expected = checksums(stage)
    (stage / MANIFEST).write_text(expected, encoding="utf-8", newline="\n")
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as package:
        # Include dot files and empty directories. The host verifies the exact worker tree.
        for path in sorted(stage.rglob("*")):
            package.write(path, path.relative_to(stage).as_posix())
    with ZipFile(output) as package:
        if package.testzip() is not None:
            raise ValueError("ZIP failed its integrity test.")
        package.extractall(unpack)
    if (unpack / MANIFEST).read_text(encoding="utf-8") != expected or checksums(unpack) != expected:
        raise ValueError("Extracted file inventory differs from the staged build.")


def review_documents(folder: Path) -> None:
    expected = (DESKTOP / "windows/document-hashes.txt").read_text(encoding="ascii")
    if len(expected.splitlines()) != 8 or checksums(folder) != expected:
        raise ValueError("Offline documents changed. Review the wording and current agreement revision.")


def build(stage: Path, head: str, *, compiler_notice: Path | None = None):
    if not re.fullmatch("[0-9a-f]{40}", head):
        raise ValueError("Supply the source commit of the pull request.")
    checkout = check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    host = NATIVE / "target/release/meridian.exe"
    worker = NATIVE / "resources/worker"
    check_executable(host)
    check_executable(worker / "meridian-worker.exe")
    if not (worker / ".meridian-worker").is_file():
        raise ValueError("Missing generated worker marker.")
    # Copy a fixed allowlist into a new temporary directory, never an entire checkout.
    list(files(worker))
    shutil.copyfile(host, stage / "Meridian.exe")
    shutil.copytree(worker, stage / "resources/worker")
    shutil.copyfile(ROOT / "LICENSE", stage / "LICENSE.txt")
    docs = stage / "documents"
    check_output(["node", "windows/documents.mjs", str(docs)], cwd=DESKTOP)
    review_documents(docs)
    if compiler_notice:
        guide = "WINDOWS-INSTALLER.md"
        description = "Windows x64 installer candidate, ordinary profile"
    else:
        guide = "WINDOWS-TEST.md"
        description = "Windows x64 test ZIP, isolated profile"
    shutil.copyfile(ROOT / "docs" / guide, stage / "START-HERE.md")
    collect(stage, TARGET, compiler_notice=compiler_notice)
    tree = check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True).strip()
    (stage / "BUILD.txt").write_text(
        f"Meridian Inference Lab - {description}\n"
        "Unsigned. For validation only. Keep Windows security protections enabled.\n"
        "I, Ahmet Rida, provide this build for testing. Read START-HERE.md for checks, profile locations and limitations.\n\n"
        f"Source https://github.com/ahmetrida/milab/commit/{head}\n"
        f"Tested checkout {checkout}\nTested tree {tree}\nTarget {TARGET}\n"
        f"Build https://github.com/ahmetrida/milab/actions/runs/{os.environ['GITHUB_RUN_ID']}\n",
        encoding="utf-8")


def main():
    if sys.platform != "win32" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Run the validation package step on a disposable Windows Actions runner.")
    from window import exercise

    output = Path(os.environ["RUNNER_TEMP"]) / NAME
    with TemporaryDirectory(prefix="milab-") as temp:
        work = Path(temp)
        stage, unpack = work / "stage", work / "Windows test"
        stage.mkdir()
        build(stage, os.environ["SOURCE_COMMIT"])
        archive(stage, output, unpack)
        exercise(unpack, work)
        if checksums(unpack) != checksums(stage):
            raise ValueError("The app modified its extracted installation.")
    print(f"{digest(output)}  {output.name}", flush=True)


if __name__ == "__main__":
    main()
