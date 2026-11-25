# hil-attest change log

Updated: 2026-10-27

## Current objective

Validate whether a vendor-neutral hardware-in-the-loop test-attestation tool
solves a real open-source need, while maintaining an executable MVP that can
bind firmware artifacts to JUnit results, privacy-safe DUT metadata, and test
evidence.

The project must earn adoption through genuine usefulness. It is not a
guaranteed or automatic route to any OpenAI program benefit.

## Repository state

- Workspace: /home/jay/jay-work/personal/hil-attest
- Branch: main
- Repository: initialized locally
- Remote: origin at https://github.com/jay28panchal/hil-attest.git
- Commit state: current pushed tip is b57c935; the 2026-10-27 research and
  physical-pilot documentation changes are local and uncommitted
- Publication state: public at https://github.com/jay28panchal/hil-attest
- Program application: not submitted

Do not create additional commits or pushes, publish a package, or submit an
application without explicit user instruction.

## 2026-10-27 — Independent project comparison and nRF54LM20 physical pilot

The 67-page `Embedded Open-Source Project Research.pdf` was reviewed in full,
including its twelve candidates, top-three evaluations, implementation plan,
and OpenAI program-fit assessment. The report ranks `faultwarden` first,
`sysbuild-doctor` second, and `hilbench` third. Current primary-source checks
materially weakened the report's `faultwarden` recommendation:

- Zephyr issue #82827 has been closed, with a participant identifying commit
  9cdb07cb5 as its fix.
- Zephyr issue #78788 is closed, and #74195 was closed after PR #74906 added
  the requested Cortex-M thread coredump support.
- The unresolved flash-backend ISR problem in #59116/#70915 remains real, but
  its discussion shows that simply skipping a semaphore is not generally safe
  for external SPI flash or an interrupted transaction.
- A separate public repository already uses the `FaultWarden` name.
- The PDF's lower-ranked chart labels do not consistently match its twelve
  detailed candidate names, so its exact score ordering should not be treated
  as a reproducible current result.

Decision: do not replace `hil-attest` with a new `faultwarden` repository now.
Continue `hil-attest` only through a short, evidence-gated validation period.
It has a working public implementation and no direct HIL-to-in-toto/JUnit
competitor was found in targeted GitHub searches, but the interoperability gap
is still a hypothesis until external maintainers validate it. If validation
fails, reassess `sysbuild-doctor` against current Zephyr/NCS behavior before
creating another repository.

Official OpenAI material confirms that there is no project that guarantees a
six-month ChatGPT Pro benefit. Selection is discretionary and considers real
repository usage, ecosystem importance, active maintenance, maintainer role,
and program capacity. `hil-attest` currently has zero stars, forks, external
issues, and pull requests, so applying now is not recommended.

### Physical nRF54LM20 pilot

A read-only pilot used the connected nRF54LM20B through the J-Link probe ending
in `60` and `/dev/ttyUSB0` at 230400 baud. Raw probe identifiers and UART bytes
were not copied into project evidence.

- Device identification confirmed `nRF54LM20B`, `NRF54L_FAMILY`, and
  `NRF54LM20B_xxAA_ENGB`.
- The current `RPW.elf` SHA-256 is
  `340df26567984396d4746873b4b11efbf9301cbadd45426088ccf3d7d773f016`.
- Read-only `nrfutil device fw-verify` failed because flash did not match the
  ELF-derived Intel HEX at segment `0x00016800`.
- A five-second UART observation received 2 bytes and no line terminator, so
  UART liveness was recorded as inconclusive.
- A privacy-safe physical-pilot JUnit file, DUT metadata, and evidence summary
  were created under `/tmp/hil-attest-nrf54lm20-pilot/`.
- `hil-attest create` produced a deterministic statement for the exact ELF.
  `hil-attest verify` passed with required result `FAILED`, board
  `nrf54lm20b_xxaa_engb`, and target `nRF54LM20B`.
