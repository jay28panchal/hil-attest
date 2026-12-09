# Zephyr on QEMU, with a signed attestation

A small Zephyr ztest suite (CRC-16, a ring buffer and a kernel timing check)
that runs under Twister on the emulated `qemu_cortex_m3` board. The workflow
[`.github/workflows/zephyr-qemu.yml`](../../.github/workflows/zephyr-qemu.yml)
shows the whole path from test run to a signed, verifiable Test Result:

1. Twister builds the app against Zephyr v4.5.0 and runs it in QEMU.
2. The [hil-attest action](../../action.yml) from the same commit binds
   `zephyr.elf` to the Twister JUnit report, `dut.json` and the QEMU console
   log.
3. Its gate requires `PASSED`, board `qemu_cortex_m3`, the three test names,
   kept in the workflow rather than taken from the run, and the build ID the
   firmware prints (`require-build-id-in-log`).
4. With `sign: true` it passes the predicate to `actions/attest`, which signs
   it with Sigstore and records it on GitHub.
5. `gh attestation verify` checks the signature and prints the result.

The run is emulated, and `dut.json` says so (`"emulated": true`). For a run on
physical hardware, see [`../nrf52-uart/`](../nrf52-uart/).

## Build ID

Zephyr links with `--build-id=none`. [CMakeLists.txt](CMakeLists.txt) turns
the GNU build ID back on with `zephyr_ld_options(-Wl,--build-id=sha1)` and
keeps the note in flash through [build_id.ld](build_id.ld); the suite's setup
function prints it as `build-id: <hex>` before the tests run. The release gate
then checks that the ID in `zephyr.elf` is the one the emulated board printed.

## Verify a downloaded firmware

Each workflow run uploads `zephyr-qemu-attestation` with the firmware, the
statement and the evidence. To check that a `zephyr.elf` is the one that
passed:

~~~console
gh attestation verify zephyr.elf \
  --repo jay28panchal/hil-attest \
  --predicate-type https://in-toto.io/attestation/test-result/v0.1
~~~

And to recheck the evidence offline:

~~~console
hil-attest verify hil-attestation.json \
  --artifact zephyr.elf \
  --junit twister_report.xml --dut dut.json \
  --evidence qemu-console.log --require-result PASSED
~~~

## Run it locally

~~~console
west init -l app        # with this directory copied to <workspace>/app
west update --narrow -o=--depth=1
west sdk install --gnu-toolchains arm-zephyr-eabi
west twister -T app -p qemu_cortex_m3 --outdir twister-out
~~~

Then run `hil-attest create` on `twister-out/twister_report.xml` and the
build's `zephyr.elf` (the workflow does this with the hil-attest action).
