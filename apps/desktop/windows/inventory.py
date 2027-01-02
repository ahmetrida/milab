"""Record build inputs and their supplied notices without copying checkout paths."""

from collections import defaultdict
from hashlib import sha256
from importlib.metadata import distribution
import json
from pathlib import Path
import platform
import sqlite3
import ssl
from subprocess import check_output
import sys
import sysconfig
import tomllib

DESKTOP = Path(__file__).resolve().parents[1]

# The published archives omit repository-level notices. Match the exact
# package releases, including the two different webview2-rs source revisions.
_WEBVIEW = ("MIT", "webview2-rs-MIT.txt", "https://github.com/wravery/webview2-rs/blob/")
_UPSTREAM = {
    "cargo/alloc-stdlib@0.3.0": (
        "BSD-3-Clause", "alloc-stdlib-BSD-3-Clause.txt",
        "https://github.com/dropbox/rust-alloc-no-stdlib/blob/0a81fd6928ea3b33c8cd484aa4575d50ffb98012/LICENSE"),
    "cargo/tauri-plugin@2.8.1": (
        "Apache-2.0 OR MIT", "tauri-plugin-MIT.txt",
        "https://github.com/tauri-apps/tauri/blob/e8a798648533627cda58889c09ec970a47e56dc8/LICENSE-MIT"),
    **{ref: (*_WEBVIEW[:2], _WEBVIEW[2] + commit + "/LICENSE") for ref, commit in [
        ("cargo/webview2-com-macros@0.8.1", "dffa41a8a46d3f5565eefbff2de57d38d399f158"),
        ("cargo/webview2-com@0.39.1", "edc2caf886175ccaebe86078c9cfe1ae2a187328"),
        ("cargo/webview2-com-sys@0.39.1", "edc2caf886175ccaebe86078c9cfe1ae2a187328"),
    ]},
}
_HASHES = {
    "alloc-stdlib-BSD-3-Clause.txt": "c0c56f26d9c051cac4d200c34c84e7ae9aaa853e01a982a1df08b09931e518ae",
    "tauri-plugin-MIT.txt": "9dd42ea92cff2ede5cd477cbfcce051b2d0115c0ac7f368ee88cb545055dff1d",
    "webview2-rs-MIT.txt": "0dcf41516e608bbcb6cdc5229feb7b86fe4a643b85e7df251133c93408fdac73",
}
_MIT_PACKAGES = {"npm/is-reference@3.0.3", "npm/locate-character@3.0.0"}
_MPL_HASH = "c76f740d1521b9bed9ca7a04ad526c310493c62621b1341d623b431736533b30"
_MIT_GRANT_HASH = "21a2121221d2a35df2d8d333d00a61ed240446b6107092741ff996941acdc919"


def reviewed_notice(ref, licence, supplied):
    """Associate a pinned release with its notice. Never guess a copyright year."""
    if ref in _UPSTREAM:
        expected, name, url = _UPSTREAM[ref]
        text = (DESKTOP / "windows/notices" / name).read_text(encoding="utf-8")
        if licence != expected or sha256(text.encode()).hexdigest() != _HASHES[name]:
            raise ValueError(f"Review changed licence or notice for {ref}")
        return url, text.strip()
    if ref == "cargo/selectors@0.41.0" and licence == "MPL-2.0":
        # The crate supplies the MPL source header. Use the full standard
        # text already included by the locked cssparser dependency.
        source = "https://crates.io/api/v1/crates/selectors/0.41.0/download"
        for text, entries in supplied.items():
            if ("cargo/cssparser@0.38.0 (LICENSE)" in entries
                    and sha256(text.encode()).hexdigest() == _MPL_HASH):
                return "MPL-2.0, source " + source, text
    if ref in _MIT_PACKAGES and licence == "MIT":
        name, version = ref.removeprefix("npm/").split("@")
        folder = DESKTOP / "node_modules" / name
        meta = json.loads((folder / "package.json").read_bytes())
        if (meta["name"], meta["author"], meta["license"], meta["version"]) != (name, "Rich Harris", "MIT", version):
            raise ValueError(f"Review changed package attribution for {ref}")
        # Both archives name their author and declare MIT without a separate
        # copyright statement. Quote the grant separately from that attribution.
        grant = (DESKTOP.parents[1] / "LICENSE").read_text(encoding="utf-8")
        grant = grant[grant.index("Permission is hereby granted"):].strip()
        if sha256(grant.encode()).hexdigest() != _MIT_GRANT_HASH:
            raise ValueError(f"Review changed MIT grant for {ref}")
        return (f"package.json and README.md, https://www.npmjs.com/package/{name}/v/{version}",
                "Package author: Rich Harris\nDeclared licence: MIT\n\n" + grant)
    raise ValueError(f"No reviewed notice for {ref}. Check the exact source release before packaging.")


def notice_files(folder: Path):
    for path in sorted(folder.iterdir()):
        if path.name.upper().startswith(("LICENSE", "LICENCE", "UNLICENSE", "COPYING", "NOTICE")):
            if path.is_file() and not path.is_symlink():
                yield path


