import json
from pathlib import Path
import struct
import tempfile
import unittest

from hil_attest.buildid import check_build_id_in_log, read_build_id
from hil_attest.cli import main

BUILD_ID = bytes.fromhex("bb82da1e5e316b7d9c2a89cb02f9b72e3167dff4")


def make_elf(build_id: bytes | None, *, is64: bool = False, big: bool = False,
             use_segment: bool = False) -> bytes:
    """Build a minimal ELF holding one note, found via a section or a segment."""
    e = ">" if big else "<"
    note = b""
    if build_id is not None:
        note = struct.pack(e + "III", 4, len(build_id), 3) + b"GNU\0" + build_id
        note += b"\0" * (-len(note) % 4)
    ehsize, phentsize, shentsize = (64, 56, 64) if is64 else (52, 32, 40)
    note_offset = ehsize
    table_offset = note_offset + len(note)
    word = "Q" if is64 else "I"
    ident = b"\x7fELF" + bytes([2 if is64 else 1, 2 if big else 1, 1]) + b"\0" * 9
    phoff, shoff, phnum, shnum = 0, 0, 0, 0
    if use_segment:
        phoff, phnum = table_offset, 1
        if is64:
            table = struct.pack(e + "IIQQQQQQ", 4, 4, note_offset, 0, 0, len(note), len(note), 4)
        else:
            table = struct.pack(e + "IIIIIIII", 4, note_offset, 0, 0, len(note), len(note), 4, 4)
    else:
        shoff, shnum = table_offset, 2
        null = b"\0" * shentsize
        if is64:
            section = struct.pack(e + "IIQQQQIIQQ", 0, 7, 2, 0, note_offset, len(note), 0, 0, 4, 0)
        else:
            section = struct.pack(e + "IIIIIIIIII", 0, 7, 2, 0, note_offset, len(note), 0, 0, 4, 0)
        table = null + section
    header = ident + struct.pack(
        e + "HHI" + word + word + word + "IHHHHHH",
        2, 40, 1, 0, phoff, shoff, 0, ehsize, phentsize, phnum, shentsize, shnum, 0,
    )
    return header + note + table


class ReadBuildIdTests(unittest.TestCase):
    def read(self, data: bytes) -> str | None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "f.elf"
            path.write_bytes(data)
            return read_build_id(path)

    def test_layouts(self) -> None:
        for is64 in (False, True):
            for big in (False, True):
                for use_segment in (False, True):
                    with self.subTest(is64=is64, big=big, use_segment=use_segment):
                        data = make_elf(BUILD_ID, is64=is64, big=big, use_segment=use_segment)
                        self.assertEqual(self.read(data), BUILD_ID.hex())

    def test_no_build_id_or_not_elf(self) -> None:
        self.assertIsNone(self.read(make_elf(None)))
        self.assertIsNone(self.read(b"\x00" * 100))
        self.assertIsNone(self.read(b"\x7fELF"))
        self.assertIsNone(self.read(make_elf(BUILD_ID)[:60]))


class CheckLogTests(unittest.TestCase):
    def check(self, log_text: str, **kwargs) -> list[str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            elf = root / "zephyr.elf"
            elf.write_bytes(make_elf(BUILD_ID))
            log = root / "uart.log"
            log.write_bytes(log_text.encode())
            return check_build_id_in_log([elf], log, **kwargs)

    def test_board_line_matches(self) -> None:
        self.assertEqual(self.check(f"*** Booting ***\r\nbuild-id: {BUILD_ID.hex()}\r\nok\r\n"), [])
        self.assertEqual(self.check(f"build-id: {BUILD_ID.hex().upper()}\n"), [])

    def test_wrong_or_partial_id(self) -> None:
        self.assertEqual(len(self.check(f"build-id: {BUILD_ID.hex()[:-2]}00\n")), 2)
        self.assertEqual(len(self.check(f"build-id: {BUILD_ID.hex()}ff\n")), 2)
        self.assertEqual(len(self.check("no id here\n")), 1)

    def test_id_elsewhere_in_log_does_not_count(self) -> None:
        self.assertEqual(len(self.check(f">> build-id: {BUILD_ID.hex()}\n")), 1)
        self.assertEqual(len(self.check(f"echo {BUILD_ID.hex()}\n")), 1)

    def test_unexpected_second_id_fails(self) -> None:
        issues = self.check(f"build-id: {BUILD_ID.hex()}\nbuild-id: {'ab' * 20}\n")
        self.assertEqual(len(issues), 1)
        self.assertIn("matches no supplied ELF", issues[0])

    def test_custom_pattern(self) -> None:
        log = f"[00:00:00.001,000] <inf> main: fw build {BUILD_ID.hex()}\n"
        self.assertEqual(len(self.check(log)), 1)
        self.assertEqual(self.check(log, pattern=r"<inf> main: fw build ([0-9a-f]+)$"), [])
        with self.assertRaises(ValueError):
            self.check(log, pattern="(")

    def test_no_elf_with_build_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "zephyr.bin"
            binary.write_bytes(b"firmware")
            log = root / "uart.log"
            log.write_text(f"build-id: {BUILD_ID.hex()}\n")
            issues = check_build_id_in_log([binary], log)
            self.assertIn("no supplied --artifact is an ELF", issues[0])


class CliBuildIdTests(unittest.TestCase):
    def test_verify_flag(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            elf = root / "zephyr.elf"
            elf.write_bytes(make_elf(BUILD_ID))
            junit = root / "results.xml"
            junit.write_text('<testsuite><testcase name="boots"/></testsuite>')
            dut = root / "dut.json"
            dut.write_text(json.dumps({"board": "b", "target": "t"}))
            good = root / "uart.log"
            good.write_text(f"build-id: {BUILD_ID.hex()}\n")
            other = root / "other.log"
            other.write_text("build-id: 0123456789abcdef0123456789abcdef01234567\n")
            out = root / "a.json"
            common = ["--artifact", str(elf), "--junit", str(junit), "--dut", str(dut)]
            self.assertEqual(
                main(["create", *common, "--evidence", str(good), "--evidence", str(other),
                      "--output", str(out)]),
                0,
            )
            verify = ["verify", str(out), *common, "--evidence", str(good),
                      "--evidence", str(other)]
            self.assertEqual(main([*verify, "--require-build-id-in-log", str(good)]), 0)
            self.assertEqual(main([*verify, "--require-build-id-in-log", str(other)]), 1)
            self.assertEqual(
                main(["verify", str(out), *common, "--require-build-id-in-log", str(good)]),
                1,
            )
            self.assertEqual(
                main([*verify, "--require-build-id-in-log", str(other),
                      "--build-id-pattern", r"^nothing (\w+)$"]),
                1,
            )
            with self.assertRaises(SystemExit) as raised:
                main([*verify, "--require-build-id-in-log", str(good),
                      "--build-id-pattern", "("])
            self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
