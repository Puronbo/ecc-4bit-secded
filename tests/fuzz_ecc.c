#include "ecc.h"

#include <stdint.h>
#include <stdio.h>
#include <string.h>

static int check_case(const uint8_t *data, size_t size) {
    uint8_t value = size > 0 ? (uint8_t)(data[0] & 0x0fu) : 0;
    uint8_t code = ecc_encode(value);

    uint8_t bit = size > 1 ? (uint8_t)(data[1] & 7u) : 0;
    uint8_t bad = (uint8_t)(code ^ (1u << bit));
    uint8_t out = 0;
    int corrected = 0;
    int pos = 0;
    if (ecc_decode(bad, &out, &corrected, &pos) != 0 || out != value ||
        corrected != 1 || pos != bit + 1) {
        return 1;
    }

    uint8_t first = size > 2 ? (uint8_t)(data[2] & 7u) : 0;
    uint8_t second = size > 3 ? (uint8_t)(data[3] & 7u) : 1;
    if (first == second) {
        second = (uint8_t)((second + 1u) & 7u);
    }
    bad = (uint8_t)(code ^ (1u << first) ^ (1u << second));
    if (ecc_decode(bad, NULL, NULL, NULL) != -1) {
        return 1;
    }

    {
        uint8_t buffer[64];
        size_t length = size < sizeof(buffer) ? size : sizeof(buffer);
        if (length > 0) {
            memcpy(buffer, data, length);
        }

        uint8_t encoded[sizeof(buffer) * 2u];
        uint8_t decoded[sizeof(buffer)];
        if (ecc_encode_buffer(buffer, length, encoded) != 0) {
            return 1;
        }
        if (ecc_decode_buffer(encoded, length * 2u, decoded, NULL) != 0) {
            return 1;
        }
        if (length > 0 && memcmp(buffer, decoded, length) != 0) {
            return 1;
        }
    }

    return 0;
}

#ifdef ECC_LIBFUZZER
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    return check_case(data, size);
}
#else
int main(void) {
    uint32_t state = 0x12345678u;

    for (int i = 0; i < 100000; i++) {
        uint8_t data[8];
        for (size_t j = 0; j < sizeof(data); j++) {
            state = state * 1664525u + 1013904223u;
            data[j] = (uint8_t)(state >> 24);
        }
        if (check_case(data, sizeof(data)) != 0) {
            printf("FAIL case %d\n", i);
            return 1;
        }
    }

    printf("PASS: 100000 random cases\n");
    return 0;
}
#endif
