#include "ecc_selftest.h"

#include <string.h>

int ecc_self_test(void) {
    if (ecc_encode(0x0a) != 0xd2) {
        return 1;
    }

    uint8_t data = 0;
    int corrected = 0;
    int pos = 0;
    if (ecc_decode(0xd2, &data, &corrected, &pos) != 0 || data != 0x0a ||
        corrected != 0 || pos != 0) {
        return 2;
    }

    for (int bit = 0; bit < 8; bit++) {
        uint8_t bad = (uint8_t)(0xd2 ^ (1u << bit));
        data = 0;
        corrected = -1;
        pos = -1;
        if (ecc_decode(bad, &data, &corrected, &pos) != 0 || data != 0x0a ||
            corrected != 1 || pos != bit + 1) {
            return 3;
        }
    }

    const uint8_t input[] = {0x00, 0x0f, 0xa5};
    uint8_t encoded[6];
    uint8_t decoded[3];
    if (ecc_encode_buffer(input, 3, encoded) != 0) {
        return 4;
    }
    if (ecc_decode_buffer(encoded, 6, decoded, NULL) != 0) {
        return 5;
    }
    if (memcmp(input, decoded, 3) != 0) {
        return 6;
    }
    return 0;
}
