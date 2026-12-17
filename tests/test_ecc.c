#include "ecc.h"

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
    static const struct {
        uint8_t data;
        uint8_t code;
    } vectors[] = {
        {0x00, 0x00}, {0x01, 0x87}, {0x02, 0x99}, {0x03, 0x1e},
        {0x04, 0xaa}, {0x05, 0x2d}, {0x06, 0x33}, {0x07, 0xb4},
        {0x08, 0x4b}, {0x09, 0xcc}, {0x0a, 0xd2}, {0x0b, 0x55},
        {0x0c, 0xe1}, {0x0d, 0x66}, {0x0e, 0x78}, {0x0f, 0xff},
    };

    for (size_t i = 0; i < sizeof(vectors) / sizeof(vectors[0]); i++) {
        uint8_t value = vectors[i].data;
        uint8_t code = ecc_encode(value);
        check(code == vectors[i].code, "known codeword");

        uint8_t data = 0;
        int corrected = -1;
        int pos = -1;
        check(ecc_decode(code, &data, &corrected, &pos) == 0, "clean decode");
        check(data == value, "clean data");
        check(corrected == 0, "clean corrected");
        check(pos == 0, "clean position");

        for (int bit = 0; bit < 8; bit++) {
            uint8_t bad = (uint8_t)(code ^ (1u << bit));
            data = 0;
            corrected = -1;
            pos = -1;
            check(ecc_decode(bad, &data, &corrected, &pos) == 0,
                  "single decode");
            check(data == value, "single data");
            check(corrected == 1, "single corrected");
            check(pos == bit + 1, "single position");
        }

        for (int first = 0; first < 8; first++) {
            for (int second = first + 1; second < 8; second++) {
                uint8_t bad =
                    (uint8_t)(code ^ (1u << first) ^ (1u << second));
                check(ecc_decode(bad, NULL, NULL, NULL) == -1,
                      "double rejected");
            }
        }
    }

    check(ecc_encode(0xf5) == ecc_encode(0x05), "high bits ignored");

    {
        const uint8_t input[] = {0x00, 0x0f, 0xa5, 0x5a, 0xff, 0x12, 0x34};
        uint8_t encoded[sizeof(input) * 2u];
        uint8_t decoded[sizeof(input)];
        size_t bad_index = 999;

        check(ecc_encoded_size(sizeof(input)) == sizeof(encoded),
              "encoded size");
        check(ecc_encode_buffer(input, sizeof(input), encoded) == 0,
              "buffer encode");
        check(ecc_decode_buffer(encoded, sizeof(encoded), decoded, &bad_index) ==
                  0,
              "buffer decode");
        check(memcmp(input, decoded, sizeof(input)) == 0, "buffer round trip");
        check(bad_index == 0, "bad index reset");

        encoded[3] ^= 0x01;
        ecc_decode_stats stats;
        check(ecc_decode_buffer_stats(encoded, sizeof(encoded), decoded,
                                      &bad_index, &stats) == 0,
              "stats decode");
        check(stats.bytes == sizeof(input), "stats bytes");
        check(stats.corrected_bits == 1, "stats corrected");
        check(stats.uncorrectable == 0, "stats clean");
        check(memcmp(input, decoded, sizeof(input)) == 0, "stats round trip");

        encoded[3] ^= 0x01;
        encoded[3] ^= 0x03;
        bad_index = 999;
        check(ecc_decode_buffer(encoded, sizeof(encoded), decoded, &bad_index) ==
                  -1,
              "buffer double rejected");
        check(bad_index == 1, "buffer bad index");
    }

    {
        uint8_t encoded[4] = {0};
        uint8_t decoded[2] = {0};

        check(ecc_encode_buffer(NULL, 0, encoded) == 0, "empty encode");
        check(ecc_decode_buffer(NULL, 0, decoded, NULL) == 0, "empty decode");
        check(ecc_decode_buffer(encoded, 3, decoded, NULL) == -1,
              "odd length rejected");
        check(ecc_encode_buffer(NULL, 1, encoded) == -1, "null input rejected");
        check(ecc_encode_buffer(encoded, 1, NULL) == -1, "null output rejected");
        check(ecc_decode_buffer(NULL, 2, decoded, NULL) == -1,
              "null decode input rejected");
        check(ecc_decode_buffer(encoded, 2, NULL, NULL) == -1,
              "null decode output rejected");
        check(ecc_encoded_size(SIZE_MAX / 2u + 1u) == 0, "size overflow");
        check(ecc_encoded_size(0) == 0, "zero size");
    }

    if (failures != 0) {
        printf("FAIL: %d checks\n", failures);
        return 1;
    }
    printf("PASS: known vectors, all single-bit errors, all double-bit errors, "
           "buffers, stats, invalid arguments\n");
    return 0;
}
