# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- pytest plugin (`pip install "hil-attest[pytest]"`): `--hil-attest-output`,
  `--hil-attest-artifact`, `--hil-attest-dut`, `--hil-attest-evidence`,
  `--hil-attest-run-url` and `--hil-attest-force` write the attestation when the
  session ends.

## [0.1.0] - 2026-12-02

### Added

- `create`: build an in-toto Statement with a Test Result v0.1 predicate from
  JUnit XML, DUT metadata, firmware artifacts and optional evidence logs.
- `verify`: check the statement profile, result consistency and supplied file
  digests offline.
- Policy gates: `--require-result`, `--require-board`, `--require-target` and
  `--require-passed-test`.
- `export-predicate`: emit the predicate alone for signing tools such as
  GitHub artifact attestations.
- `inspect`: print a compact summary.
- Rejection of raw serial numbers, MAC addresses and IP addresses in DUT
  metadata by default.
- Deterministic output: no timestamps or absolute host paths.
- Examples for nRF52840 (pytest-embedded), STM32 (Ceedling/Unity) and ESP32
  (pytest-embedded), exercised in CI.
- CI on Ubuntu, Windows and macOS for Python 3.10 and 3.13.

[Unreleased]: https://github.com/jay28panchal/hil-attest/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/jay28panchal/hil-attest/releases/tag/v0.1.0
