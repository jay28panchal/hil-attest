"""pytest plugin that writes a hil-attest statement when the test session ends."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .attestation import create_statement, load_dut_metadata, write_statement
from .junit import SKIPPED_MODES, parse_junit

_SETTINGS = pytest.StashKey[dict]()
_SUMMARY = pytest.StashKey[str]()
_OBSERVED = pytest.StashKey[dict]()

# pytest-embedded services that run the firmware without a physical board.
_EMULATED_SERVICES = {"qemu", "wokwi", "espemu"}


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
    group.addoption(
        "--hil-attest-artifact-root",
        metavar="DIR",
        help="name artifacts by their path under DIR instead of their basename",
    )
    group.addoption("--hil-attest-dut", metavar="PATH", help="DUT metadata JSON file")
    group.addoption(
        "--hil-attest-board",
        metavar="NAME",
        help="board name; with it, DUT metadata is generated and --hil-attest-dut is not needed",
    )
    group.addoption(
        "--hil-attest-target",
        metavar="NAME",
        help="target chip for generated DUT metadata (default: pytest-embedded's target)",
    )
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
    root = config.getoption("hil_attest_artifact_root")
    dut = config.getoption("hil_attest_dut")
    board = config.getoption("hil_attest_board")
    if not artifacts:
        raise pytest.UsageError("--hil-attest-output requires at least one --hil-attest-artifact")
    if not dut and not board:
        raise pytest.UsageError(
            "--hil-attest-output requires --hil-attest-dut or --hil-attest-board"
        )

    output_path = (base / output).resolve()
    # The attestation is built from JUnit XML, so produce it next to the output when not requested.
    if not config.option.xmlpath:
        config.option.xmlpath = str(output_path.with_suffix(".junit.xml"))

    config.stash[_SETTINGS] = {
        "output": output_path,
        "artifacts": artifacts,
        "artifact_root": base / root if root else None,
        "dut": base / dut if dut else None,
        "board": board,
        "target": config.getoption("hil_attest_target"),
        "evidence": [base / p for p in config.getoption("hil_attest_evidence")],
        "junit": (base / config.option.xmlpath).resolve(),
        "run_url": config.getoption("hil_attest_run_url"),
        "force": config.getoption("hil_attest_force"),
        "skipped_as": config.getoption("hil_attest_skipped_as"),
    }
    config.stash[_OBSERVED] = {
        "targets": set(),
        "services": set(),
    }


def _values(value):
    return value if isinstance(value, (list, tuple)) else (value,)


@pytest.hookimpl(hookwrapper=True)
def pytest_fixture_setup(fixturedef, request):
    outcome = yield
    observed = request.config.stash.get(_OBSERVED, None)
    if observed is None or fixturedef.argname not in ("target", "dut", "embedded_services"):
        return
    try:
        result = outcome.get_result()
    except BaseException:
        return
    for value in _values(result):
        if fixturedef.argname == "dut":
            value = getattr(value, "target", None)
        if not isinstance(value, str) or not value or value == "auto":
            continue
        if fixturedef.argname == "embedded_services":
            observed["services"].update(v.strip() for v in value.split(",") if v.strip())
        else:
            observed["targets"].add(value)


def _reported_targets(settings: dict) -> tuple[str, ...]:
    try:
        return parse_junit(settings["junit"]).targets
    except (OSError, ValueError):
        return ()


def _dut_file(settings: dict, observed: dict) -> Path:
    """Return the DUT metadata file, generating it when only a board name was given."""
    # A target the report records per testcase is the effective one; fixtures are the fallback.
    reported = _reported_targets(settings)
    targets = {t.lower(): t for t in (reported or observed["targets"])}
    if len(targets) > 1:
        raise ValueError(
            "the session used several targets (" + ", ".join(sorted(targets.values())) + "); "
            "pass one --hil-attest-dut per target run"
        )
    seen = next(iter(targets.values()), None)

    if settings["dut"] is not None:
        declared = str(load_dut_metadata(settings["dut"]).get("target", ""))
        if seen and declared.lower() != seen.lower():
            raise ValueError(
                f"DUT metadata says target {declared!r} but pytest-embedded used {seen!r}"
            )
        return settings["dut"]

    target = settings["target"] or seen
    if not target:
        raise ValueError(
            "no target: pass --hil-attest-target, or run pytest-embedded with --target"
        )
    if settings["target"] and seen and settings["target"].lower() != seen.lower():
        raise ValueError(
            f"--hil-attest-target is {settings['target']!r} but pytest-embedded used {seen!r}"
        )
    metadata = {"board": settings["board"], "target": target}
    services = sorted(observed["services"])
    # Installed is not enough: only a run that used its fixtures counts as pytest-embedded.
    used = services or observed["targets"] or reported
    metadata["runner"] = "pytest-embedded" if used else "pytest"
    if services:
        metadata["services"] = services
        if _EMULATED_SERVICES.intersection(services):
            metadata["emulated"] = True
    path = settings["output"].with_suffix(".dut.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


# A wrapper runs after every plain pytest_sessionfinish, including trylast ones that
# rewrite the JUnit report (pytest-embedded does), so the final file is hashed.
@pytest.hookimpl(hookwrapper=True, trylast=True)
def pytest_sessionfinish(session: pytest.Session):
    yield
    settings = session.config.stash.get(_SETTINGS, None)
    if settings is None:
        return
    try:
        dut = _dut_file(settings, session.config.stash[_OBSERVED])
        statement = create_statement(
            artifacts=settings["artifacts"],
            junit=settings["junit"],
            dut=dut,
            evidence=settings["evidence"],
            run_url=settings["run_url"],
            skipped_as=settings["skipped_as"],
            artifact_root=settings["artifact_root"],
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
