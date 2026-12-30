"""Record build inputs and their supplied notices without copying checkout paths."""

from collections import defaultdict
from importlib.metadata import distribution
import json
from pathlib import Path
import platform
from subprocess import check_output
import sys
import sysconfig

DESKTOP = Path(__file__).resolve().parents[1]


def notice_files(folder: Path):
    for path in sorted(folder.iterdir()):
        if path.name.upper().startswith(("LICENSE", "LICENCE", "UNLICENSE", "COPYING", "NOTICE")):
            if path.is_file() and not path.is_symlink():
                yield path


def collect(destination: Path, target: str) -> None:
    components = []
    notices = defaultdict(list)

    def record(ecosystem, name, version, licence, files):
        ref = f"{ecosystem}/{name}@{version}"
        item = {"type": "library", "name": name, "version": version, "bom-ref": ref,
                "properties": [{"name": "meridian:source", "value": ecosystem}]}
        if licence:
            item["licenses"] = [{"license": {"name": licence}}]
        components.append(item)
        for file in files:
            text = file.read_text(encoding="utf-8", errors="replace").strip()
            if text:
                notices[text].append(f"{ref} ({file.name})")

    # Include the resolved target graph, including build-time crates. This is not
    # a claim that every module in the graph is present in the final executable.
    meta = json.loads(check_output(
        ["cargo", "metadata", "--frozen", "--format-version", "1", "--filter-platform", target],
        cwd=DESKTOP / "src-tauri"))
    for crate in meta["packages"]:
        if crate["source"]:
            record("cargo", crate["name"], crate["version"], crate["license"],
                   notice_files(Path(crate["manifest_path"]).parent))

    npm = json.loads((DESKTOP / "package-lock.json").read_bytes())
    for module, package in npm["packages"].items():
        if module and not package.get("dev"):
            folder = DESKTOP / module
            record("npm", module.split("node_modules/")[-1], package["version"], package.get("license"),
                   notice_files(folder))
    for name in ("GoogleSansCode", "GoogleSansFlex"):
        record("font", name, "bundled", "OFL-1.1", [DESKTOP / "assets" / (name + "-OFL.txt")])
    licence = Path(sys.base_prefix) / "LICENSE.txt"
    if not licence.is_file():
        licence = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    record("python", "CPython", platform.python_version(), "Python Software Foundation", [licence])
    builder = distribution("pyinstaller")
    record("pypi", "PyInstaller", builder.version, "GPL with bootloader exception",
           [builder.locate_file(i) for i in builder.files if i.name == "COPYING.txt"])

    bom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
           "metadata": {"component": {"type": "application", "name": "Meridian Inference Lab",
                                      "version": npm["version"]}},
           "components": sorted(components, key=lambda c: c["bom-ref"])}
    (destination / "build-inputs.cdx.json").write_text(json.dumps(bom, indent=2) + "\n", encoding="utf-8")
    with (destination / "THIRD-PARTY-NOTICES.txt").open("w", encoding="utf-8") as output:
        output.write("Notices supplied with the target Rust graph, frontend dependencies, fonts, "
                     "Python and the worker bootloader. Some tools only run during the build. "
                     "See build-inputs.cdx.json for declared licences.\n")
        for notice, names in notices.items():
            output.write("\n" + "-" * 72 + "\n" + "\n".join(sorted(names)) + "\n\n" + notice + "\n")
