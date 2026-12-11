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

    def test_artifact_root(self) -> None:
        for version in ("v1", "v2"):
            (self.root / "build" / version).mkdir(parents=True)
            (self.root / "build" / version / "app.bin").write_bytes(version.encode())
        run = self._pytest(
            "--hil-attest-output", "out/attestation.json",
            "--hil-attest-artifact", "build/v1/app.bin",
            "--hil-attest-artifact", "build/v2/app.bin",
            "--hil-attest-artifact-root", "build",
            "--hil-attest-dut", "dut.json",
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        statement = read_statement(self.root / "out" / "attestation.json")
        self.assertEqual(
            [subject["name"] for subject in statement["subject"]],
            ["v1/app.bin", "v2/app.bin"],
        )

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

    def test_junit_rewritten_by_another_plugin_is_hashed_after(self) -> None:
        # pytest-embedded rewrites the JUnit report in a trylast pytest_sessionfinish.
        (self.root / "conftest.py").write_text(
            "import pytest\n\n"
            "class Rewriter:\n"
            "    @pytest.hookimpl(trylast=True)\n"
            "    def pytest_sessionfinish(self, session):\n"
            "        path = session.config.option.xmlpath\n"
            "        with open(path, 'a', encoding='utf-8') as stream:\n"
            "            stream.write('<!-- rewritten -->\\n')\n\n"
            "def pytest_configure(config):\n"
            "    config.pluginmanager.register(Rewriter())\n",
            encoding="utf-8",
        )
        run = self._pytest(*self._common())
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("hil-attest: wrote", run.stdout)
        junit = self.root / "out" / "attestation.junit.xml"
        self.assertIn("rewritten", junit.read_text(encoding="utf-8"))
        issues = verify_statement(
            read_statement(self.root / "out" / "attestation.json"),
            junit=junit,
        )
        self.assertEqual(issues, [])

    def test_disabled_without_output_option(self) -> None:
        run = self._pytest()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertNotIn("hil-attest", run.stdout)


EMBEDDED_CONFTEST = """
import types
import pytest

@pytest.fixture
def embedded_services():
    return {services!r}

@pytest.fixture
def target():
    return {target!r}

@pytest.fixture
def dut(target, embedded_services):
    return types.SimpleNamespace(target={detected!r})
"""

EMBEDDED_TESTS = """
def test_boot(dut):
    assert dut is not None
"""


@unittest.skipIf(pytest is None, "pytest is not installed")
class PytestEmbeddedMetadataTests(unittest.TestCase):
    """Fixtures named like pytest-embedded's stand in for the real plugin."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "test_embedded.py").write_text(EMBEDDED_TESTS, encoding="utf-8")
        (self.root / "firmware.bin").write_bytes(b"firmware")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _conftest(self, services="esp,idf", target="esp32s3", detected=None) -> None:
        (self.root / "conftest.py").write_text(
            EMBEDDED_CONFTEST.format(services=services, target=target, detected=detected),
            encoding="utf-8",
        )

    def _pytest(self, *args: str) -> subprocess.CompletedProcess:
        return PytestPluginTests._pytest(self, "--hil-attest-output", "out/a.json",
                                         "--hil-attest-artifact", "firmware.bin", *args)

    def _dut(self) -> dict:
        return json.loads((self.root / "out" / "a.dut.json").read_text(encoding="utf-8"))

    def _report_targets(self, value: str) -> None:
        # Stands in for pytest-embedded#454: the effective target recorded on each testcase.
        with (self.root / "conftest.py").open("a", encoding="utf-8") as stream:
            stream.write(
                "\n@pytest.fixture(autouse=True)\n"
                "def _record_target(record_xml_attribute):\n"
                f"    record_xml_attribute('target', {value!r})\n"
            )

    def test_reported_target_preferred_over_fixture(self) -> None:
        self._conftest(target="auto", detected=None)
        self._report_targets("esp32c3")
        run = self._pytest("--hil-attest-board", "devkitc", "-o", "junit_family=xunit1")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self._dut()["target"], "esp32c3")

    def test_reported_target_wins_over_fixture_value(self) -> None:
        self._conftest(target="esp32s3")
        self._report_targets("esp32c3")
        run = self._pytest("--hil-attest-board", "devkitc", "-o", "junit_family=xunit1")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self._dut()["target"], "esp32c3")

    def test_reported_multi_dut_targets_fail(self) -> None:
        self._conftest(target="esp32|esp32c3")
        self._report_targets("esp32|esp32c3")
        run = self._pytest("--hil-attest-board", "devkitc", "-o", "junit_family=xunit1")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("several targets (esp32, esp32c3)", run.stdout)

    def test_reported_target_checked_against_dut_file(self) -> None:
        self._conftest(target="auto")
        self._report_targets("esp32c3")
        (self.root / "dut.json").write_text(
            json.dumps({"board": "devkitc", "target": "esp32s3"}), encoding="utf-8"
        )
        run = self._pytest("--hil-attest-dut", "dut.json", "-o", "junit_family=xunit1")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("pytest-embedded used 'esp32c3'", run.stdout)

    def test_installed_but_unused_pytest_embedded_is_plain_pytest(self) -> None:
        (self.root / "conftest.py").write_text(
            "class Stub:\n    pass\n\n"
            "def pytest_addhooks(pluginmanager):\n"
            "    pluginmanager.register(Stub(), 'pytest_embedded')\n",
            encoding="utf-8",
        )
        (self.root / "test_embedded.py").write_text("def test_ok():\n    pass\n", encoding="utf-8")
        run = self._pytest("--hil-attest-board", "b", "--hil-attest-target", "esp32s3")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self._dut(), {"board": "b", "target": "esp32s3", "runner": "pytest"})

    def test_generates_dut_metadata_from_fixtures(self) -> None:
        self._conftest()
        run = self._pytest("--hil-attest-board", "esp32-s3-devkitc")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(
            self._dut(),
            {"board": "esp32-s3-devkitc", "target": "esp32s3",
             "runner": "pytest-embedded", "services": ["esp", "idf"]},
        )
        statement = read_statement(self.root / "out" / "a.json")
        issues = verify_statement(
            statement,
            artifacts=[self.root / "firmware.bin"],
            junit=self.root / "out" / "a.junit.xml",
            dut=self.root / "out" / "a.dut.json",
        )
        self.assertEqual(issues, [])

    def test_auto_target_uses_detected_chip(self) -> None:
        self._conftest(target="auto", detected="esp32c6")
        run = self._pytest("--hil-attest-board", "devkit")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self._dut()["target"], "esp32c6")

    def test_emulated_service_is_marked(self) -> None:
        self._conftest(services="idf,qemu", target="esp32")
        run = self._pytest("--hil-attest-board", "qemu-esp32")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIs(self._dut()["emulated"], True)

    def test_dut_file_target_mismatch_fails(self) -> None:
        self._conftest(target="esp32s3")
        (self.root / "dut.json").write_text(
            json.dumps({"board": "devkitc", "target": "ESP32"}), encoding="utf-8"
        )
        run = self._pytest("--hil-attest-dut", "dut.json")
        self.assertEqual(run.returncode, 3, run.stdout + run.stderr)
        self.assertIn("pytest-embedded used 'esp32s3'", run.stdout)
        (self.root / "dut.json").write_text(
            json.dumps({"board": "devkitc", "target": "ESP32-S3".replace("-", "")}),
            encoding="utf-8",
        )
        self.assertEqual(self._pytest("--hil-attest-dut", "dut.json").returncode, 0)

    def test_target_option_conflict_and_missing_target(self) -> None:
        self._conftest(target="esp32s3")
        run = self._pytest("--hil-attest-board", "b", "--hil-attest-target", "esp32")
        self.assertEqual(run.returncode, 3, run.stdout + run.stderr)
        self.assertIn("--hil-attest-target is 'esp32'", run.stdout)
        (self.root / "conftest.py").unlink()
        (self.root / "test_embedded.py").write_text("def test_ok():\n    pass\n", encoding="utf-8")
        run = self._pytest("--hil-attest-board", "b", "--hil-attest-force")
        self.assertEqual(run.returncode, 3, run.stdout + run.stderr)
        self.assertIn("no target", run.stdout)
        run = self._pytest("--hil-attest-board", "b", "--hil-attest-target", "nRF52832_xxAA",
                           "--hil-attest-force")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self._dut(), {"board": "b", "target": "nRF52832_xxAA", "runner": "pytest"})


if __name__ == "__main__":
    unittest.main()
