#include "ecc.h"

#include <string.h>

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

int ecc_decode_buffer_cb(const uint8_t *input, size_t input_size,
                         uint8_t *output, size_t *bad_index,
                         ecc_decode_stats *stats,
                         ecc_corrected_fn on_corrected, void *context) {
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
        int pos = 0;

        if (ecc_decode(input[2u * i], &low, &corrected, &pos) != 0) {
            if (bad_index != NULL) {
                *bad_index = i;
            }
            if (stats != NULL) {
                stats->uncorrectable = 1;
            }
            return -1;
        }
        if (corrected) {
            if (stats != NULL) {
                stats->corrected_bits++;
            }
            if (on_corrected != NULL) {
                on_corrected(context, 2u * i, pos);
            }
        }

        if (ecc_decode(input[2u * i + 1u], &high, &corrected, &pos) != 0) {
            if (bad_index != NULL) {
                *bad_index = i;
            }
            if (stats != NULL) {
                stats->uncorrectable = 1;
            }
            return -1;
        }
        if (corrected) {
            if (stats != NULL) {
                stats->corrected_bits++;
            }
            if (on_corrected != NULL) {
                on_corrected(context, 2u * i + 1u, pos);
            }
        }

        output[i] = (uint8_t)(low | (high << 4));
    }

    if (stats != NULL) {
        stats->bytes = output_size;
    }
    return 0;
}

int ecc_decode_buffer_stats(const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t *bad_index,
                            ecc_decode_stats *stats) {
    return ecc_decode_buffer_cb(input, input_size, output, bad_index, stats,
                                NULL, NULL);
}

int ecc_decode_buffer(const uint8_t *input, size_t input_size, uint8_t *output,
                      size_t *bad_index) {
    return ecc_decode_buffer_stats(input, input_size, output, bad_index, NULL);
}

/* ---- 64-bit mode ---- */

static int position_is_check(unsigned pos) {
    return (pos & (pos - 1u)) == 0;
}

static uint64_t load_le64(const uint8_t *bytes) {
    uint64_t value = 0;
    for (int i = 0; i < 8; i++) {
        value |= (uint64_t)bytes[i] << (8 * i);
    }
    return value;
}

static void store_le64(uint8_t *bytes, uint64_t value) {
    for (int i = 0; i < 8; i++) {
        bytes[i] = (uint8_t)(value >> (8 * i));
    }
}

void ecc64_encode(uint64_t data, uint8_t codeword[ECC64_CODE_BYTES]) {
    uint8_t bits[ECC64_CODE_BITS];
    memset(bits, 0, sizeof bits);

    unsigned data_bit = 0;
    for (unsigned pos = 1; pos <= 71u; pos++) {
        if (!position_is_check(pos)) {
            bits[pos - 1u] = (uint8_t)((data >> data_bit) & 1u);
            data_bit++;
        }
    }

    for (unsigned k = 0; k < 7u; k++) {
        unsigned check_pos = 1u << k;
        uint8_t parity = 0;
        for (unsigned pos = 1; pos <= 71u; pos++) {
            if ((pos & check_pos) != 0 && pos != check_pos) {
                parity ^= bits[pos - 1u];
            }
        }
        bits[check_pos - 1u] = parity;
    }

    uint8_t overall = 0;
    for (unsigned i = 0; i < 71u; i++) {
        overall ^= bits[i];
    }
    bits[71] = overall;

    memset(codeword, 0, ECC64_CODE_BYTES);
    for (unsigned i = 0; i < ECC64_CODE_BITS; i++) {
        if (bits[i] != 0) {
            codeword[i / 8u] |= (uint8_t)(1u << (i % 8u));
        }
    }
}

