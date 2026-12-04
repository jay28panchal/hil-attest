import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hil_attest.attestation import read_statement, verify_statement

try:
    import pytest  # noqa: F401
except ImportError:  # pragma: no cover
    pytest = None

SRC = Path(__file__).resolve().parents[1] / "src"

TESTS = """
import pytest

def test_boot():
    assert True

def test_echo():
    assert True

@pytest.mark.skip(reason="no access point")
def test_wifi():
    pass
"""


@unittest.skipIf(pytest is None, "pytest is not installed")
class PytestPluginTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "test_dut.py").write_text(TESTS, encoding="utf-8")
        (self.root / "firmware.bin").write_bytes(b"firmware")
        (self.root / "uart.log").write_text("READY\n", encoding="utf-8")
        (self.root / "dut.json").write_text(
            json.dumps({"board": "nucleo_f446re", "target": "STM32F446RE"}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _pytest(self, *args: str) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC) + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        return subprocess.run(
            [sys.executable, "-m", "pytest", "-p", "hil_attest.pytest_plugin",
             "-p", "no:cacheprovider", *args],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
        )

    def _common(self) -> list[str]:
        return [
            "--hil-attest-output", "out/attestation.json",
            "--hil-attest-artifact", "firmware.bin",
            "--hil-attest-dut", "dut.json",
            "--hil-attest-evidence", "uart.log",
        ]

    def test_writes_attestation_and_default_junit(self) -> None:
        run = self._pytest(*self._common())
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("hil-attest: wrote", run.stdout)
        junit = self.root / "out" / "attestation.junit.xml"
        self.assertTrue(junit.exists())
        statement = read_statement(self.root / "out" / "attestation.json")
        self.assertEqual(statement["predicate"]["result"], "WARNED")
        issues = verify_statement(
            statement,
            artifacts=[self.root / "firmware.bin"],
            junit=junit,
            dut=self.root / "dut.json",
            evidence=[self.root / "uart.log"],
        )
        self.assertEqual(issues, [])

    def test_uses_explicit_junitxml(self) -> None:
        run = self._pytest(*self._common(), "--junitxml", "reports/results.xml")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertTrue((self.root / "reports" / "results.xml").exists())
        self.assertFalse((self.root / "out" / "attestation.junit.xml").exists())

    def test_skipped_as_omit(self) -> None:
        run = self._pytest(*self._common(), "--hil-attest-skipped-as", "omit")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        predicate = read_statement(self.root / "out" / "attestation.json")["predicate"]
        self.assertEqual(predicate["result"], "WARNED")
        self.assertEqual(predicate["warnedTests"], [])
        for key in ("passedTests", "warnedTests", "failedTests"):
            self.assertNotIn("test_dut::test_wifi", predicate.get(key, []))
        self.assertIn("test_dut::test_boot", predicate["passedTests"])

    def test_failed_test_yields_failed_result(self) -> None:
        (self.root / "test_fail.py").write_text("def test_bad():\n    assert False\n", encoding="utf-8")
        run = self._pytest(*self._common())
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        statement = read_statement(self.root / "out" / "attestation.json")
        self.assertEqual(statement["predicate"]["result"], "FAILED")

    def test_missing_dut_is_usage_error(self) -> None:
        run = self._pytest("--hil-attest-output", "a.json", "--hil-attest-artifact", "firmware.bin")
        self.assertEqual(run.returncode, 4, run.stdout + run.stderr)
        self.assertIn("--hil-attest-dut", run.stderr)

    def test_existing_output_fails_without_force(self) -> None:
        self.assertEqual(self._pytest(*self._common()).returncode, 0)
        run = self._pytest(*self._common())
        self.assertEqual(run.returncode, 3, run.stdout + run.stderr)
        self.assertIn("FAILED to write attestation", run.stdout)
        self.assertEqual(self._pytest(*self._common(), "--hil-attest-force").returncode, 0)

    def test_disabled_without_output_option(self) -> None:
        run = self._pytest()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertNotIn("hil-attest", run.stdout)


if __name__ == "__main__":
    unittest.main()
