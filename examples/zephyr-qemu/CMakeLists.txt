cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(hil_attest_zephyr_qemu)

target_sources(app PRIVATE src/checksum.c src/ringbuf.c src/test_main.c)
