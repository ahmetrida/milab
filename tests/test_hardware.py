"""Device evidence must stay useful when a reading fails or contradicts another."""

from io import StringIO
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from localinferencelab.catalogue import hardware_fit
from localinferencelab.hardware import GIB, MIB, _gpu_readings, _group_memory, model_disk_free
from localinferencelab.preflight import host_memory


class ReadingTests(TestCase):
    @patch("sys.platform", "linux")
    def test_linux_missing_and_malformed_fields_are_unknown(self):
        for available, expected in (("", None), (" ", None), ("-1 kB", None), ("999 kB", None),
                                    ("42 B", None), ("42 kB", 42 * 1024), ("0 kB", 0),
                                    ("5 kB\nMemAvailable: 4 kB", None)):
            with self.subTest(available=available), patch.object(
                Path, "open", return_value=StringIO("MemTotal: 100 kB\nMemAvailable: " + available)
            ):
                self.assertEqual(host_memory(), (100 * 1024, expected))

    @patch("sys.platform", "win32")
    def test_windows_uses_physical_bytes_and_rejects_impossible_values(self):
        def measure(pointer):
            self.assertGreater(pointer._obj.length, 0)
            pointer._obj.total_physical = 16 * GIB
            pointer._obj.available_physical = available
            return True

        with patch("ctypes.windll", create=True) as dll:
            dll.kernel32.GlobalMemoryStatusEx.side_effect = measure
            for available, expected in ((8 * GIB, 8 * GIB), (0, 0), (17 * GIB, None)):
                self.assertEqual(host_memory(), (16 * GIB, expected))

    @patch("sys.platform", "darwin")
    @patch("subprocess.check_output")
    def test_macos_total_does_not_imply_free_or_dedicated_memory(self, read):
        read.return_value = b"17179869184\n"
        self.assertEqual(host_memory(), (16 * GIB, None))
        read.side_effect = subprocess.TimeoutExpired("sysctl", 2)
        self.assertEqual(host_memory(), (None, None))

    @patch("sys.platform", "linux")
    @patch.object(Path, "read_text")
    def test_group_limit_is_separate_and_can_be_unknown(self, read):
        for values, expected in (
            (["0::/", "max"], None),
            (["0::/../other"], None),
            (["0::/lab", "2048", "512"], {"limit": 2048, "usage": 512}),
            (["0::/lab", "2048", "invalid"], None),
            (["0::/lab", "2048", PermissionError()], None),
        ):
            read.side_effect = values
            self.assertEqual(_group_memory(), expected)

    @patch("localinferencelab.hardware.shutil.which", return_value="nvidia-smi")
    @patch("localinferencelab.hardware.subprocess.run")
    def test_invalid_gpu_rows_are_excluded_individually(self, run, which):
        run.return_value = SimpleNamespace(stdout=(
            '"GPU, A", 8192, 1024\nGPU B, 4096, 0\nGPU C, 1024, 1025\n'
            'GPU D, N/A, 50\ninvalid\n, 4096, 4096\nGPU E, 0, 0\n'
        ))
        rows, status = _gpu_readings()
        self.assertEqual(status, "partial")
        self.assertEqual(rows, [{"name": "GPU, A", "total": 8 * GIB, "free": GIB},
                                {"name": "GPU B", "total": 4 * GIB, "free": 0}])
        run.return_value = SimpleNamespace(stdout="GPU C, 10, 11\n")
        self.assertEqual(_gpu_readings(), ([], "unavailable"))
        run.side_effect = subprocess.TimeoutExpired("nvidia-smi", 2)
        self.assertEqual(_gpu_readings(), ([], "error"))
        which.return_value = None
        self.assertEqual(_gpu_readings(), ([], "not_found"))

    def test_fit_never_combines_devices_or_assumes_service_memory(self):
        machine = {"ram_available": 6 * GIB, "gpus": [{"free": 2 * GIB}, {"free": 2 * GIB}]}
        self.assertEqual(hardware_fit(3 * GIB, machine)["fit"], "Conditional")
        self.assertEqual(hardware_fit(3 * GIB, {**machine, "ram_available": GIB})["fit"], "Not Recommended")
        self.assertEqual(hardware_fit(3 * GIB, {**machine, "ram_available": None})["fit"], "Unverified")
        machine["gpus"][1]["free"] = 4 * GIB
        self.assertEqual(hardware_fit(3 * GIB, machine)["fit"], "Recommended")
        self.assertEqual(hardware_fit(3 * GIB, {**machine, "ram_available": 20 * MIB})["fit"], "Not Recommended")
        machine["group_memory"] = {"limit": 5 * GIB, "usage": 3 * GIB}
        self.assertEqual(hardware_fit(3 * GIB, machine)["fit"], "Unverified")
        machine["group_memory"] = None
        machine.update(gpus=[], gpu_status="error", ram_available=GIB)
        self.assertEqual(hardware_fit(3 * GIB, machine)["fit"], "Unverified")
        self.assertEqual(hardware_fit(None, machine)["fit"], "Unverified")

    @patch.dict("os.environ", OLLAMA_MODELS="~missing/models")
    @patch.object(Path, "expanduser", side_effect=RuntimeError("no home"))
    def test_unavailable_model_folder_keeps_device_details_usable(self, expanduser):
        self.assertIsNone(model_disk_free())
