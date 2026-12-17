#include "ecc.h"

static int parity8(uint8_t value) {
    value ^= (uint8_t)(value >> 4);
    value ^= (uint8_t)(value >> 2);
    value ^= (uint8_t)(value >> 1);
    return value & 1;
}

uint8_t ecc_encode(uint8_t data) {
    uint8_t d1 = data & 1u;
    uint8_t d2 = (data >> 1) & 1u;
    uint8_t d3 = (data >> 2) & 1u;
    uint8_t d4 = (data >> 3) & 1u;

    uint8_t p1 = d1 ^ d2 ^ d4;
    uint8_t p2 = d1 ^ d3 ^ d4;
    uint8_t p3 = d2 ^ d3 ^ d4;

    uint8_t codeword = (uint8_t)(p1 | (p2 << 1) | (d1 << 2) | (p3 << 3) |
                                 (d2 << 4) | (d3 << 5) | (d4 << 6));
    codeword |= (uint8_t)(parity8(codeword) << 7);
    return codeword;
}

int ecc_decode(uint8_t codeword, uint8_t *data, int *corrected, int *error_pos) {
    uint8_t h = codeword & 0x7fu;
    uint8_t p1 = h & 1u;
    uint8_t p2 = (h >> 1) & 1u;
    uint8_t d1 = (h >> 2) & 1u;
    uint8_t p3 = (h >> 3) & 1u;
    uint8_t d2 = (h >> 4) & 1u;
    uint8_t d3 = (h >> 5) & 1u;
    uint8_t d4 = (h >> 6) & 1u;

    uint8_t c1 = p1 ^ d1 ^ d2 ^ d4;
    uint8_t c2 = p2 ^ d1 ^ d3 ^ d4;
    uint8_t c3 = p3 ^ d2 ^ d3 ^ d4;
    uint8_t syndrome = (uint8_t)((c3 << 2) | (c2 << 1) | c1);

    int overall_odd = parity8(codeword);
    int pos = 0;

    if (syndrome != 0) {
        if (!overall_odd) {
            return -1;
        }
        pos = (int)syndrome;
        h ^= (uint8_t)(1u << (syndrome - 1u));
    } else if (overall_odd) {
        pos = ECC_CODE_BITS;
    }

    if (data != NULL) {
        *data = (uint8_t)(((h >> 2) & 1u) | (((h >> 4) & 1u) << 1) |
                          (((h >> 5) & 1u) << 2) | (((h >> 6) & 1u) << 3));
    }
    if (corrected != NULL) {
        *corrected = (pos != 0);
    }
    if (error_pos != NULL) {
        *error_pos = pos;
    }
    return 0;
}

size_t ecc_encoded_size(size_t input_size) {
    if (input_size > SIZE_MAX / 2u) {
        return 0;
    }
    return input_size * 2u;
}

int ecc_encode_buffer(const uint8_t *input, size_t input_size, uint8_t *output) {
    if ((input == NULL && input_size != 0) || output == NULL) {
        return -1;
    }
    for (size_t i = 0; i < input_size; i++) {
        uint8_t byte = input[i];
        output[2u * i] = ecc_encode(byte & 0x0fu);
        output[2u * i + 1u] = ecc_encode((uint8_t)(byte >> 4));
    }
    return 0;
}

int ecc_decode_buffer_stats(const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t *bad_index,
                            ecc_decode_stats *stats) {
    if (bad_index != NULL) {
        *bad_index = 0;
    }
    if (stats != NULL) {
        stats->bytes = 0;
        stats->corrected_bits = 0;
        stats->uncorrectable = 0;
    }
    if ((input == NULL && input_size != 0) || output == NULL) {
        return -1;
    }
    if (input_size % 2u != 0) {
        return -1;
    }

    size_t output_size = input_size / 2u;
    for (size_t i = 0; i < output_size; i++) {
        uint8_t low = 0;
        uint8_t high = 0;
        int corrected = 0;

        if (ecc_decode(input[2u * i], &low, &corrected, NULL) != 0) {
            if (bad_index != NULL) {
                *bad_index = i;
            }
            if (stats != NULL) {
                stats->uncorrectable = 1;
            }
            return -1;
        }
        if (corrected && stats != NULL) {
            stats->corrected_bits++;
        }

        if (ecc_decode(input[2u * i + 1u], &high, &corrected, NULL) != 0) {
            if (bad_index != NULL) {
                *bad_index = i;
            }
            if (stats != NULL) {
                stats->uncorrectable = 1;
            }
            return -1;
        }
        if (corrected && stats != NULL) {
            stats->corrected_bits++;
        }

        output[i] = (uint8_t)(low | (high << 4));
    }

    if (stats != NULL) {
        stats->bytes = output_size;
    }
    return 0;
}

int ecc_decode_buffer(const uint8_t *input, size_t input_size, uint8_t *output,
                      size_t *bad_index) {
    return ecc_decode_buffer_stats(input, input_size, output, bad_index, NULL);
}
