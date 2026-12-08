# Integration recipes

## pytest and pytest-embedded

Generate JUnit XML with the normal pytest option:

~~~console
pytest --embedded-services serial --port /dev/ttyACM0 \
  --junitxml build/hil-results.xml
hil-attest create \
  --artifact build/firmware.bin \
  --junit build/hil-results.xml \
  --dut ci/dut.json \
  --evidence build/uart.log \
  --output build/hil-attestation.json
~~~

The same pattern applies to ESP-IDF services, JTAG services, emulators, and
multi-DUT tests. The DUT metadata should describe whether the run used physical
hardware or emulation.

## Zephyr

Use the JUnit XML produced by Twister or a pytest-based device test and bind it
to the ELF and flash image:

~~~console
hil-attest create \
  --artifact twister-out/<platform>/zephyr/zephyr.elf \
  --artifact twister-out/<platform>/zephyr/zephyr.hex \
  --junit twister-out/twister.xml \
  --dut ci/zephyr-dut.json \
  --evidence twister-out/device.log \
  --output twister-out/hil-attestation.json
~~~

Replace placeholders with the paths produced by the project. Record the exact
board qualifier and runner in the DUT JSON.

## labgrid

labgrid is normally combined with pytest. Emit JUnit XML from pytest, export
the console log as evidence, and use the environment or target name in
privacy-reviewed DUT metadata.

## Build files to keep

A `.hex` or `.bin` image is enough to prove which firmware was tested, but not
to explain a failure months later. A fault address from the UART log can only
be turned back into a function and line with the matching ELF, so attest the
ELF alongside the flash image and keep the linker map file as evidence:

~~~console
hil-attest create \
  --artifact build/zephyr/zephyr.hex \
  --artifact build/zephyr/zephyr.elf \
  --junit build/hil-results.xml \
  --dut ci/dut.json \
  --evidence build/uart.log \
  --evidence build/zephyr/zephyr.map \
  --output build/hil-attestation.json
~~~

The ELF goes in as an artifact because it is the same program as the image.
The map file is evidence: it records the memory layout and symbol sizes of
that build, so a crash or an overflow seen during the run can be read against
it later. Archive both files with the attestation; their recorded digests
show they are the files that went with that run.

## Signing

`hil-attest create` writes an unsigned statement. Sign it with a controlled
signing system only after local verification; `examples/zephyr-qemu/` signs
the predicate with `actions/attest` in GitHub Actions. Verification policy
must check signer identity as well as the firmware digest, DUT configuration,
and required tests.

