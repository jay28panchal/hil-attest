"""pytest plugin that writes a hil-attest statement when the test session ends."""

from __future__ import annotations

from pathlib import Path

import pytest

from .attestation import create_statement, write_statement
from .junit import SKIPPED_MODES

_SETTINGS = pytest.StashKey[dict]()
_SUMMARY = pytest.StashKey[str]()


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("hil-attest", "hardware-in-the-loop test attestation")
    group.addoption(
        "--hil-attest-output",
        metavar="PATH",
        help="write an in-toto attestation here when the session ends (enables the plugin)",
    )
    group.addoption(
        "--hil-attest-artifact",
        action="append",
        default=[],
        metavar="PATH",
        help="firmware file that was tested; repeatable",
    )
    group.addoption("--hil-attest-dut", metavar="PATH", help="DUT metadata JSON file")
    group.addoption(
        "--hil-attest-evidence",
        action="append",
        default=[],
        metavar="PATH",
        help="log or other evidence file to bind; repeatable",
    )
    group.addoption("--hil-attest-run-url", metavar="URL", help="CI or lab run link")
    group.addoption(
        "--hil-attest-skipped-as",
        choices=SKIPPED_MODES,
        default="warned",
        help="list skipped tests in warnedTests (default) or omit them from all lists",
    )
    group.addoption(
        "--hil-attest-force",
        action="store_true",
        help="replace an existing attestation file",
    )


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    output = config.getoption("hil_attest_output")
    if not output or hasattr(config, "workerinput"):
        return

    base = config.invocation_params.dir
    artifacts = [base / p for p in config.getoption("hil_attest_artifact")]
    dut = config.getoption("hil_attest_dut")
    if not artifacts:
        raise pytest.UsageError("--hil-attest-output requires at least one --hil-attest-artifact")
    if not dut:
        raise pytest.UsageError("--hil-attest-output requires --hil-attest-dut")

    output_path = (base / output).resolve()
    # The attestation is built from JUnit XML, so produce it next to the output when not requested.
    if not config.option.xmlpath:
        config.option.xmlpath = str(output_path.with_suffix(".junit.xml"))

    config.stash[_SETTINGS] = {
        "output": output_path,
        "artifacts": artifacts,
        "dut": base / dut,
        "evidence": [base / p for p in config.getoption("hil_attest_evidence")],
        "junit": (base / config.option.xmlpath).resolve(),
        "run_url": config.getoption("hil_attest_run_url"),
        "force": config.getoption("hil_attest_force"),
        "skipped_as": config.getoption("hil_attest_skipped_as"),
    }


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session) -> None:
    settings = session.config.stash.get(_SETTINGS, None)
    if settings is None:
        return
    try:
        statement = create_statement(
            artifacts=settings["artifacts"],
            junit=settings["junit"],
            dut=settings["dut"],
            evidence=settings["evidence"],
            run_url=settings["run_url"],
            skipped_as=settings["skipped_as"],
        )
        write_statement(settings["output"], statement, force=settings["force"])
    except (OSError, ValueError) as error:
        session.config.stash[_SUMMARY] = f"hil-attest: FAILED to write attestation: {error}"
        session.exitstatus = pytest.ExitCode.INTERNAL_ERROR
        return
    result = statement["predicate"]["result"]
    session.config.stash[_SUMMARY] = f"hil-attest: wrote {settings['output']} (result: {result})"


def pytest_terminal_summary(terminalreporter, config: pytest.Config) -> None:
    message = config.stash.get(_SUMMARY, None)
    if message:
        terminalreporter.write_sep("-", message)