int ecc64_decode(const uint8_t codeword[ECC64_CODE_BYTES], uint64_t *data,
                 int *corrected, int *error_pos) {
    uint8_t bits[ECC64_CODE_BITS];
    for (unsigned i = 0; i < ECC64_CODE_BITS; i++) {
        bits[i] = (uint8_t)((codeword[i / 8u] >> (i % 8u)) & 1u);
    }

    unsigned syndrome = 0;
    unsigned overall_odd = 0;
    for (unsigned pos = 1; pos <= 71u; pos++) {
        if (bits[pos - 1u] != 0) {
            syndrome ^= pos;
        }
    }
    for (unsigned i = 0; i < ECC64_CODE_BITS; i++) {
        overall_odd ^= bits[i];
    }

    int pos = 0;
    if (syndrome != 0) {
        if (!overall_odd || syndrome > 71u) {
            return -1;
        }
        pos = (int)syndrome;
        bits[syndrome - 1u] ^= 1u;
    } else if (overall_odd) {
        pos = ECC64_CODE_BITS;
        bits[71] ^= 1u;
    }

    uint64_t value = 0;
    unsigned data_bit = 0;
    for (unsigned p = 1; p <= 71u; p++) {
        if (!position_is_check(p)) {
            value |= (uint64_t)bits[p - 1u] << data_bit;
            data_bit++;
        }
    }

    if (data != NULL) {
        *data = value;
    }
    if (corrected != NULL) {
        *corrected = (pos != 0);
    }
    if (error_pos != NULL) {
        *error_pos = pos;
    }
    return 0;
}

size_t ecc64_encoded_size(size_t input_size) {
    if (input_size > SIZE_MAX - 7u) {
        return 0;
    }
    size_t blocks = (input_size + 7u) / 8u;
    if (blocks > SIZE_MAX / 9u - 1u) {
        return 0;
    }
    return (blocks + 1u) * 9u;
}

size_t ecc64_decoded_capacity(size_t encoded_size) {
    if (encoded_size == 0 || encoded_size % 9u != 0) {
        return 0;
    }
    size_t codewords = encoded_size / 9u;
    size_t blocks = codewords - 1u;
    if (blocks > SIZE_MAX / 8u) {
        return 0;
    }
    return blocks * 8u;
}

int ecc64_encode_buffer(const uint8_t *input, size_t input_size,
                        uint8_t *output) {
    if ((input == NULL && input_size != 0) || output == NULL) {
        return -1;
    }
    if (input_size > SIZE_MAX - 7u) {
        return -1;
    }

    size_t blocks = (input_size + 7u) / 8u;
    for (size_t block = 0; block < blocks; block++) {
        uint8_t bytes[8] = {0};
        size_t offset = block * 8u;
        size_t count = input_size - offset;
        if (count > 8u) {
            count = 8u;
        }
        memcpy(bytes, input + offset, count);
        ecc64_encode(load_le64(bytes), output + block * 9u);
    }

    ecc64_encode((uint64_t)input_size, output + blocks * 9u);
    return 0;
}

int ecc64_decode_buffer_cb(const uint8_t *input, size_t input_size,
                           uint8_t *output, size_t *written,
                           size_t *bad_index, ecc_decode_stats *stats,
                           ecc_corrected_fn on_corrected, void *context) {
    if (written != NULL) {
        *written = 0;
    }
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
    if (input_size == 0 || input_size % 9u != 0) {
        return -1;
    }

    size_t codewords = input_size / 9u;
    size_t blocks = codewords - 1u;
    if (blocks > SIZE_MAX / 8u) {
        return -1;
    }

    const uint8_t *length_word = input + blocks * 9u;
    uint64_t length = 0;
    int corrected = 0;
    int pos = 0;
    if (ecc64_decode(length_word, &length, &corrected, &pos) != 0) {
        if (bad_index != NULL) {
            *bad_index = blocks * 8u;
        }
        if (stats != NULL) {
            stats->uncorrectable = 1;
        }
        return -1;
    }
    if (corrected) {
        if (stats != NULL) {
            stats->corrected_bits++;
        }
        if (on_corrected != NULL) {
            on_corrected(context, blocks, pos);
        }
    }

    int bad_length = 0;
    if (blocks == 0) {
        if (length != 0) {
            bad_length = 1;
        }
    } else if (length > (uint64_t)blocks * 8u ||
               length <= (uint64_t)(blocks - 1u) * 8u) {
        bad_length = 1;
    }
    if (bad_length) {
        if (stats != NULL) {
            stats->uncorrectable = 1;
        }
        return -1;
    }

    size_t output_size = (size_t)length;
    for (size_t block = 0; block < blocks; block++) {
        uint64_t value = 0;
        corrected = 0;
        pos = 0;
        if (ecc64_decode(input + block * 9u, &value, &corrected, &pos) != 0) {
            if (bad_index != NULL) {
                *bad_index = block * 8u;
            }
            if (stats != NULL) {
                stats->uncorrectable = 1;
            }
            return -1;
        }
        if (corrected) {
            if (stats != NULL) {
                stats->corrected_bits++;
            }
            if (on_corrected != NULL) {
                on_corrected(context, block, pos);
            }
        }

        uint8_t bytes[8];
        store_le64(bytes, value);
        size_t offset = block * 8u;
        size_t count = output_size - offset;
        if (count > 8u) {
            count = 8u;
        }
        memcpy(output + offset, bytes, count);
    }

    if (written != NULL) {
        *written = output_size;
    }
    if (stats != NULL) {
        stats->bytes = output_size;
    }
    return 0;
}

