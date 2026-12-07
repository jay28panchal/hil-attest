#ifndef RINGBUF_H
#define RINGBUF_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define RINGBUF_SIZE 8

struct ringbuf {
	uint8_t data[RINGBUF_SIZE];
	size_t head;
	size_t count;
};

void ringbuf_init(struct ringbuf *rb);
bool ringbuf_put(struct ringbuf *rb, uint8_t value);
bool ringbuf_get(struct ringbuf *rb, uint8_t *value);

#endif
