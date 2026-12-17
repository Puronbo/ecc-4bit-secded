#include "ecc.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static double now(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

int main(void) {
    const size_t size = 1024u * 1024u;
    uint8_t *input = malloc(size);
    uint8_t *encoded = malloc(size * 2u);
    uint8_t *decoded = malloc(size);
    if (input == NULL || encoded == NULL || decoded == NULL) {
        fprintf(stderr, "out of memory\n");
        return 1;
    }
    for (size_t i = 0; i < size; i++) {
        input[i] = (uint8_t)(i * 37u + 13u);
    }

    double t0 = now();
    ecc_encode_buffer(input, size, encoded);
    double t1 = now();
    size_t bad_index = 0;
    ecc_decode_buffer(encoded, size * 2u, decoded, &bad_index);
    double t2 = now();

    printf("size: %zu bytes\n", size);
    printf("encode: %.3f ms (%.2f MB/s)\n", (t1 - t0) * 1e3,
           (double)size / (t1 - t0) / 1e6);
    printf("decode: %.3f ms (%.2f MB/s)\n", (t2 - t1) * 1e3,
           (double)size / (t2 - t1) / 1e6);
    printf("round trip: %s\n",
           memcmp(input, decoded, size) == 0 ? "ok" : "MISMATCH");
    return 0;
}
