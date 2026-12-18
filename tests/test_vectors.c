#include "ecc.h"
#include "vectors_generated.h"

#include <stdio.h>
#include <string.h>

static int failures = 0;

static void check(int condition, const char *name) {
    if (!condition) {
        printf("FAIL %s\n", name);
        failures++;
    }
}

int main(void) {
    for (size_t i = 0; i < sizeof(ecc4_vectors) / sizeof(ecc4_vectors[0]); i++) {
        const ecc4_vector *v = &ecc4_vectors[i];
        check(ecc_encode((uint8_t)v->data) == v->code, "shared 4-bit encode");
        uint8_t data = 0;
        int corrected = -1;
        int pos = -1;
        check(ecc_decode(v->code, &data, &corrected, &pos) == 0,
              "shared 4-bit decode");
        check(data == v->data && corrected == 0 && pos == 0,
              "shared 4-bit clean");
        for (int bit = 0; bit < 8; bit++) {
            uint8_t bad = (uint8_t)(v->code ^ (1u << bit));
            check(ecc_decode(bad, &data, &corrected, &pos) == 0,
                  "shared 4-bit single");
            check(data == v->data && corrected == 1 && pos == bit + 1,
                  "shared 4-bit single data");
        }
    }

    {
        uint8_t data = 0;
        int corrected = 0;
        int pos = 0;
        uint8_t bad = (uint8_t)(corruption4.code ^ (1u << corruption4.bit));
        check(bad == corruption4.corrupted, "shared 4-bit corruption value");
        check(ecc_decode(bad, &data, &corrected, &pos) == 0,
              "shared 4-bit corruption");
        check(data == corruption4.data && corrected == 1 &&
                  pos == corruption4.position,
              "shared 4-bit corruption data");
    }

    for (size_t i = 0; i < sizeof(ecc64_vectors) / sizeof(ecc64_vectors[0]); i++) {
        const ecc64_vector *v = &ecc64_vectors[i];
        uint8_t code[ECC64_CODE_BYTES];
        ecc64_encode(v->value, code);
        check(memcmp(code, v->code, ECC64_CODE_BYTES) == 0,
              "shared 64-bit encode");
        uint64_t data = 0;
        int corrected = -1;
        int pos = -1;
        check(ecc64_decode(v->code, &data, &corrected, &pos) == 0,
              "shared 64-bit decode");
        check(data == v->value && corrected == 0 && pos == 0,
              "shared 64-bit clean");
        for (int bit = 0; bit < ECC64_CODE_BITS; bit++) {
            uint8_t bad[ECC64_CODE_BYTES];
            memcpy(bad, v->code, ECC64_CODE_BYTES);
            bad[bit / 8] ^= (uint8_t)(1u << (bit % 8));
            check(ecc64_decode(bad, &data, &corrected, &pos) == 0,
                  "shared 64-bit single");
            check(data == v->value && corrected == 1 && pos == bit + 1,
                  "shared 64-bit single data");
        }
    }

    {
        uint8_t code[ECC64_CODE_BYTES];
        ecc64_encode(corruption64.value, code);
        check(memcmp(code, corruption64.code, ECC64_CODE_BYTES) == 0,
              "shared 64-bit corruption code");
        code[corruption64.byte] ^= corruption64.mask;
        uint64_t data = 0;
        int corrected = 0;
        int pos = 0;
        check(ecc64_decode(code, &data, &corrected, &pos) == 0,
              "shared 64-bit corruption decode");
        check(data == corruption64.value && corrected == 1 &&
                  pos == corruption64.position,
              "shared 64-bit corruption data");
    }

    for (size_t i = 0; i < sizeof(ecc4_vectors) / sizeof(ecc4_vectors[0]); i++) {
        (void)i;
    }

    for (size_t i = 0; i < sizeof(ecc4_buffer_vectors) / sizeof(ecc4_buffer_vectors[0]); i++) {
        const ecc4_buffer_vector *v = &ecc4_buffer_vectors[i];
        uint8_t encoded[256];
        uint8_t decoded[256];
        check(v->encoded_len == v->input_len * 2u, "shared 4-bit buffer size");
        check(v->encoded_len <= sizeof(encoded) && v->input_len <= sizeof(decoded),
              "shared 4-bit buffer bounds");
        check(ecc_encode_buffer(v->input_len ? v->input : NULL, v->input_len,
                                encoded) == 0,
              "shared 4-bit buffer encode");
        check(memcmp(encoded, v->encoded, v->encoded_len) == 0,
              "shared 4-bit buffer encoded data");
        check(ecc_decode_buffer(v->encoded_len ? encoded : NULL, v->encoded_len,
                                decoded, NULL) == 0,
              "shared 4-bit buffer decode");
        check(memcmp(decoded, v->input, v->input_len) == 0,
              "shared 4-bit buffer decoded data");
    }

    for (size_t i = 0; i < sizeof(ecc64_buffer_vectors) / sizeof(ecc64_buffer_vectors[0]); i++) {
        const ecc64_buffer_vector *v = &ecc64_buffer_vectors[i];
        uint8_t encoded[256];
        uint8_t decoded[256];
        size_t written = 999;
        check(v->encoded_len == ((v->input_len + 7u) / 8u + 1u) * 9u,
              "shared 64-bit buffer size");
        check(v->encoded_len <= sizeof(encoded) && v->input_len <= sizeof(decoded),
              "shared 64-bit buffer bounds");
        check(ecc64_encode_buffer(v->input_len ? v->input : NULL, v->input_len,
                                  encoded) == 0,
              "shared 64-bit buffer encode");
        check(memcmp(encoded, v->encoded, v->encoded_len) == 0,
              "shared 64-bit buffer encoded data");
        check(ecc64_decode_buffer(encoded, v->encoded_len, decoded, &written,
                                  NULL) == 0,
              "shared 64-bit buffer decode");
        check(written == v->input_len && memcmp(decoded, v->input, v->input_len) == 0,
              "shared 64-bit buffer decoded data");
    }

    for (size_t i = 0; i < sizeof(ecc64raw_buffer_vectors) / sizeof(ecc64raw_buffer_vectors[0]); i++) {
        const ecc64_raw_vector *v = &ecc64raw_buffer_vectors[i];
        uint8_t encoded[256];
        uint8_t decoded[256];
        size_t written = 999;
        check(v->encoded_len == ((v->input_len + 7u) / 8u) * 9u,
              "shared raw buffer size");
        check(v->encoded_len <= sizeof(encoded) && v->decoded_len <= sizeof(decoded),
              "shared raw buffer bounds");
        check(ecc64_encode_buffer_raw(v->input_len ? v->input : NULL, v->input_len,
                                      encoded) == 0,
              "shared raw buffer encode");
        check(memcmp(encoded, v->encoded, v->encoded_len) == 0,
              "shared raw buffer encoded data");
        check(ecc64_decode_buffer_raw(encoded, v->encoded_len, decoded, &written,
                                      NULL) == 0,
              "shared raw buffer decode");
        check(written == v->decoded_len &&
                  memcmp(decoded, v->decoded, v->decoded_len) == 0,
              "shared raw buffer decoded data");
    }

    if (failures != 0) {
        printf("FAIL: %d shared vector checks\n", failures);
        return 1;
    }
    printf("PASS: shared test vectors (C)\n");
    return 0;
}
