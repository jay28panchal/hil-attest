import os
import string

BANNER = b"UART example started."


def test_boot_banner(booted):
    assert BANNER in booted


def test_echo_roundtrip(uart, booted):
    payload = (string.ascii_letters + string.digits).encode()
    payload = payload.replace(b"q", b"").replace(b"Q", b"")
    uart.write(payload)
    assert uart.read_until(payload, 2.0).endswith(payload)


def test_echo_soak_without_reset(uart, booted):
    payload = os.urandom(32).hex().replace("q", "").encode()
    for _ in range(200):
        uart.write(payload)
        assert uart.read_until(payload, 1.0).endswith(payload)
    assert BANNER not in uart.read_for(0.3), "board restarted during the soak"


def test_quit_stops_echo(uart, booted):
    uart.write(b"q")
    assert b"Exit!" in uart.read_until(b"Exit!", 1.0)
    uart.write(b"after")
    assert uart.read_for(0.5) == b"", "echo must stop after q"
