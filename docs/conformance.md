# in-toto conformance profile

hil-attest emits a deterministic subset of the upstream
[in-toto Statement v1](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md)
and
[Test Result v0.1](https://github.com/in-toto/attestation/blob/main/spec/predicates/test-result.md)
specifications.

## Generated statement mapping

| Upstream field | hil-attest behavior |
|---|---|
| `_type` | Always `https://in-toto.io/Statement/v1` |
| `subject` | One descriptor per firmware artifact, named by its basename (or its path under `--artifact-root`), with a SHA-256 digest |
| `predicateType` | Always `https://in-toto.io/attestation/test-result/v0.1` |
| `predicate.result` | Always `PASSED`, `WARNED`, or `FAILED` |
| `predicate.configuration` | DUT metadata, JUnit input, and optional evidence descriptors |
| `predicate.url` | Included only when supplied by the caller |
| Per-test lists | Emitted as string lists; accepted as optional during verification |

Every generated subject has the digest required by Statement v1. Every
configuration entry has a SHA-256 digest, which is stricter than the general
ResourceDescriptor requirement. Embedded DUT content is base64 encoded and its
digest is calculated over the decoded canonical JSON bytes.

## Known divergences

These are places where hil-attest's reading of the Test Result specification
is open to question. They are tracked upstream in
[in-toto/attestation#639](https://github.com/in-toto/attestation/issues/639).

### Skipped tests

The specification describes `warnedTests` as tests that passed with warnings,
and its second use case lets a policy accept a required test listed in
`passedTests` or `warnedTests`. A skipped test did not run, so a policy written
that way would accept a required test that never ran.

- By default `create` lists skipped JUnit tests in `warnedTests` and sets the
  result to `WARNED`.
- `create --skipped-as omit` (pytest: `--hil-attest-skipped-as omit`) leaves
  skipped tests out of all three lists. The result is still `WARNED`, so a
  skipped test is never reported as `PASSED`.
- `verify --require-passed-test` only accepts names in `passedTests`, so
  hil-attest's own policy gate never accepts a skipped test in either mode.

pytest writes an expected failure (`xfail`) as `<skipped type="pytest.xfail">`.
hil-attest treats it as a skipped test in both modes: the test ran, but an
expected failure does not show that the behaviour works, so it must never
satisfy a required-test policy. A non-strict unexpected pass (`xpass`) carries
no marker in JUnit and is listed in `passedTests`; set `xfail_strict = true` in
your pytest configuration if an xpass should fail the run instead.

If you consume hil-attest statements with another policy engine, do not treat
`warnedTests` as proof that a test ran. Tracking issue:
[hil-attest#1](https://github.com/jay28panchal/hil-attest/issues/1).

A test the runner never collected, for example a new test file outside the
runner's configured paths, appears in none of the three lists. The lists alone
therefore cannot show that all tests ran. Gate releases on an expected set kept
outside the run: `verify --require-passed-test NAME` (repeatable) fails when a
required test is skipped, failed, or missing.

### Run outputs in configuration

The specification defines `configuration` as the configuration used for the
test run and points to logs through `url`. hil-attest also places the JUnit XML
and evidence logs, which are outputs of the run, in `configuration`. Their
digests change from run to run, so a policy that compares `configuration` with
an expected set should pin only the `dut` entry. The layout will change only
after the upstream question is answered. Tracking issue:
[hil-attest#2](https://github.com/jay28panchal/hil-attest/issues/2).

## Validation boundary

The `verify` command validates the hil-attest profile and recomputes supplied
file digests. It is not a general validator for every legal in-toto extension,
digest algorithm, envelope, or predicate type. It accepts omitted optional
Test Result per-test lists and ignores unknown fields as required by in-toto's
forward-compatible parsing model.

The upstream protobuf definitions explicitly leave field validation to users,
and the in-toto project is still discussing JSON Schema support. For that
reason, this project uses focused conformance tests rather than claiming that a
protobuf decode alone proves semantic validity.

## Security boundary

Conformance is not authenticity. A bare JSON statement is unsigned and cannot
prove which runner produced it or that physical hardware was present. Release
policy must separately authenticate a trusted HIL runner and authorize the
expected DUT configuration.
