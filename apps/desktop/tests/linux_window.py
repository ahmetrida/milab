"""Exercise the built native window via WebKitGTK's WebDriver on a private display."""

from http.client import HTTPConnection
import json
import os
from pathlib import Path
import socket
import sqlite3
from subprocess import Popen, run
from tempfile import TemporaryDirectory
import time

from localinferencelab.history import History, utc_now
from history_profile import exact_checks
from recovery_profile import seed

ELEMENT = "element-6066-11e4-a52e-4f735466cecf"
APP = (Path(__file__).resolve().parents[1] / "src-tauri/target/debug/meridian").resolve()


def check(home: Path):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = {**os.environ, "HOME": str(home), "XDG_DATA_HOME": str(home),
           "XDG_CACHE_HOME": str(home / "cache"), "XDG_CONFIG_HOME": str(home / "config"),
           # Mesa can otherwise finish a shader cache write while the temporary
           # profile is being removed after WebDriver closes the window.
           "MESA_SHADER_CACHE_DISABLE": "true", "TAURI_WEBVIEW_AUTOMATION": "true"}
    driver = Popen(["WebKitWebDriver", f"--port={port}"], env=env)

    def send(method, url, body=None):
        connection = HTTPConnection("127.0.0.1", port, timeout=40)
        try:
            raw = json.dumps(body).encode() if body is not None else None
            connection.request(method, url, body=raw, headers={"Content-Type": "application/json"})
            response = connection.getresponse()
            value = json.load(response)["value"]
            if response.status != 200:
                raise RuntimeError(f"WebDriver failed at {url}: {str(value)[:500]}")
            return value
        finally:
            connection.close()

    session = None
    try:
        for _ in range(100):
            try:
                if send("GET", "/status")["ready"]:
                    break
            except ConnectionRefusedError:
                time.sleep(0.1)
        config = {"webkitgtk:browserOptions": {"binary": str(APP), "args": []}}
        value = send("POST", "/session", {"capabilities": {"alwaysMatch": config}})
        session = "/session/" + value["sessionId"]
        send("POST", session + "/timeouts", {"implicit": 12000})

        def find(selector):
            return send("POST", session + "/element", {"using": "css selector", "value": selector})

        def element(selector):
            return session + "/element/" + find(selector)[ELEMENT]

        def click(selector):
            target = find(selector)
            # The selection cards above the history list grow as runs are added.
            # Bring the current target fully into view before a native pointer click.
            send("POST", session + "/execute/sync", {
                "script": "arguments[0].scrollIntoView({block:'center', inline:'nearest', behavior:'instant'})",
                "args": [target],
            })
            send("POST", session + "/element/" + target[ELEMENT] + "/click", {})

        assert "Your device" in send("GET", element(".device h2") + "/text")
        assert "Overview" in send("GET", element("#routeTitle") + "/text")
        # An empty profile reaches this view only after the real packaged worker replies.
        assert (home / "LocalInferenceLab" / "history.sqlite3").is_file()
        with sqlite3.connect(home / "LocalInferenceLab" / "history.sqlite3") as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("SELECT count(*) FROM runs").fetchone() == (0,)
        print("The bundled UI opened the packaged worker and an empty history.", flush=True)
        click('button[aria-label="View device details"]')
        device = send("GET", element("dialog[open]") + "/text")
        assert "Available memory" in device and "Refresh readings" in device
        click('dialog[open] button[aria-label="Close dialog"]')
        click(".launch button.primary")
        assert not send("GET", element("dialog[open] input#terms") + "/selected")
        assert not send("GET", element("dialog[open] input#usage") + "/selected")
        click('dialog[open] button[aria-label="Close dialog"]')
        for screen in ("library", "lab", "results", "compare", "learn", "settings", "home"):
            click(f'[data-focus="nav-{screen}"]')
            element(f'[data-focus="nav-{screen}"][aria-current="page"]')
        print("Native setup and all seven navigation destinations passed.", flush=True)
        # A second launch focuses the original window and returns without opening another profile.
        run([str(APP)], env=env, check=True, timeout=15)
        assert "Overview" in send("GET", element("#routeTitle") + "/text")
        print("A second launch returned to the original application.", flush=True)

        # The real host and worker must render a report without connecting to Ollama.
        # Seed the disposable profile only after checking a genuinely empty first launch.
        history = History(home / "LocalInferenceLab" / "history.sqlite3")
        marker = "private-native-fixture"
        key = history.start({"model": marker, "created_at": utc_now(), "engine": "ollama",
                             "prompt_count": 1, "repeats": 3, "model_identity": "unavailable"})
        history.finish(key, "failed", f"{marker} was unavailable.")
        click('[data-focus="nav-results"]')
        click(f'.main-record[data-focus="result-{key}"]')
        click('button[data-focus="export-run"]')
        frame = find('iframe[title="HTML report preview"]')
        send("POST", session + "/frame", {"id": frame})
        try:
            assert send("GET", element("h1") + "/text") == "Benchmark report"
            assert marker not in send("GET", element("body") + "/text")
        finally:
            send("POST", session + "/frame", {"id": None})
        click('button[data-format="json"]')
        text = send("GET", element("pre.report-text") + "/text")
        assert marker not in text and key not in text
        report = json.loads(text)
        assert report["status"] == "failed" and report["samples"] == []
        print("The native desktop previewed redacted HTML and JSON while disconnected.", flush=True)

        interrupted = seed(history)
        history.finish(interrupted, "interrupted", "Test session ended.")
        click('[data-focus="nav-results"]')
        click(f'.main-record[data-focus="result-{interrupted}"]')
        click("details.retry summary")
        click('[data-focus="prepare-retry"]')
        assert "Exact Check" in send("GET", element('.modes button[aria-pressed="true"]') + "/text")
        for field, expected in (("seed", "7"), ("temperature", "0.3"), ("output_tokens", "128")):
            assert send("GET", element("#lab-" + field) + "/property/value") == expected
        assert len(history.list()) == 2 and history.active_run_id() is None
        print("The native window prepared a draft without starting or replacing a run.", flush=True)

        reference, candidate = exact_checks(history)
        click('[data-focus="nav-results"]')
        click(f'.main-record[data-focus="result-{reference}"]')
        click("details:has(.readings) > summary")
        readings = send("GET", element("details[open] .readings") + "/text")
        assert "422 MB" in readings and "0 bytes" in readings and "Time unavailable" in readings
        print("Saved model allocation and zero VRAM reopened offline without inventing a time.", flush=True)
        click('[data-focus="nav-compare"]')
        for slot, (run_id, limit) in enumerate(((reference, "128 tokens"), (candidate, "1 token")), 1):
            row = f'.main-record[data-focus="result-{run_id}"]'
            assert f"Output limit {limit}" in send("GET", element(row) + "/text")
            click(row)
            assert f"Slot {slot}" in send("GET", element(row + ":disabled") + "/text")
        click(".compare button.primary")
        assert "generation settings differ" in send("GET", element("#blockers-0") + "/text")
        table = 'table[aria-label="Changed settings for Run 2"]'
        assert send("GET", element(table + " tbody td:first-of-type") + "/text") == "128 tokens"
        assert send("GET", element(table + " tbody td:last-of-type") + "/text") == "1 token"
        print("The native window distinguished two unnamed runs and withheld the mismatched timings.", flush=True)
    finally:
        try:
            if session:
                send("DELETE", session)
        finally:
            driver.terminate()
            driver.wait(timeout=10)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="meridian-gui-") as folder:
        check(Path(folder))
