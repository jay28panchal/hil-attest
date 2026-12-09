# nRF52832 hardware-in-the-loop example

A physical run on an nRF52832 board: firmware flashed over SWD, tested from a
Linux host over a USB-UART adapter, attested by the hil-attest pytest plugin.

## Setup

| Item | Value |
|---|---|
| Target | nRF52832_xxAA, J-Link over SWD |
| Firmware | Nordic nRF5 SDK 17.1.0 `examples/peripheral/uart`, unmodified code |
| Build changes | `BOARD_CUSTOM` with [custom_board.h](custom_board.h) (TX P0.09, RX P0.11, no flow control), `CONFIG_NFCT_PINS_AS_GPIOS` because P0.09 is an NFC pin by default |
| Toolchain | arm-none-eabi-gcc 13.2.1 |
| Host | pytest + pyserial, FT232R at 115200 8N1 |
| hil-attest | 0.2.1 from PyPI |

The example firmware prints `UART example started.`, echoes every byte, and
stops echoing after `q`.

## Tests

[test_uart_example.py](test_uart_example.py) resets the board and checks:

1. the boot banner appears;
2. a 60-byte line is echoed back;
3. 200 random 64-byte lines are echoed without the board restarting;
4. `q` prints `Exit!` and echo stops.

[conftest.py](conftest.py) takes the serial port, reset command and log path
from `HIL_SERIAL_PORT`, `HIL_RESET_CMD` and `HIL_UART_LOG`, so no probe or
adapter serial number lives in the repository. It also replaces the host name
pytest writes into JUnit XML, which would otherwise publish the lab machine's
name.

## Run

```console
pip install "hil-attest[pytest]" pyserial
export HIL_SERIAL_PORT=/dev/ttyUSB0
export HIL_RESET_CMD="JLinkExe -USB <probe> -device NRF52832_XXAA -if SWD -speed 4000 -autoconnect 1 -NoGui 1 -CommandFile reset.jlink"
export HIL_UART_LOG=build/uart.log
pytest --hil-attest-output build/hil-attestation.json \
  --hil-attest-artifact build/nrf52832_xxaa.hex \
  --hil-attest-dut dut.json \
  --hil-attest-evidence build/uart.log
```

`reset.jlink` contains `r`, `g` and `exit` on separate lines.

If the board may still run a watchdog started by its previous firmware (see
below), also set `HIL_WDT_CMD` to a command that reads `WDT.RUNSTATUS`:

```console
export HIL_WDT_CMD="JLinkExe -USB <probe> -device NRF52832_XXAA -if SWD -speed 4000 -autoconnect 1 -NoGui 1 -CommandFile wdt.jlink"
```

Before the reset, the harness polls it every 2 s until the watchdog has
stopped, writes `## watchdog stopped (waited N s)` to the UART log and fails
after `HIL_WDT_WAIT_S` seconds (default 60). Any command works if it prints
the register as `40010400 = <8 hex digits>`, as [wdt.jlink](wdt.jlink) does.

## Recorded result: FAILED

[evidence/](evidence/) holds the attestation from the run on 2026-12-07, its
JUnit report and the UART log. Three tests passed; the soak test failed
because the board restarted part-way through: the log shows stray bytes and a
second `UART example started.` banner.

**Cause, confirmed on 2026-12-08: the watchdog of the previous firmware.** The
image on the board before the test started the nRF52 watchdog (20 s timeout).
On the nRF52 the watchdog keeps running through a chip erase, flashing and the
J-Link reset (a soft reset); its own reset stopped it here. The
UART example never feeds it, so the board reset once, mid-soak. Register reads
over SWD showed it:

| Moment | `WDT.RUNSTATUS` | `POWER.RESETREAS` |
|---|---|---|
| previous firmware running | 1 (`CRV` 0xA0000) | |
| right after erase, flash and J-Link reset | 1 | `0x4` (soft reset) |
| 30 s later | 0 | `0x6` (soft reset + watchdog) |

A 40-run loop on the same image agreed: the first run after flashing had one
reset with reset reason `0x2` (watchdog); the next 15 runs passed without any
reset, until a USB hub dropout ended the loop. The example's UART error path
(`APP_ERROR_HANDLER`, then `NVIC_SystemReset`) was not involved.

The attestation was right to say `FAILED`: the board did restart during the
test. The fix belongs in the bench procedure: after flashing over firmware
that used the watchdog, power-cycle the board or wait until `WDT.RUNSTATUS`
(`0x40010400`) reads 0 before running the tests. A J-Link pin reset does not
help on a board whose `UICR.PSELRESET` leaves the reset pin unconnected.

`HIL_WDT_CMD` (above) does the wait. Checked on 2026-12-09: the example was
flashed over the previous firmware with its watchdog still running; the
harness waited 15 s while the watchdog reset the board, then all 4 tests
passed with one banner in the log and no reset during the soak.

This is the case the tool exists for: the statement is valid, it is bound to
the exact image, and a release gate rejects it.

```console
$ hil-attest verify evidence/hil-attestation.json \
    --junit evidence/hil-attestation.junit.xml --dut dut.json \
    --evidence evidence/uart.log --require-result PASSED
invalid attestation:
- policy requires result 'PASSED'; found 'FAILED'
```

The firmware image is not committed. Its SHA-256 is
`b3eb06440ad0da58e6c08ecf4bc0f2cfe7837625e35cce16860642b2a9e3d6d5`; a rebuild
with a different toolchain will produce a different digest.

The statement is unsigned: it ran on a local bench, not a GitHub runner.

## Build ID check: did the board run the attested build?

Recorded on 2026-12-08 on the same board. [build-id.patch](build-id.patch)
links the example with `-Wl,--build-id=sha1`, keeps the build ID note in
flash and prints it after the banner:

```text
UART example started.
build-id: d1a1ac571147d7b9b8429682fdef177ed9a5bb18
```

Two runs, both attested against the patched build (`firmware.hex`, sha256
`97938e38…1472`, and its ELF):

| Run | Image on the board | Tests | `verify --require-result PASSED` | `+ --require-build-id-in-log uart.log` |
|---|---|---|---|---|
| [matching/](evidence-build-id/matching/) | the patched build | 4 passed | valid | valid |
| [stale/](evidence-build-id/stale/) | the earlier, unpatched build | 4 passed | valid | rejected: build ID not in `uart.log` |

The stale run is the case the digests alone cannot catch: the tests behave
the same on both images, so the attestation looks correct while the board ran
different firmware. Only the build ID printed by the board shows it.

```console
hil-attest verify hil-attestation.json \
  --artifact firmware.hex --artifact firmware.elf \
  --junit hil-attestation.junit.xml --dut dut.json --evidence uart.log \
  --require-result PASSED --require-build-id-in-log uart.log
```

The firmware files are not committed: the image is built from Nordic SDK code
under Nordic's license, and the ELF's debug information contains local build
paths. Apply the patch to the example and build it to get your own image and
build ID; the attestations here can still be checked against their JUnit, DUT
and log files.
