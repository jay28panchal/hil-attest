import os
import platform
import shlex
import subprocess
import time
from pathlib import Path

import pytest
import serial

PORT = os.environ.get("HIL_SERIAL_PORT", "/dev/ttyUSB0")
BAUD = int(os.environ.get("HIL_SERIAL_BAUD", "115200"))
RESET_CMD = os.environ.get("HIL_RESET_CMD")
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


@pytest.fixture(scope="session")
def uart():
    UART_LOG.parent.mkdir(parents=True, exist_ok=True)
    with UART_LOG.open("wb") as log, serial.Serial(PORT, BAUD, timeout=0.1) as port:
        port.reset_input_buffer()
        yield Uart(port, log)


@pytest.fixture(scope="session")
def booted(uart):
    reset_board()
    return uart.read_until(b"UART example started.", 3.0)