- `hil-attest inspect` reported one passed test, one warned/skipped test, and
  one failed test. This is a genuine physical-hardware workflow result, not a
  claim that the firmware passed.

### Verification and limitations

- The repository code was not changed during this task.
- The generated pilot attestation is local temporary evidence and is unsigned.
- The current artifact mismatch prevents a passing firmware-bound pilot.
- The UART sample was too small to demonstrate application logging.
- No external adoption, maintainer review, release, or OpenAI acceptance exists.
- No commit or push was performed; explicit authorization is still required.

### Read-only artifact-identification follow-up

The available firmware set was expanded after the initial pilot. `RPS3.elf`,
`RP.elf`, `RPOTA.elf`, and `RPW.elf` were converted to Intel HEX and compared
to the connected target with read-only `nrfutil device fw-verify`. All four
failed at the first application segment, `0x00016800`.

A read-only snapshot of the application flash range `0x00016800` through the
end of application code memory was then saved locally as
`/tmp/current-nrf54lm20-app.hex`:

- Readback size: 1,992,704 bytes.
- Intel HEX SHA-256:
  `5873538fc476edee8021629439ce2c6d0c10fe0188872bb36aafaaaf67f3f8c2`.
- Binary SHA-256:
  `21a4e599f20373b0b931cd62bd41ddfaec2230146a9655d96f271471f03eb1ca`.
- 215 comparable ELF files under `/home/jay/LOGS` were checked against the
  readback's loadable flash bytes. No exact match was found; the closest match
  was only 15.6034%, so the current build remains unidentified.
- A second UART observation at 230400 baud ran for 30 seconds and received no
  bytes. UART liveness remains inconclusive.

A second local physical attestation was created under
`/tmp/hil-attest-nrf54lm20-readback/`, using the exact flash readback as its
subject. Verification passed with required result `WARNED`, required board and
target, both passing test gates, and recomputed artifact/JUnit/DUT/evidence
digests. Inspection reported two passed tests, two warned/skipped tests, and
zero failures.

The readback and its attestation remain local because application flash can
contain proprietary or sensitive material. No flash, erase, reset, or other
target mutation was performed.

### Next actions

1. Obtain the exact currently flashed ELF/HEX, or deliberately flash an
   authorized known test image, then repeat the read-only verification and UART
   test to produce a passing physical attestation.
2. After authorization to contact external maintainers, request feedback from
   in-toto, pytest-embedded, Zephyr/Twister, and labgrid maintainers.
3. Require at least three external trial users, two non-author issues or
   discussions, and one downstream CI/HIL reference before applying to the
   OpenAI program.
4. Stop or pivot if five maintainer interviews reject the gap or if a 60-day
   outreach period produces no external trial user.

## 2026-10-26 — Conformance, signed-publication path, and support baselines

The user asked work to continue and subsequently authorized committing and
pushing this tested batch. Package publication, program application, and
maintainer contact remain unauthorized and were not performed.

### Research findings

- The official in-toto Test Result v0.1 specification makes `passedTests`,
  `warnedTests`, and `failedTests` optional. The old verifier incorrectly
  required all three and inferred `PASSED` when they were absent.
- The upstream protobuf definitions explicitly leave field validation to
  consumers. There is no stable upstream JSON Schema to vendor as a complete
  semantic validator, so conformance is documented as a tested subset.
- GitHub's official `actions/attest@v4` custom mode accepts a predicate object,
  predicate type, and subject path. It creates and signs the surrounding
  in-toto statement; passing hil-attest's complete statement would duplicate
  that wrapper.
- Official 2026 lifecycle information supports Ubuntu 24.04 LTS, Windows 11
  25H2, and macOS 15 as defensible maintained minimums. GitHub provides pinned
  runner labels for Ubuntu 24.04, Windows Server 2025, and macOS 15.
- Current official GitHub Action documentation uses `actions/checkout@v7` and
  `actions/setup-python@v7`, which run on Node.js 24 and remove the prior CI
  deprecation warnings.

