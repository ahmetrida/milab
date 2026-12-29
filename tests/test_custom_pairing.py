"""Pair re-opened engine runs across local prompt entry points, without live inference."""

from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from localinferencelab.comparison import COMPARISON_VERSION, compare_runs
from localinferencelab.core import load_prompts, run
from localinferencelab.desktop import Desktop
from localinferencelab.history import History
from localinferencelab.planning import review
from localinferencelab.presets import PRESETS
from localinferencelab.reports import FORMATS, shareable_comparison, shareable_report


MODEL = {"name": "fixture:local", "digest": "a" * 64}
SETTINGS = dict(model=MODEL["name"], repeats=3, output_tokens=128, context_length=2048, observe_runtime=True)
PROMPTS = ["Private café", "Second private prompt", "Private café"]


class CustomPairingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.history = History(self.root / "history.sqlite3")
        responses = {
            "/api/tags": {"models": [MODEL]}, "/api/version": {"version": "1.0.0"},
            "/api/show": {"capabilities": ["completion"]},
            "/api/ps": {"models": [{**MODEL, "size_vram": 0, "context_length": 2048}]},
        }
        self.enterContext(patch("localinferencelab.core.request", lambda path, *a, **kw: responses[path]))
        self.enterContext(patch("localinferencelab.core.processor_name", return_value="fixture"))
        self.enterContext(patch("localinferencelab.core.available_ram_bytes", return_value=None))

    def record(self, options, elapsed=100):
        sample = dict(prompt_tokens=5, prompt_eval_ns=10, output_tokens=2, generation_ns=30,
                      elapsed_ns=elapsed, has_answer=True, done_reason="stop", response="Private answer")
        with patch("localinferencelab.core.generate", side_effect=lambda *a, **kw: sample.copy()):
            result = run(history=self.history, **options)
        self.assertEqual(result["status"], "complete", result["error"])
        if options.get("preset") is None:
            self.assertIsNone(result["evaluation_summary"])
        return self.history.get(result["run_id"])

    def cli(self, raw):
        path = self.root / "input.json"
        path.write_bytes(raw)
        prompts, digest = load_prompts(path)
        row = self.record(dict(SETTINGS, prompts=prompts, prompt_hash=digest))
        self.assertEqual(row["prompt_sha256"], sha256(raw).hexdigest())
        return row

    def assert_paired(self, left, right, delta):
        self.assertNotEqual(left["prompt_sha256"], right["prompt_sha256"])
        self.assertRegex(left["custom_prompt_identity"], r"^ordered-utf8-v1:[0-9a-f]{64}$")
        self.assertEqual(left["custom_prompt_identity"], right["custom_prompt_identity"])
        pair = compare_runs(left, right)
        self.assertEqual(pair["delta_blockers"], [])
        self.assertNotIn("prompt_sha256", [row["field"] for row in pair["condition_differences"]])
        self.assertEqual(len(pair["prompts"]), len(PROMPTS))
        for prompt in pair["prompts"]:
            elapsed = prompt["metrics"]["elapsed_ns"]
            self.assertEqual(elapsed["paired_measurements"], 3)
            self.assertEqual(elapsed["median_paired_delta_right_minus_left"], delta)

    def test_cli_and_desktop_pair_without_saving_or_sharing_custom_text(self):
        cli = self.cli(json.dumps(PROMPTS, indent=2).encode())
        selection = dict(SETTINGS, custom=PROMPTS, digest=MODEL["digest"], preset=None, temperature=0,
                         seed=0, think=None, cold_start=False, request_timeout=90, run_timeout=270)
        inventory = ("1.0.0", {MODEL["name"]: MODEL})
        with (patch("localinferencelab.planning.inventory", return_value=inventory),
              patch("localinferencelab.planning.request", return_value={"capabilities": ["completion"]})):
            plan = review(selection)
        desktop = self.record(plan.options, 140)
        self.assert_paired(cli, desktop, 40)
        self.assertNotIn("Private", json.dumps([cli, desktop]))
        public = [json.dumps(shareable_report(cli)), json.dumps(shareable_comparison(compare_runs(cli, desktop)))]
        app = Desktop(History(self.history.path))
        self.addCleanup(app.close)
        for kind in FORMATS:
            args = dict(ids=[cli["run_id"], desktop["run_id"]], method=COMPARISON_VERSION, format=kind)
            public.append(app.execute("export_comparison", args)["content"])
            public.append(app.execute("export", {"id": cli["run_id"], "format": kind})["content"])
        for private in ("Private café", "Private answer", cli["prompt_sha256"], desktop["prompt_sha256"],
                        cli["custom_prompt_identity"].split(":")[1]):
            self.assertNotIn(private, "".join(public))

    @unittest.skipUnless(find_spec("flask"), "Install the web extra to test browser uploads")
    def test_browser_upload_pairs_with_escaped_cli_file(self):
        from localinferencelab.workspace import _settings, create_app

        raw = json.dumps(PROMPTS, ensure_ascii=False, indent=4).encode()
        form = dict(model=MODEL["name"], preset="custom", observe_runtime="yes", context_length="2048",
                    prompts=(BytesIO(raw), "upload.json"))
        app = create_app(self.history.path)
        with app.test_request_context("/lab", base_url="http://127.0.0.1:8765", method="POST", data=form):
            uploaded = self.record(_settings(), 85)
        self.assertEqual(uploaded["prompt_sha256"], sha256(raw).hexdigest())
        self.assert_paired(self.cli(json.dumps(PROMPTS).encode()), uploaded, -15)

    def test_inner_whitespace_unicode_and_duplicate_positions_matter(self):
        original = self.cli(json.dumps(PROMPTS).encode())
        a, b, _ = PROMPTS
        for items in (["Private  café", b, a], ["Private cafe\u0301", b, a], [a, a, b]):
            with self.subTest(items=items):
                changed = self.cli(json.dumps(items).encode())
                self.assertNotEqual(changed["custom_prompt_identity"], original["custom_prompt_identity"])
                self.assertEqual(compare_runs(original, changed)["prompts"], [])

    def test_custom_copy_does_not_inherit_the_exact_check_identity(self):
        items, digest = PRESETS["exact-check-v1"].workload()
        builtin = self.record(dict(SETTINGS, preset="exact-check-v1", prompts=items, prompt_hash=digest))
        custom = self.cli(json.dumps(items, separators=(",", ":")).encode())
        self.assertEqual(builtin["prompt_sha256"], custom["prompt_sha256"])
        self.assertNotIn("custom_prompt_identity", builtin)
        self.assertEqual(compare_runs(builtin, custom)["prompts"], [])

    def test_legacy_history_needs_an_exact_file_match(self):
        raw = json.dumps(PROMPTS).encode()
        legacy = self.cli(raw)
        legacy.pop("custom_prompt_identity")
        self.assertEqual(len(compare_runs(legacy, self.cli(raw))["prompts"]), len(PROMPTS))
        self.assertEqual(compare_runs(legacy, self.cli(raw + b"\n"))["prompts"], [])
