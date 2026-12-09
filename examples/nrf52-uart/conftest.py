import os
import platform
import re
import shlex
import subprocess
import time
from pathlib import Path

import pytest
import serial

PORT = os.environ.get("HIL_SERIAL_PORT", "/dev/ttyUSB0")
BAUD = int(os.environ.get("HIL_SERIAL_BAUD", "115200"))
RESET_CMD = os.environ.get("HIL_RESET_CMD")
WDT_CMD = os.environ.get("HIL_WDT_CMD")
WDT_WAIT_S = float(os.environ.get("HIL_WDT_WAIT_S", "60"))
UART_LOG = Path(os.environ.get("HIL_UART_LOG", "build/uart.log"))

# pytest writes platform.node() into the JUnit report; keep the lab host name out of published evidence.
platform.node = lambda: os.environ.get("HIL_JUNIT_HOSTNAME", "hil-host")


class Uart:
    def __init__(self, port: serial.Serial, log):
        self.port = port
        self.log = log

    def write(self, data: bytes) -> None:
        self.log.write(b">> " + data + b"\n")
        self.port.write(data)

    def note(self, text: str) -> None:
        self.log.write(b"## " + text.encode() + b"\n")

    def read_for(self, seconds: float) -> bytes:
        deadline = time.monotonic() + seconds
        data = b""
        while time.monotonic() < deadline:
            data += self.port.read(256)
        self.log.write(b"<< " + data + b"\n")
        return data

    def read_until(self, marker: bytes, seconds: float) -> bytes:
        deadline = time.monotonic() + seconds
        data = b""
        while marker not in data and time.monotonic() < deadline:
            data += self.port.read(256)
        self.log.write(b"<< " + data + b"\n")
        return data


def reset_board() -> None:
    if not RESET_CMD:
        pytest.skip("HIL_RESET_CMD is not set")
    subprocess.run(shlex.split(RESET_CMD), check=True, capture_output=True, timeout=60)


def wdt_running() -> bool:
    out = subprocess.run(shlex.split(WDT_CMD), capture_output=True, text=True, timeout=60).stdout
    match = re.search(r"^40010400\s*=\s*([0-9A-Fa-f]{8})", out, re.MULTILINE)
    if not match:
        pytest.fail(f"HIL_WDT_CMD printed no WDT.RUNSTATUS read:\n{out[-500:]}")
    return int(match.group(1), 16) & 1 == 1


def wait_for_wdt_stop(uart) -> None:
    # A watchdog started by the previous firmware survives flashing and can only be stopped by a reset it causes itself.
    if not WDT_CMD:
        return
    start = time.monotonic()
    while wdt_running():
        if time.monotonic() - start > WDT_WAIT_S:
            pytest.fail(f"watchdog still running after {WDT_WAIT_S:.0f} s; power-cycle the board")
        time.sleep(2)
    waited = time.monotonic() - start
    uart.note(f"watchdog stopped (waited {waited:.0f} s)")
    uart.port.reset_input_buffer()


@pytest.fixture(scope="session")
def uart():
    UART_LOG.parent.mkdir(parents=True, exist_ok=True)
    with UART_LOG.open("wb") as log, serial.Serial(PORT, BAUD, timeout=0.1) as port:
        port.reset_input_buffer()
        yield Uart(port, log)


@pytest.fixture(scope="session")
def booted(uart):
    wait_for_wdt_stop(uart)
    reset_board()
    return uart.read_until(b"UART example started.", 3.0)
