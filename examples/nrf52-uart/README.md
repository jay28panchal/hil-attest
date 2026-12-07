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
export HIL_RESET_CMD="JLinkExe -USB <probe> -device NRF52832_XXAA -if SWD -autoconnect 1 -NoGui 1 -CommandFile reset.jlink"
export HIL_UART_LOG=build/uart.log
pytest --hil-attest-output build/hil-attestation.json \
  --hil-attest-artifact build/nrf52832_xxaa.hex \
  --hil-attest-dut dut.json \
  --hil-attest-evidence build/uart.log
```

`reset.jlink` contains `r`, `g` and `exit` on separate lines.

## Recorded result: FAILED

[evidence/](evidence/) holds the attestation from the run on 2026-12-07, its
JUnit report and the UART log. Three tests passed; the soak test failed
because the board restarted part-way through: the log shows stray bytes and a
second `UART example started.` banner.

The SDK example's UART error handler calls `APP_ERROR_HANDLER` on any UART
communication error, and the default handler resets the chip, so an overrun
during the burst is the likely cause. That is not confirmed. An earlier run of
the same image passed all four tests.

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
