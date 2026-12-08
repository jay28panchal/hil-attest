cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(hil_attest_zephyr_qemu)

target_sources(app PRIVATE src/checksum.c src/ringbuf.c src/test_main.c)

# Zephyr links with --build-id=none; turn the GNU build ID on and keep it in flash
# so the firmware can print it and hil-attest can check it against the ELF.
zephyr_ld_options(-Wl,--build-id=sha1)
zephyr_linker_sources(ROM_SECTIONS build_id.ld)
