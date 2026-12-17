#include "ecc.h"

#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint64_t make_value64(const uint8_t *data, size_t size) {
    uint64_t value = 0;
    for (int i = 0; i < 8; i++) {
        uint8_t byte = size > 0 ? data[(size_t)i % size] : 0;
        value |= (uint64_t)byte << (8 * i);
    }
    return value;
}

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

    {
        uint64_t value64 = make_value64(data, size);
        uint8_t code64[ECC64_CODE_BYTES];
        uint8_t bad64[ECC64_CODE_BYTES];
        ecc64_encode(value64, code64);

        unsigned bit64 = size > 0 ? (unsigned)(data[0] % 72u) : 0u;
        memcpy(bad64, code64, ECC64_CODE_BYTES);
        bad64[bit64 / 8u] ^= (uint8_t)(1u << (bit64 % 8u));
        uint64_t out64 = 0;
        corrected = 0;
        pos = 0;
        if (ecc64_decode(bad64, &out64, &corrected, &pos) != 0 ||
            out64 != value64 || corrected != 1 || pos != (int)bit64 + 1) {
            return 1;
        }

        unsigned first64 = size > 1 ? (unsigned)(data[1] % 72u) : 1u;
        unsigned second64 = size > 2 ? (unsigned)(data[2] % 72u) : 2u;
        if (first64 == second64) {
            second64 = (second64 + 1u) % 72u;
        }
        memcpy(bad64, code64, ECC64_CODE_BYTES);
        bad64[first64 / 8u] ^= (uint8_t)(1u << (first64 % 8u));
        bad64[second64 / 8u] ^= (uint8_t)(1u << (second64 % 8u));
        if (ecc64_decode(bad64, NULL, NULL, NULL) != -1) {
            return 1;
        }
    }

    {
        uint8_t buffer[40];
        size_t length = size < sizeof(buffer) ? size : sizeof(buffer);
        if (length > 0) {
            memcpy(buffer, data, length);
        }

        uint8_t encoded[(sizeof(buffer) + 7u) / 8u * 9u + 9u];
        uint8_t decoded[sizeof(buffer)];
        size_t written = 0;
        if (ecc64_encode_buffer(buffer, length, encoded) != 0) {
            return 1;
        }
        if (ecc64_encoded_size(length) != ((length + 7u) / 8u + 1u) * 9u) {
            return 1;
        }
        if (ecc64_decode_buffer(encoded, ecc64_encoded_size(length), decoded,
                                &written, NULL) != 0) {
            return 1;
        }
        if (written != length) {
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
