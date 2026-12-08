#include <zephyr/kernel.h>
#include <zephyr/ztest.h>

#include "checksum.h"
#include "ringbuf.h"

ZTEST(firmware, test_crc16_check_value)
{
	static const uint8_t vector[] = "123456789";

	zassert_equal(crc16_ccitt(vector, 9), 0x29B1, "CRC-16/CCITT-FALSE check value");
}

ZTEST(firmware, test_ringbuf_wraps_and_rejects_overflow)
{
	struct ringbuf rb;
	uint8_t value;

	ringbuf_init(&rb);
	for (uint8_t i = 0; i < RINGBUF_SIZE; i++) {
		zassert_true(ringbuf_put(&rb, i));
	}
	zassert_false(ringbuf_put(&rb, 0xAA), "full buffer must reject");
	zassert_true(ringbuf_get(&rb, &value));
	zassert_equal(value, 0);
	zassert_true(ringbuf_put(&rb, 0xAA), "slot freed by get");
	for (uint8_t i = 1; i < RINGBUF_SIZE; i++) {
		zassert_true(ringbuf_get(&rb, &value));
		zassert_equal(value, i);
	}
	zassert_true(ringbuf_get(&rb, &value));
	zassert_equal(value, 0xAA);
	zassert_false(ringbuf_get(&rb, &value), "empty buffer");
}

ZTEST(firmware, test_kernel_uptime_advances)
{
	int64_t start = k_uptime_get();

	k_msleep(20);
	zassert_true(k_uptime_get() - start >= 20, "uptime must advance across a sleep");
}

extern const uint8_t __build_id_start[];

static void *print_build_id(void)
{
	const uint32_t *note = (const uint32_t *)__build_id_start;
	const uint8_t *id = __build_id_start + 16; /* after the 12-byte header and "GNU\0" */
	char hex[2 * 32 + 1];
	uint32_t len = MIN(note[1], 32U);

	for (uint32_t i = 0; i < len; i++) {
		snprintk(&hex[2 * i], 3, "%02x", id[i]);
	}
	hex[2 * len] = '\0';
	printk("build-id: %s\n", hex);
	return NULL;
}

ZTEST_SUITE(firmware, NULL, print_build_id, NULL, NULL, NULL);