### Implemented

- Accept omitted optional Test Result per-test lists.
- Validate the result enum and reject only contradictions established by
  non-empty failure or warning lists.
- Convert malformed subject/configuration digest objects into validation
  issues instead of uncaught exceptions.
- Detect duplicate descriptor names independently of digest validity and
  normalize snake_case, kebab-case, and camelCase privacy-sensitive DUT keys.
- Make `inspect` safe for malformed predicate, subject, digest, and test-list
  shapes.
- Add `export-predicate` for GitHub/Sigstore publication tools; it validates the
  statement before writing the predicate atomically.
- Add release-policy checks for required overall result, DUT board, DUT target,
  and named passing tests through `verify` CLI flags.
- Add conformance mapping and signed GitHub artifact-attestation guidance,
  including least-privilege permissions, pinned tool checkout, consumer
  verification, and self-hosted HIL runner warnings.
- Replace ambiguous Windows 10/macOS 12/current-Linux claims with documented
  Ubuntu 24.04 LTS, Windows 11 25H2, and macOS 15 support baselines.
- Pin CI OS images and upgrade checkout/setup-python to v7.
- Expand the suite from 11 to 18 tests.

### Verification

All checks remain host-side or fixture-based; no physical hardware was used.

- `python3 -m compileall -q src tests`: passed.
- `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 18 tests passed.
- Wheel build without dependency downloads: passed; generated
  `hil_attest-0.1.0-py3-none-any.whl`. Wheel archives include build metadata,
  so no reproducible-wheel digest is claimed.
- Example create and full file-digest verification: passed.
- Example predicate export: passed.
- Updated GitHub Actions workflow parsed successfully as YAML.
- `git diff --check`: passed.

### Current limitations

- The new pinned CI matrix has not run on GitHub because these changes are not
  committed or pushed.
- Generated statement JSON is deterministic, but reproducible wheel archives
  are not yet part of the project guarantee.
- The signed GitHub attestation workflow is documented but has not executed on
  a controlled HIL runner, and no signed Test Result has been published.
- There is still no physical nRF52, ESP32, STM32, or other board result.
- `verify` validates the hil-attest SHA-256 profile, not every legal in-toto
  digest algorithm, envelope, predicate type, or extension.
- There is no external adoption, maintainer review, release, or program
  acceptance evidence.

## 2026-10-26 — Public repository and first CI run

The user authorized proceeding after the initial commit. Created the public
GitHub repository, configured origin, and pushed main at e3f599f.
The user subsequently authorized committing and pushing this publication and
CI handoff record.

Repository metadata:

- Description: Vendor-neutral in-toto attestations for embedded
  hardware-in-the-loop test evidence
- License detected by GitHub: MIT
- Topics: attestation, embedded, firmware, hardware-in-the-loop, in-toto,
  pytest, supply-chain-security, zephyr
- Issues: enabled

GitHub Actions run 40294115019 passed all six jobs:

- Ubuntu latest: Python 3.10 and 3.13
- macOS latest: Python 3.10 and 3.13
- Windows latest: Python 3.10 and 3.13

Every job passed installation, the 11-test suite, and the example create/verify
round trip. GitHub emitted non-failing warnings that actions/checkout@v4 and
actions/setup-python@v5 target deprecated Node.js 20 and are being forced onto
Node.js 24. Upgrade those actions when stable successor releases are selected.

## 2026-10-26 — Research, project selection, and MVP

The user explicitly authorized the first repository commit. That authorization
covers the initial tested project snapshot only and does not authorize a remote
repository or push.

### Research decision

Research rejected another generic UART/RTT viewer because mature or active
alternatives already cover that space, including SEGGER RTT Viewer, Serial
Studio, LogScope, Cortex-Debug, and newer crash-analysis tools.

The selected experiment is hil-attest: create portable in-toto Test Result
statements that bind exact firmware digests to hardware-test results and
evidence. Existing foundations address adjacent layers:

- GitHub artifact attestations cover build provenance.
- in-toto defines a generic Test Result predicate.
- pytest-embedded, Zephyr, labgrid, and similar systems execute embedded tests.

The hypothesis is that a small interoperability layer connecting those outputs
is useful. This remains a hypothesis until external maintainers and users
validate it.

### Implemented

- Dependency-free Python 3.10+ package and CLI.
- create command supporting multiple firmware artifacts.
- JUnit XML parsing with passed, skipped/warned, and failed test lists.
- Deterministic in-toto Statement v1 / Test Result v0.1 JSON.
- Canonical embedded DUT metadata requiring board and target.
- Default rejection of raw serial numbers, MAC/IP addresses, and similar
  identifiers.
- SHA-256 descriptors for firmware, JUnit XML, and arbitrary evidence files.
- verify command for structure, consistency, embedded metadata, firmware,
  JUnit, DUT, and evidence digests.
- inspect command for a compact human-readable summary.
- Atomic output writing.
- Cross-platform GitHub Actions matrix for Python 3.10 and 3.13 on Ubuntu,
  Windows, and macOS.
- MIT license, security policy, contribution guide, examples, integration
  recipes, and design rationale.
- Repository-local AGENTS.md requiring change-log and AI_UPDATE maintenance
  after completed tasks.
- A project-specific deep-research prompt.
- A separate, general prompt for discovering and evaluating entirely new
  open-source project ideas:
  docs/new-oss-project-discovery-prompt.md.

### Verification

All verification below used fixtures or host-side tests, not physical hardware.

- rtk proxy python3 -m compileall -q src tests
  - Passed.
- rtk proxy env PYTHONPATH=src python3 -m unittest discover -s tests -v
  - Passed: 11 tests.
- Example create command using examples/firmware.bin, results.xml, dut.json,
  and uart.log
  - Passed; generated /tmp/hil-attest-example.json.
- Example verify command recomputing all four input classes
  - Passed: valid attestation.
- rtk proxy python3 -m pip wheel --no-deps --no-build-isolation .
  - Passed after the final verifier extension; built
    hil_attest-0.1.0-py3-none-any.whl.

### Limitations at the initial MVP snapshot

- No real nRF, ESP32, STM32, Zephyr, or other physical-board test has run.
- Output is unsigned; it links digests but does not authenticate the producer
  or prove that a physical test occurred.
- Output has not yet been validated against upstream machine-readable in-toto
  schemas.
- No Sigstore/cosign or GitHub attestation publication workflow exists.
- No replay protection or trusted HIL worker identity exists.
- Only JUnit XML is parsed; framework-specific metadata adapters are pending.
- CI is defined but has not run on GitHub because the repository is local.
- No external users, reviews, issues, downloads, releases, or adoption exist.
- The MIT license is a local initial choice and can be reconsidered before the
  first public release.

## Next actions

1. Confirm the six-job pinned OS matrix passes on GitHub after the authorized
   push.
2. Execute the signed custom-attestation example on a controlled HIL runner;
   do not substitute fixture results for a physical-board claim.
3. Run a documented physical nRF52840 pilot, then an ESP32 pilot.
4. Ask in-toto, pytest-embedded, Zephyr, and labgrid maintainers whether the
   interoperability gap is real, but only after authorization to contact them.
5. Run the general discovery prompt independently and compare its winner
   against hil-attest; accept a pivot or no-go result.
6. Add adapters only after real workflows demonstrate required metadata.

## Handoff

Start here, then read:

- ../AI_UPDATE/hil-attest/INDEX.md
- ../AI_UPDATE/hil-attest/initial_research_mvp_20261026.md
- docs/design.md
- docs/conformance.md
- docs/github-attestations.md
- docs/platform-support.md
- docs/new-oss-project-discovery-prompt.md

The source package is small, but the files above are the authoritative project
state and should be sufficient for normal continuation without reading every
source file.

