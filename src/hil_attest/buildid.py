"""Read the GNU build ID from an ELF file and look for it in a device log."""

from __future__ import annotations

import re
import struct
from pathlib import Path
from typing import Iterable

_SHT_NOTE = 7
_PT_NOTE = 4
_NT_GNU_BUILD_ID = 3


def _notes(data: bytes, endian: str) -> Iterable[tuple[bytes, int, bytes]]:
    offset = 0
    while offset + 12 <= len(data):
        namesz, descsz, note_type = struct.unpack_from(endian + "III", data, offset)
        offset += 12
        name_end = offset + namesz
        desc_start = offset + ((namesz + 3) & ~3)
        desc_end = desc_start + descsz
        if desc_end > len(data):
            return
        yield data[offset:name_end], note_type, data[desc_start:desc_end]
        offset = desc_start + ((descsz + 3) & ~3)


def read_build_id(path: Path) -> str | None:
    """Return the GNU build ID of an ELF file as lowercase hex, or None."""
    data = path.read_bytes()
    if len(data) < 52 or data[:4] != b"\x7fELF":
        return None
    elf_class, byte_order = data[4], data[5]
    if elf_class not in (1, 2) or byte_order not in (1, 2):
        return None
    if elf_class == 2 and len(data) < 64:
        return None
    endian = "<" if byte_order == 1 else ">"
    is64 = elf_class == 2

    if is64:
        phoff, shoff = struct.unpack_from(endian + "QQ", data, 32)
        phentsize, phnum, shentsize, shnum = struct.unpack_from(endian + "HHHH", data, 54)
    else:
        phoff, shoff = struct.unpack_from(endian + "II", data, 28)
        phentsize, phnum, shentsize, shnum = struct.unpack_from(endian + "HHHH", data, 42)

    regions: list[tuple[int, int]] = []
    for index in range(shnum):
        base = shoff + index * shentsize
        if base + shentsize > len(data):
            break
        if struct.unpack_from(endian + "I", data, base + 4)[0] != _SHT_NOTE:
            continue
        if is64:
            offset, size = struct.unpack_from(endian + "QQ", data, base + 24)
        else:
            offset, size = struct.unpack_from(endian + "II", data, base + 16)
        regions.append((offset, size))
    for index in range(phnum):
        base = phoff + index * phentsize
        if base + phentsize > len(data):
            break
        if struct.unpack_from(endian + "I", data, base)[0] != _PT_NOTE:
            continue
        if is64:
            offset = struct.unpack_from(endian + "Q", data, base + 8)[0]
            size = struct.unpack_from(endian + "Q", data, base + 32)[0]
        else:
            offset = struct.unpack_from(endian + "I", data, base + 4)[0]
            size = struct.unpack_from(endian + "I", data, base + 16)[0]
        regions.append((offset, size))

    for offset, size in regions:
        for name, note_type, desc in _notes(data[offset : offset + size], endian):
            if note_type == _NT_GNU_BUILD_ID and name.rstrip(b"\0") == b"GNU" and desc:
                return desc.hex()
    return None


def check_build_id_in_log(artifacts: Iterable[Path], log: Path) -> list[str]:
    """Check that the build ID of every ELF artifact appears in the log."""
    build_ids = {}
    for path in artifacts:
        build_id = read_build_id(path)
        if build_id:
            build_ids[path.name] = build_id
    if not build_ids:
        return ["no supplied --artifact is an ELF file with a GNU build ID"]

    text = log.read_bytes().decode("utf-8", errors="replace")
    found = {match.lower() for match in re.findall(r"[0-9A-Fa-f]{16,}", text)}
    return [
        f"build ID {build_id} of {name} does not appear in {log.name}"
        for name, build_id in sorted(build_ids.items())
        if build_id not in found
    ]