# The MSVC bindings link Microsoft's loader statically. Its BSD notice is separate
# from the Rust bindings' MIT notice and from the user-installed WebView2 Runtime.
_LOADER_VERSION = "1.0.3800.47"
_LOADER_SHA256 = "89c6b872783b8f6c3cedbff618adb42082d455c615453ae10cfc753f1e8f25d8"
_LOADER_NOTICES = {
    "WebView2Loader-LICENSE.txt": "9995174528dba139ca753d02d8667dbec49f65ab17e65c643a914f2b58cfb4a2",
    "WebView2Loader-NOTICE.txt": "106423785c5b7eba0a8e61d1837f2132e9c828e20ad530f565d981c1df60dd90",
}


def loader_notices(packages):
    matches = [p for p in packages if p["name"] == "webview2-com-sys"]
    if len(matches) != 1:
        raise ValueError("Review the Windows WebView2 loader dependencies.")
    folder = Path(matches[0]["manifest_path"]).parent
    library = folder / "x64/WebView2LoaderStatic.lib"
    if sha256(library.read_bytes()).hexdigest() != _LOADER_SHA256:
        raise ValueError("Review the WebView2 loader and Microsoft SDK notices.")
    files = []
    for name, expected in _LOADER_NOTICES.items():
        path = DESKTOP / "windows/notices" / name
        if sha256(path.read_text(encoding="utf-8").encode()).hexdigest() != expected:
            raise ValueError("Review the changed WebView2 loader notice.")
        files.append(path)
    return files


_CPYTHON_EXTRA = DESKTOP / "windows/notices/CPython-3.14.11-acknowledgements.txt"
_CPYTHON_EXTRA_SHA256 = "199c5dd4d90f656feeb6f8fca37326744733ae619ecf9c8c86626055948d7964"
_OPENSSL_LICENCE = "7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a"
_RUNTIME_DLLS = {"python314.dll", "sqlite3.dll", "libffi-8.dll", "libcrypto-3.dll", "libssl-3.dll"}


def check_runtime(worker: Path, python_licence: Path):
    """Stop when a runtime file or Windows redistribution notice changes."""
    # Review linked runtimes together with the Windows interpreter before changing the pin.
    versions = (platform.python_version(), ssl.OPENSSL_VERSION.split()[1], sqlite3.sqlite_version)
    if versions != ("3.14.11", "3.5.10", "3.50.4"):
        raise ValueError(f"Review the Windows Python, OpenSSL and SQLite versions: {versions}")
    dlls = [f.name.lower() for f in worker.rglob("*") if f.suffix.lower() == ".dll"]
    if sorted(dlls) != sorted(_RUNTIME_DLLS):
        raise ValueError(f"Review the Windows runtime inventory: {sorted(dlls)}")
    notice = DESKTOP / "windows/notices/python-windows-conditions.txt"
    licence = python_licence.read_text(encoding="utf-8")
    if notice.read_text(encoding="utf-8").strip() not in licence or "libffi - Copyright" not in licence:
        raise ValueError("Check CPython's Windows conditions and libffi licence against the desktop text.")
    if sha256(_CPYTHON_EXTRA.read_text(encoding="utf-8").encode()).hexdigest() != _CPYTHON_EXTRA_SHA256:
        raise ValueError("Review the CPython component notices.")
    openssl = DESKTOP / "windows/notices/OpenSSL-LICENSE.txt"
    text = openssl.read_text(encoding="utf-8")
    if sha256(text.encode()).hexdigest() != _OPENSSL_LICENCE:
        raise ValueError("Review the OpenSSL version and its licence.")
    return openssl


def source_locations(components, lock: Path):
    """Make exact, unmodified MPL source releases and their checksums easy to find."""
    crates = {(p["name"], p["version"]): p["checksum"]
              for p in tomllib.loads(lock.read_text(encoding="utf-8"))["package"] if "checksum" in p}
    lines = ["Meridian Inference Lab", "https://github.com/ahmetrida/milab",
             "See BUILD.txt for this source revision and THIRD-PARTY-NOTICES.txt for licences.", "",
             "Mozilla Public License 2.0 source availability",
             "I, Ahmet Rida, use these libraries without modification. The source archives below are",
             "available under the MPL 2.0. SHA-256 values come from the project's Cargo.lock.",
             "If a source link fails, email me at support@ahmetrida.com with the name and version.", ""]
    for item in sorted(components, key=lambda c: c["bom-ref"]):
        if not any("MPL-2.0" in lic["license"]["name"] for lic in item.get("licenses", [])):
            continue
        name, version = item["name"], item["version"]
        if not item["bom-ref"].startswith("cargo/") or (name, version) not in crates:
            raise ValueError("Missing MPL source archive checksum for " + item["bom-ref"])
        lines += [name + " " + version, f"https://static.crates.io/crates/{name}/{name}-{version}.crate",
                  "SHA-256 " + crates[name, version], ""]
    lines += ["Microsoft WebView2 x64 static loader (included in the desktop host)",
              f"https://www.nuget.org/packages/Microsoft.Web.WebView2/{_LOADER_VERSION}",
              "build/native/x64/WebView2LoaderStatic.lib", "SHA-256 " + _LOADER_SHA256, "",
              "Runtime and packaging sources",
              f"https://www.python.org/ftp/python/{platform.python_version()}/",
              "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip.spdx.json",
              "https://docs.python.org/release/3.14.11/license.html",
              f"https://github.com/openssl/openssl/tree/openssl-{ssl.OPENSSL_VERSION.split()[1]}",
              "https://www.sqlite.org/copyright.html", "https://github.com/libffi/libffi",
              "https://pyinstaller.org/en/stable/license.html", ""]
    return "\n".join(lines)


