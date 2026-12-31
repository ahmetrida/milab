from io import BytesIO
import json
from unittest import TestCase
from unittest.mock import patch

from localinferencelab.ollama import pull_model
from localinferencelab.progress import LayerProgress


class LayerProgressTests(TestCase):
    def setUp(self):
        self.track = LayerProgress()
        self.transfer = dict(id="a", stage="Downloading Layers", total=10000,
                             cancel_requested=False, awaiting_update=False, state="running")

    def observe(self, t, amount, **kwargs):
        return self.track.observe({**self.transfer, "completed": amount, **kwargs}, t)

    def test_skips_initial_bytes_and_only_uses_recent_advances(self):
        for t in range(4):
            self.assertIsNone(self.observe(t, 5000 + 100 * t))
        expected = {"bytes_per_second": 100, "seconds_left": 46}
        self.assertEqual(self.observe(4, 5400), expected)
        self.assertEqual(self.observe(4.6, 5400), expected)
        self.assertIsNone(self.observe(6, 5400))
        self.assertIsNone(self.observe(8, 5600))
        self.assertIsNone(self.observe(9, 5700))

    def test_resets_on_jumps_regression_quiet_cancel_verification_and_switches(self):
        for fields in (dict(id="b"), dict(state="failed"), dict(state="stopped"), dict(state="complete"),
                       dict(stage="Verifying Layers"), dict(awaiting_update=True), dict(total=9999),
                       dict(cancel_requested=True), dict(total=None), dict(total=False)):
            self.track = LayerProgress()
            for t in range(5):
                result = self.observe(t, (t + 1) * 200)
            self.assertIsNotNone(result)
            self.assertIsNone(self.observe(5, 1200, **fields))
            self.assertIsNone(self.observe(6, 1400))
        for amount in (0, 25, 10000, 9000, None, True):
            self.track = LayerProgress()
            for t in range(5):
                self.observe(t, (t + 1) * 200)
            self.assertIsNone(self.observe(5, amount))
        for t in range(10):
            self.assertIsNone(self.observe(10 + t, 20 + t))

    def test_rejects_changing_or_excess_layer_totals_before_a_false_success(self):
        first = {"status": "pulling", "digest": "sha256:" + "a" * 64, "total": 80, "completed": 40}
        for change in ({"total": 90}, {"digest": "sha256:" + "b" * 64}):
            data = b"".join(json.dumps(row).encode() + b"\n"
                            for row in (first, {**first, **change}, {"status": "success"}))
            with patch("localinferencelab.ollama._response", return_value=BytesIO(data)):
                with self.assertRaisesRegex(RuntimeError, "layer"):
                    pull_model("example", cancel=None, maximum_bytes=100, progress=lambda *args: None)
