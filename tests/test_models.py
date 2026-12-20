import unittest
from subprocess import CompletedProcess
from unittest.mock import patch

from models import installed_models


class ModelSetupTests(unittest.TestCase):
    @patch("models.time.sleep")
    @patch("models.subprocess.run")
    def test_upgrade_retries_without_downloading(self, run, sleep):
        run.side_effect = [
            CompletedProcess([], 1, "", "Error: upgrade in progress..."),
            CompletedProcess([], 0, "NAME ID\nqwen3:4b abc", ""),
        ]
        self.assertIn("qwen3:4b", installed_models())
        sleep.assert_called_once_with(5)

    @patch("models.time.sleep")
    @patch("models.subprocess.run")
    def test_other_errors_stop_immediately(self, run, sleep):
        run.return_value = CompletedProcess([], 1, "", "Connection failed")
        with self.assertRaisesRegex(SystemExit, "Connection failed"):
            installed_models()
        sleep.assert_not_called()
