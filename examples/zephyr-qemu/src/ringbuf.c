#include "ringbuf.h"

void ringbuf_init(struct ringbuf *rb)
{
	rb->head = 0;
	rb->count = 0;
}

bool ringbuf_put(struct ringbuf *rb, uint8_t value)
{
	if (rb->count == RINGBUF_SIZE) {
		return false;
	}
	rb->data[(rb->head + rb->count) % RINGBUF_SIZE] = value;
	rb->count++;
	return true;
}

bool ringbuf_get(struct ringbuf *rb, uint8_t *value)
{
	if (rb->count == 0) {
		return false;
	}
	*value = rb->data[rb->head];
	rb->head = (rb->head + 1) % RINGBUF_SIZE;
	rb->count--;
	return true;
}
