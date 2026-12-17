#include "ecc.h"

#include <stdint.h>
#include <stdio.h>
#include <time.h>

#define ITERATIONS 2000000
#define CODES 256

static volatile uint64_t sink;

static double now_seconds(void) {
    return (double)clock() / (double)CLOCKS_PER_SEC;
}

static uint64_t next_value(uint64_t *state) {
    *state = *state * 6364136223846793005ULL + 1442695040888963407ULL;
    return *state;
}

int main(void) {
    uint64_t state = 0x0123456789abcdefULL;
    uint8_t codes[CODES][ECC64_CODE_BYTES];
    uint64_t acc = 0;

    for (int i = 0; i < CODES; i++) {
        ecc64_encode(next_value(&state), codes[i]);
    }

    {
        double start = now_seconds();
        for (int i = 0; i < ITERATIONS; i++) {
            uint8_t code[ECC64_CODE_BYTES];
            ecc64_encode(next_value(&state), code);
            for (int j = 0; j < ECC64_CODE_BYTES; j++) {
                acc ^= code[j];
            }
        }
        double encode_time = now_seconds() - start;

        start = now_seconds();
        for (int i = 0; i < ITERATIONS; i++) {
            uint64_t data = 0;
            if (ecc64_decode(codes[i & (CODES - 1)], &data, NULL, NULL) != 0) {
                return 1;
            }
            acc ^= data;
        }
        double clean_time = now_seconds() - start;

        start = now_seconds();
        for (int i = 0; i < ITERATIONS; i++) {
            uint8_t bad[ECC64_CODE_BYTES];
            for (int j = 0; j < ECC64_CODE_BYTES; j++) {
                bad[j] = codes[i & (CODES - 1)][j];
            }
            bad[i % ECC64_CODE_BYTES] ^= (uint8_t)(1u << (i % 8));
            uint64_t data = 0;
            if (ecc64_decode(bad, &data, NULL, NULL) != 0) {
                return 1;
            }
            acc ^= data;
        }
        double error_time = now_seconds() - start;

        sink = acc;
        printf("ecc64 encode:        %.1f ns/op\n",
               encode_time * 1e9 / ITERATIONS);
        printf("ecc64 clean decode:  %.1f ns/op\n",
               clean_time * 1e9 / ITERATIONS);
        printf("ecc64 error decode:  %.1f ns/op\n",
               error_time * 1e9 / ITERATIONS);
    }
    return 0;
}