def collect(destination: Path, target: str, *, compiler_notice: Path | None = None) -> None:
    components = []
    notices = defaultdict(list)
    missing = []

    def record(ecosystem, name, version, licence, files):
        ref = f"{ecosystem}/{name}@{version}"
        item = {"type": "library", "name": name, "version": version, "bom-ref": ref,
                "properties": [{"name": "meridian:source", "value": ecosystem}]}
        if licence:
            item["licenses"] = [{"license": {"name": licence}}]
        components.append(item)
        found = False
        for file in files:
            text = file.read_text(encoding="utf-8").strip()
            if text:
                notices[text].append(f"{ref} ({file.name})")
                found = True
        if ref.startswith("runtime/SQLite@"):
            notices["SQLite core is dedicated to the public domain. https://www.sqlite.org/copyright.html"].append(ref)
        elif not found:
            missing.append((ref, licence))

    # Include the resolved target graph, including build-time crates. This is not
    # a claim that every module in the graph is present in the final executable.
    meta = json.loads(check_output(
        ["cargo", "metadata", "--frozen", "--format-version", "1", "--filter-platform", target],
        cwd=DESKTOP / "src-tauri"))
    record("nuget", "Microsoft.Web.WebView2", _LOADER_VERSION, "BSD-3-Clause", loader_notices(meta["packages"]))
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
    record("python", "CPython", platform.python_version(), "Python Software Foundation", [licence, _CPYTHON_EXTRA])
    openssl = check_runtime(destination / "resources/worker", licence)
    record("runtime", "OpenSSL", ssl.OPENSSL_VERSION.split()[1], "Apache-2.0", [openssl])
    record("runtime", "SQLite", sqlite3.sqlite_version, "Public domain", [])
    record("runtime", "libffi", "3.4.4", "MIT", [licence])
    if compiler_notice:
        record("packager", "NSIS", "3.13", "Zlib", [compiler_notice])
    builder = distribution("pyinstaller")
    record("pypi", "PyInstaller", builder.version, "GPL with bootloader exception",
           [builder.locate_file(i) for i in builder.files if i.name == "COPYING.txt"])

    for ref, licence in missing:
        origin, text = reviewed_notice(ref, licence, notices)
        notices[text].append(f"{ref} ({origin})")
    sources = source_locations(components, DESKTOP / "src-tauri/Cargo.lock")
    if compiler_notice:
        sources += "https://github.com/tauri-apps/binary-releases/releases/tag/nsis-3.13\n"
    (destination / "SOURCES.txt").write_text(sources, encoding="utf-8")
    bom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
           "metadata": {"component": {"type": "application", "name": "Meridian Inference Lab",
                                      "version": npm["version"]}},
           "components": sorted(components, key=lambda c: c["bom-ref"])}
    (destination / "build-inputs.cdx.json").write_text(json.dumps(bom, indent=2) + "\n", encoding="utf-8")
    with (destination / "THIRD-PARTY-NOTICES.txt").open("w", encoding="utf-8") as output:
        output.write("I, Ahmet Rida, include these notices for the target Rust graph, frontend dependencies, fonts, "
                     "Python and the worker bootloader. Some tools only run during the build. "
                     "See build-inputs.cdx.json for declared licences.\n\n")
        output.write(f"Build interpreter libraries: {ssl.OPENSSL_VERSION}, SQLite {sqlite3.sqlite_version}.\n"
                     "OpenSSL 3 uses Apache-2.0. SQLite core is in the public domain.\n"
                     "See the CPython notices for libffi and SHA256SUMS.txt for the exact files.\n"
                     "See SOURCES.txt for MPL 2.0 source archives and checksums.\n"
                     "CPython includes additional Windows conditions for linked Microsoft code.\n"
                     "Microsoft.Web.WebView2 supplies the static loader. Its SDK notices follow.\n"
                     "The system UCRT, x64 VC runtime, WebView2 Runtime, Ollama and model weights are separate.\n")
        for notice, names in notices.items():
            output.write("\n" + "-" * 72 + "\n" + "\n".join(sorted(names)) + "\n\n" + notice + "\n")