int ecc64_decode_buffer_stats(const uint8_t *input, size_t input_size,
                              uint8_t *output, size_t *written,
                              size_t *bad_index, ecc_decode_stats *stats) {
    return ecc64_decode_buffer_cb(input, input_size, output, written,
                                  bad_index, stats, NULL, NULL);
}

int ecc64_decode_buffer(const uint8_t *input, size_t input_size,
                        uint8_t *output, size_t *written, size_t *bad_index) {
    return ecc64_decode_buffer_stats(input, input_size, output, written,
                                     bad_index, NULL);
}

/* ---- 64-bit raw mode (no length word) ---- */

size_t ecc64_raw_encoded_size(size_t input_size) {
    if (input_size > SIZE_MAX - 7u) {
        return 0;
    }
    size_t blocks = (input_size + 7u) / 8u;
    if (blocks > SIZE_MAX / 9u) {
        return 0;
    }
    return blocks * 9u;
}

size_t ecc64_raw_decoded_capacity(size_t encoded_size) {
    if (encoded_size % 9u != 0) {
        return 0;
    }
    size_t blocks = encoded_size / 9u;
    if (blocks > SIZE_MAX / 8u) {
        return 0;
    }
    return blocks * 8u;
}

int ecc64_encode_buffer_raw(const uint8_t *input, size_t input_size,
                            uint8_t *output) {
    if ((input == NULL && input_size != 0) || output == NULL) {
        return -1;
    }
    if (input_size > SIZE_MAX - 7u) {
        return -1;
    }

    size_t blocks = (input_size + 7u) / 8u;
    for (size_t block = 0; block < blocks; block++) {
        uint8_t bytes[8] = {0};
        size_t offset = block * 8u;
        size_t count = input_size - offset;
        if (count > 8u) {
            count = 8u;
        }
        memcpy(bytes, input + offset, count);
        ecc64_encode(load_le64(bytes), output + block * 9u);
    }
    return 0;
}

int ecc64_decode_buffer_raw_cb(const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t *written,
                               size_t *bad_index, ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context) {
    if (written != NULL) {
        *written = 0;
    }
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
    if (input_size % 9u != 0) {
        return -1;
    }

    size_t blocks = input_size / 9u;
    if (blocks > SIZE_MAX / 8u) {
        return -1;
    }

    for (size_t block = 0; block < blocks; block++) {
        uint64_t value = 0;
        int corrected = 0;
        int pos = 0;
        if (ecc64_decode(input + block * 9u, &value, &corrected, &pos) != 0) {
            if (bad_index != NULL) {
                *bad_index = block * 8u;
            }
            if (stats != NULL) {
                stats->uncorrectable = 1;
            }
            return -1;
        }
        if (corrected) {
            if (stats != NULL) {
                stats->corrected_bits++;
            }
            if (on_corrected != NULL) {
                on_corrected(context, block, pos);
            }
        }
        store_le64(output + block * 8u, value);
    }

    size_t output_size = blocks * 8u;
    if (written != NULL) {
        *written = output_size;
    }
    if (stats != NULL) {
        stats->bytes = output_size;
    }
    return 0;
}

int ecc64_decode_buffer_raw_stats(const uint8_t *input, size_t input_size,
                                  uint8_t *output, size_t *written,
                                  size_t *bad_index,
                                  ecc_decode_stats *stats) {
    return ecc64_decode_buffer_raw_cb(input, input_size, output, written,
                                      bad_index, stats, NULL, NULL);
}

int ecc64_decode_buffer_raw(const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t *written,
                            size_t *bad_index) {
    return ecc64_decode_buffer_raw_stats(input, input_size, output, written,
                                         bad_index, NULL);
}
