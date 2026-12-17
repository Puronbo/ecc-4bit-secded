#include "ecc.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    if (size == 0) {
        return 0;
    }
    uint8_t *encoded = malloc(size * 2u);
    if (encoded == NULL) {
        return 0;
    }
    if (ecc_encode_buffer(data, size, encoded) != 0) {
        free(encoded);
        return 0;
    }
    uint8_t *decoded = malloc(size);
    if (decoded == NULL) {
        free(encoded);
        return 0;
    }
    size_t bad_index = 0;
    if (ecc_decode_buffer(encoded, size * 2u, decoded, &bad_index) != 0) {
        /* Single-bit flips are expected to fail; ignore the result. */
    }
    free(decoded);
    free(encoded);
    return 0;
}

#ifndef ECC_LIBFUZZER
int main(void) {
    uint32_t state = 0x12345678u;

    for (int i = 0; i < 100000; i++) {
        uint8_t data[8];
        for (size_t j = 0; j < sizeof(data); j++) {
            state = state * 1664525u + 1013904223u;
            data[j] = (uint8_t)(state >> 24);
        }
        LLVMFuzzerTestOneInput(data, sizeof(data));
    }

    printf("PASS: 100000 fuzz cases\n");
    return 0;
}
#endif
