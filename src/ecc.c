#include "ecc.h"
#undef ecc_header_write
#include "ecc4_tables.h"
#include "ecc64_tables.h"

#include <string.h>

static int parity8(uint8_t value) {
    value ^= (uint8_t)(value >> 4);
    value ^= (uint8_t)(value >> 2);
    value ^= (uint8_t)(value >> 1);
    return value & 1;
}

typedef struct {
    ecc_corrected_fn fn;
    void *context;
    size_t base;
} ecc_stream_cb_state;

static void ecc_stream_cb_thunk(void *context, size_t index, int pos) {
    ecc_stream_cb_state *state = context;
    if (state != NULL && state->fn != NULL) {
        state->fn(state->context, state->base + index, pos);
    }
}

uint8_t ecc_encode(uint8_t data) {
    return ecc4_encode_table[data & 0x0fu];
}

int ecc_decode(uint8_t codeword, uint8_t *data, int *corrected, int *error_pos) {
    if (ecc4_decode_status[codeword] == 0) {
        return -1;
    }
    if (data != NULL) {
        *data = ecc4_decode_data[codeword];
    }
    if (corrected != NULL) {
        *corrected = (ecc4_decode_pos[codeword] != 0);
    }
    if (error_pos != NULL) {
        *error_pos = (int)ecc4_decode_pos[codeword];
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

/*
 * The code is linear, so the lookup tables hold the codeword part for each
 * 4-bit data nibble. Encoding XORs 16 table entries.
 */
void ecc64_encode(uint64_t data, uint8_t codeword[ECC64_CODE_BYTES]) {
    uint64_t low = 0;
    uint8_t high = 0;
    for (unsigned n = 0; n < 16u; n++) {
        unsigned value = (unsigned)((data >> (4u * n)) & 0x0fu);
        low ^= ecc64_enc_lo[n][value];
        high ^= ecc64_enc_hi[n][value];
    }
    store_le64(codeword, low);
    codeword[8] = high;
}

int ecc64_decode(const uint8_t codeword[ECC64_CODE_BYTES], uint64_t *data,
                 int *corrected, int *error_pos) {
    uint8_t bytes[ECC64_CODE_BYTES];
    memcpy(bytes, codeword, ECC64_CODE_BYTES);

    unsigned syndrome = 0;
    for (unsigned n = 0; n < 18u; n++) {
        unsigned value = (n & 1u) != 0 ? (unsigned)(bytes[n / 2u] >> 4)
                                       : (unsigned)(bytes[n / 2u] & 0x0fu);
        syndrome ^= ecc64_syndrome[n][value];
    }

    uint8_t folded = 0;
    for (unsigned i = 0; i < ECC64_CODE_BYTES; i++) {
        folded ^= bytes[i];
    }
    int overall_odd = parity8(folded);

    int pos = 0;
    if (syndrome != 0) {
        if (!overall_odd || syndrome > 71u) {
            return -1;
        }
        pos = (int)syndrome;
        unsigned bit = syndrome - 1u;
        bytes[bit / 8u] ^= (uint8_t)(1u << (bit % 8u));
    } else if (overall_odd) {
        pos = ECC64_CODE_BITS;
        bytes[8] ^= 0x80u;
    }

    uint64_t value = 0;
    for (unsigned n = 0; n < 18u; n++) {
        unsigned value_nibble = (n & 1u) != 0
                                    ? (unsigned)(bytes[n / 2u] >> 4)
                                    : (unsigned)(bytes[n / 2u] & 0x0fu);
        value ^= ecc64_data[n][value_nibble];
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
/* ---- Streaming API ---- */

void ecc_decode_stream_init(ecc_decode_stream *stream) {
    if (stream == NULL) {
        return;
    }
    stream->has_carry = 0;
    stream->carry = 0;
    stream->decoded_bytes = 0;
}

int ecc_decode_stream_update(ecc_decode_stream *stream,
                            const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t output_capacity,
                            size_t *consumed, size_t *written,
                            size_t *bad_index, ecc_decode_stats *stats,
                            ecc_corrected_fn on_corrected, void *context) {
    size_t in_pos = 0;
    size_t out_pos = 0;

    if (stream == NULL || (input == NULL && input_size != 0) ||
        (output == NULL && output_capacity != 0)) {
        if (consumed != NULL) *consumed = 0;
        if (written != NULL) *written = 0;
        return -3;
    }

    if (stats != NULL) {
        /* Keep running totals in the caller's stats by adding to them. */
    }

    for (;;) {
        if (stream->has_carry && input_size > 0 ? (in_pos < input_size) : 0) {
            /* handled below */
        }
        /* Combine a carried byte with the next input byte. */
        if (stream->has_carry && in_pos < input_size && out_pos < output_capacity) {
            uint8_t pair[2] = {stream->carry, input[in_pos]};
            uint8_t byte = 0;
            size_t bad = 0;
            ecc_decode_stats chunk;
            /* Use a local callback wrapper offset. */
            /* on_corrected index is stream->decoded_bytes + out_pos */
            ecc_stream_cb_state cb_state = {on_corrected, context, (stream->decoded_bytes + out_pos) * 2u};
            ecc_corrected_fn cb = on_corrected != NULL ? ecc_stream_cb_thunk : NULL;
            void *cb_ctx = on_corrected != NULL ? &cb_state : NULL;
            if (ecc_decode_buffer_cb(pair, 2, &byte, &bad, &chunk,
                                     cb, cb_ctx) != 0) {
                if (bad_index != NULL) {
                    *bad_index = stream->decoded_bytes + out_pos;
                }
                if (consumed != NULL) *consumed = in_pos + 1;
                if (written != NULL) *written = out_pos;
                if (stats != NULL) {
                    stats->bytes = stream->decoded_bytes + out_pos;
                    stats->corrected_bits += chunk.corrected_bits;
                    stats->uncorrectable = 1;
                }
                return -1;
            }
            if (output != NULL) {
                output[out_pos] = byte;
            }
            if (stats != NULL) {
                stats->bytes += chunk.bytes;
                stats->corrected_bits += chunk.corrected_bits;
            }
            if (on_corrected != NULL) {
                /* The library callback already fired with index 0; no offset fix needed. */
            }
            stream->decoded_bytes++;
            out_pos++;
            stream->has_carry = 0;
            in_pos++;
            continue;
        }

        if (out_pos >= output_capacity) {
            break;
        }
        if (in_pos + 1 >= input_size) {
            break;
        }
        /* Need at least two bytes in input for a pair. */
        if (in_pos + 1 >= input_size) {
            break;
        }

        size_t pairs = (input_size - in_pos) / 2u;
        if (pairs == 0) {
            break;
        }
        /* Limit by output capacity. */
        if (pairs > output_capacity - out_pos) {
            pairs = output_capacity - out_pos;
        }
        if (pairs == 0) {
            break;
        }

        size_t bad = 0;
        ecc_decode_stats chunk;
        /* Callback index base. */
        /* We cannot easily offset the callback here; call buffer cb and accept index 0..pairs-1.
           For streaming, callers needing global indices should use stats only. */
        ecc_stream_cb_state cb_state = {on_corrected, context, (stream->decoded_bytes + out_pos) * 2u};
        ecc_corrected_fn cb = on_corrected != NULL ? ecc_stream_cb_thunk : NULL;
        void *cb_ctx = on_corrected != NULL ? &cb_state : NULL;
        if (ecc_decode_buffer_cb(input + in_pos, pairs * 2u,
                                 output != NULL ? output + out_pos : NULL,
                                 &bad, &chunk, cb, cb_ctx) != 0) {
            if (bad_index != NULL) {
                *bad_index = stream->decoded_bytes + out_pos + bad;
            }
            if (consumed != NULL) *consumed = in_pos + bad * 2u;
            if (written != NULL) *written = out_pos;
            if (stats != NULL) {
                stats->bytes = stream->decoded_bytes + out_pos;
                stats->corrected_bits += chunk.corrected_bits;
                stats->uncorrectable = 1;
            }
            return -1;
        }
        if (output != NULL) {
            /* output already written by buffer function */
        }
        if (stats != NULL) {
            stats->bytes += chunk.bytes;
            stats->corrected_bits += chunk.corrected_bits;
        }
        in_pos += pairs * 2u;
        out_pos += pairs;
        stream->decoded_bytes += pairs;

        if (in_pos + 1 >= input_size) {
            break;
        }
    }

    /* Handle a trailing single byte. */
    if (in_pos < input_size && stream->has_carry == 0) {
        stream->carry = input[in_pos];
        stream->has_carry = 1;
        in_pos++;
    }

    if (consumed != NULL) *consumed = in_pos;
    if (written != NULL) *written = out_pos;
    if (stats != NULL) {
        stats->bytes = stream->decoded_bytes;
    }
    return 0;
}

int ecc_decode_stream_finish(ecc_decode_stream *stream) {
    if (stream == NULL) {
        return -3;
    }
    if (stream->has_carry) {
        return -1;
    }
    return 0;
}

/* 4-bit repair stream */
void ecc_repair_stream_init(ecc_repair_stream *stream) {
    if (stream == NULL) return;
    stream->has_carry = 0;
    stream->carry = 0;
    stream->processed_bytes = 0;
}

int ecc_repair_stream_update(ecc_repair_stream *stream,
                            const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t output_capacity,
                            size_t *consumed, size_t *written,
                            size_t *bad_index, ecc_decode_stats *stats,
                            ecc_corrected_fn on_corrected, void *context) {
    size_t in_pos = 0;
    size_t out_pos = 0;
    if (stream == NULL || (input == NULL && input_size != 0) ||
        (output == NULL && output_capacity != 0)) {
        if (consumed != NULL) *consumed = 0;
        if (written != NULL) *written = 0;
        return -3;
    }

    /* Process a carried byte if possible. */
    /* Fallback: process using buffer decode for correctness. */
    /* This simple implementation handles whole pairs only. */
    if (stream->has_carry && in_pos < input_size && out_pos + 2 <= output_capacity) {
        uint8_t pair[2] = {stream->carry, input[in_pos]};
        uint8_t data_byte = 0;
        int c0 = 0, p0 = 0, c1 = 0, p1 = 0;
        if (ecc_decode(pair[0], &data_byte, &c0, &p0) != 0) {
            if (bad_index != NULL) *bad_index = stream->processed_bytes;
            if (consumed != NULL) *consumed = in_pos;
            if (written != NULL) *written = out_pos;
            if (stats != NULL) stats->uncorrectable = 1;
            return -1;
        }
        /* data_byte currently from low codeword only; need high nibble */
        uint8_t low = data_byte;
        uint8_t high = 0;
        int posh = 0;
        if (ecc_decode(pair[1], &high, &c1, &posh) != 0) {
            if (bad_index != NULL) *bad_index = stream->processed_bytes;
            if (consumed != NULL) *consumed = in_pos + 1;
            if (written != NULL) *written = out_pos;
            if (stats != NULL) stats->uncorrectable = 1;
            return -1;
        }
        uint8_t value = (uint8_t)(low | (high << 4));
        if (c0 && on_corrected != NULL) on_corrected(context, stream->processed_bytes * 2u, p0);
        if (c1 && on_corrected != NULL) on_corrected(context, stream->processed_bytes * 2u + 1u, p1);
        if (stats != NULL) {
            if (c0) stats->corrected_bits++;
            if (c1) stats->corrected_bits++;
        }
        uint8_t enc[2];
        ecc_encode_buffer(&value, 1, enc);
        if (output != NULL) {
            output[out_pos] = enc[0];
            output[out_pos + 1] = enc[1];
        }
        stream->processed_bytes++;
        out_pos += 2;
        stream->has_carry = 0;
        in_pos++;
    }

    while (in_pos + 1 < input_size && out_pos + 2 <= output_capacity) {
        uint8_t data_byte_low = 0, data_byte_high = 0;
        int c0 = 0, p0 = 0, c1 = 0, p1 = 0;
        if (ecc_decode(input[in_pos], &data_byte_low, &c0, &p0) != 0) {
            if (bad_index != NULL) *bad_index = stream->processed_bytes;
            if (consumed != NULL) *consumed = in_pos;
            if (written != NULL) *written = out_pos;
            if (stats != NULL) stats->uncorrectable = 1;
            return -1;
        }
        if (ecc_decode(input[in_pos + 1], &data_byte_high, &c1, &p1) != 0) {
            if (bad_index != NULL) *bad_index = stream->processed_bytes;
            if (consumed != NULL) *consumed = in_pos + 1;
            if (written != NULL) *written = out_pos;
            if (stats != NULL) stats->uncorrectable = 1;
            return -1;
        }
        uint8_t value = (uint8_t)(data_byte_low | (data_byte_high << 4));
        if (c0 && on_corrected != NULL) on_corrected(context, stream->processed_bytes * 2u, p0);
        if (c1 && on_corrected != NULL) on_corrected(context, stream->processed_bytes * 2u + 1u, p1);
        if (stats != NULL) {
            if (c0) stats->corrected_bits++;
            if (c1) stats->corrected_bits++;
        }
        uint8_t enc[2];
        ecc_encode_buffer(&value, 1, enc);
        if (output != NULL) {
            output[out_pos] = enc[0];
            output[out_pos + 1] = enc[1];
        }
        stream->processed_bytes++;
        in_pos += 2;
        out_pos += 2;
    }

    if (in_pos < input_size && stream->has_carry == 0) {
        stream->carry = input[in_pos];
        stream->has_carry = 1;
        in_pos++;
    }

    if (consumed != NULL) *consumed = in_pos;
    if (written != NULL) *written = out_pos;
    if (stats != NULL) {
        stats->bytes = stream->processed_bytes * 2u;
    }
    return 0;
}

int ecc_repair_stream_finish(ecc_repair_stream *stream) {
    if (stream == NULL) return -3;
    if (stream->has_carry) return -1;
    return 0;
}

/* 64-bit encode stream */
void ecc64_encode_stream_init(ecc64_encode_stream *stream, int raw) {
    if (stream == NULL) return;
    stream->pending_len = 0;
    stream->total_size = 0;
    stream->raw = raw;
}

int ecc64_encode_stream_update(ecc64_encode_stream *stream,
                               const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t output_capacity,
                               size_t *consumed, size_t *written) {
    size_t in_pos = 0;
    size_t out_pos = 0;
    if (stream == NULL || (input == NULL && input_size != 0) ||
        (output == NULL && output_capacity != 0)) {
        if (consumed != NULL) *consumed = 0;
        if (written != NULL) *written = 0;
        return -3;
    }

    while (stream->pending_len == 8 && out_pos + 9 <= output_capacity) {
        uint64_t value = 0;
        for (int i = 0; i < 8; i++) value |= (uint64_t)stream->pending[i] << (8 * i);
        ecc64_encode(value, output + out_pos);
        out_pos += 9;
        stream->pending_len = 0;
    }

    while (in_pos < input_size) {
        if (stream->pending_len < 8) {
            stream->pending[stream->pending_len++] = input[in_pos++];
            stream->total_size++;
            if (stream->total_size == 0) { /* overflow guard not needed for size_t->uint64 */ }
        } else {
            if (out_pos + 9 <= output_capacity) {
                uint64_t value = 0;
                for (int i = 0; i < 8; i++) value |= (uint64_t)stream->pending[i] << (8 * i);
                ecc64_encode(value, output + out_pos);
                out_pos += 9;
                stream->pending_len = 0;
            } else {
                break;
            }
        }
    }

    while (stream->pending_len == 8 && out_pos + 9 <= output_capacity) {
        uint64_t value = 0;
        for (int i = 0; i < 8; i++) value |= (uint64_t)stream->pending[i] << (8 * i);
        ecc64_encode(value, output + out_pos);
        out_pos += 9;
        stream->pending_len = 0;
    }

    if (consumed != NULL) *consumed = in_pos;
    if (written != NULL) *written = out_pos;
    return 0;
}

int ecc64_encode_stream_finish(ecc64_encode_stream *stream,
                               uint8_t *output, size_t output_capacity,
                               size_t *written) {
    size_t out_pos = 0;
    if (stream == NULL || (output == NULL && output_capacity != 0)) {
        if (written != NULL) *written = 0;
        return -3;
    }
    if (stream->pending_len > 0) {
        if (out_pos + 9 > output_capacity) {
            if (written != NULL) *written = 0;
            return -4;
        }
        uint8_t block[8];
        for (size_t i = 0; i < 8; i++) block[i] = (i < stream->pending_len) ? stream->pending[i] : 0;
        uint64_t value = 0;
        for (int i = 0; i < 8; i++) value |= (uint64_t)block[i] << (8 * i);
        ecc64_encode(value, output + out_pos);
        out_pos += 9;
        stream->pending_len = 0;
    }
    if (!stream->raw) {
        if (out_pos + 9 > output_capacity) {
            if (written != NULL) *written = out_pos;
            return -4;
        }
        ecc64_encode(stream->total_size, output + out_pos);
        out_pos += 9;
    }
    if (written != NULL) *written = out_pos;
    return 0;
}

/* 64-bit decode stream */
void ecc64_decode_stream_init(ecc64_decode_stream *stream, int raw) {
    if (stream == NULL) return;
    stream->carry_len = 0;
    stream->has_held = 0;
    stream->has_pending = 0;
    stream->payload_blocks = 0;
    stream->decoded_bytes = 0;
    stream->raw = raw;
}

int ecc64_decode_stream_update(ecc64_decode_stream *stream,
                               const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t output_capacity,
                               size_t *consumed, size_t *written,
                               size_t *bad_index, ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context) {
    size_t in_pos = 0;
    size_t out_pos = 0;
    if (stream == NULL || (input == NULL && input_size != 0) ||
        (output == NULL && output_capacity != 0)) {
        if (consumed != NULL) *consumed = 0;
        if (written != NULL) *written = 0;
        return -3;
    }

    for (;;) {
        if (stream->has_pending && out_pos + 8 <= output_capacity) {
            memcpy(output + out_pos, stream->pending, 8);
            out_pos += 8;
            stream->decoded_bytes += 8;
            stream->has_pending = 0;
        }

        while (stream->carry_len < 9 && in_pos < input_size) {
            stream->carry[stream->carry_len++] = input[in_pos++];
        }

        if (stream->carry_len == 9) {
            if (stream->has_pending) {
                /* Wait for output space. */
                break;
            }
            if (!stream->has_held) {
                memcpy(stream->held, stream->carry, 9);
                stream->has_held = 1;
                stream->carry_len = 0;
                continue;
            } else {
                uint64_t value = 0;
                int corrected = 0;
                int pos = 0;
                if (ecc64_decode(stream->held, &value, &corrected, &pos) != 0) {
                    if (bad_index != NULL) *bad_index = stream->decoded_bytes + (stream->has_pending ? 8u : 0u);
                    if (consumed != NULL) *consumed = in_pos;
                    if (written != NULL) *written = out_pos;
                    if (stats != NULL) stats->uncorrectable = 1;
                    return -1;
                }
                if (corrected) {
                    if (stats != NULL) stats->corrected_bits++;
                    if (on_corrected != NULL) on_corrected(context, stream->payload_blocks, pos);
                }
                for (int i = 0; i < 8; i++) stream->pending[i] = (uint8_t)(value >> (8 * i));
                stream->has_pending = 1;
                stream->payload_blocks++;
                memcpy(stream->held, stream->carry, 9);
                stream->has_held = 1;
                stream->carry_len = 0;
                continue;
            }
        }

        break;
    }

    if (stream->has_pending && out_pos + 8 <= output_capacity) {
        memcpy(output + out_pos, stream->pending, 8);
        out_pos += 8;
        stream->decoded_bytes += 8;
        stream->has_pending = 0;
    }

    if (consumed != NULL) *consumed = in_pos;
    if (written != NULL) *written = out_pos;
    if (stats != NULL) stats->bytes = stream->decoded_bytes;
    return 0;
}

int ecc64_decode_stream_finish(ecc64_decode_stream *stream,
                               uint8_t *output, size_t output_capacity,
                               size_t *written, size_t *bad_index,
                               ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context) {
    size_t out_pos = 0;
    if (stream == NULL || (output == NULL && output_capacity != 0)) {
        if (written != NULL) *written = 0;
        return -3;
    }

    if (stream->raw) {
        if (stream->has_pending) {
            if (out_pos + 8 > output_capacity) {
                if (written != NULL) *written = out_pos;
                return -4;
            }
            memcpy(output + out_pos, stream->pending, 8);
            out_pos += 8;
            stream->decoded_bytes += 8;
            stream->has_pending = 0;
        }
        if (stream->carry_len != 0) {
            if (written != NULL) *written = out_pos;
            return -2;
        }
        if (stream->has_held) {
            uint64_t value = 0;
            int corrected = 0;
            int pos = 0;
            if (ecc64_decode(stream->held, &value, &corrected, &pos) != 0) {
                if (bad_index != NULL) *bad_index = stream->decoded_bytes;
                if (written != NULL) *written = out_pos;
                if (stats != NULL) stats->uncorrectable = 1;
                return -1;
            }
            if (corrected) {
                if (stats != NULL) stats->corrected_bits++;
                if (on_corrected != NULL) on_corrected(context, stream->payload_blocks, pos);
            }
            if (out_pos + 8 > output_capacity) {
                if (written != NULL) *written = out_pos;
                return -4;
            }
            for (int i = 0; i < 8; i++) output[out_pos + i] = (uint8_t)(value >> (8 * i));
            out_pos += 8;
            stream->decoded_bytes += 8;
            stream->has_held = 0;
            stream->payload_blocks++;
        }
        if (written != NULL) *written = out_pos;
        if (stats != NULL) stats->bytes = stream->decoded_bytes;
        return 0;
    }

    /* buffer format */
    if (stream->has_pending) {
        /* hold; written after length validation */
    }
    if (stream->carry_len != 0 || !stream->has_held) {
        if (written != NULL) *written = out_pos;
        return -2;
    }

    uint64_t length = 0;
    int corrected = 0;
    int pos = 0;
    if (ecc64_decode(stream->held, &length, &corrected, &pos) != 0) {
        if (bad_index != NULL) *bad_index = stream->decoded_bytes + (stream->has_pending ? 8u : 0u);
        if (written != NULL) *written = out_pos;
        if (stats != NULL) stats->uncorrectable = 1;
        return -1;
    }

    int bad_length = 0;
    if (stream->payload_blocks == 0) {
        if (length != 0) bad_length = 1;
    } else if (length > (uint64_t)stream->payload_blocks * 8u ||
               length <= (uint64_t)(stream->payload_blocks - 1u) * 8u) {
        bad_length = 1;
    }
    if (bad_length) {
        if (written != NULL) *written = out_pos;
        return -2;
    }
    if (corrected) {
        if (stats != NULL) stats->corrected_bits++;
        if (on_corrected != NULL) on_corrected(context, stream->payload_blocks, pos);
    }

    if (stream->payload_blocks > 0) {
        size_t tail = (size_t)length - (stream->payload_blocks - 1u) * 8u;
        if (stream->has_pending) {
            if (out_pos + tail > output_capacity) {
                if (written != NULL) *written = out_pos;
                return -4;
            }
            memcpy(output + out_pos, stream->pending, tail);
            out_pos += tail;
            stream->decoded_bytes += tail;
            stream->has_pending = 0;
        } else {
            if (written != NULL) *written = out_pos;
            return -3;
        }
    }

    stream->has_held = 0;
    if (written != NULL) *written = out_pos;
    if (stats != NULL) stats->bytes = stream->decoded_bytes;
    return 0;
}

/* 64-bit repair stream */
void ecc64_repair_stream_init(ecc64_repair_stream *stream, int raw) {
    if (stream == NULL) return;
    stream->carry_len = 0;
    stream->has_held = 0;
    stream->payload_blocks = 0;
    stream->processed_bytes = 0;
    stream->raw = raw;
}

int ecc64_repair_stream_update(ecc64_repair_stream *stream,
                               const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t output_capacity,
                               size_t *consumed, size_t *written,
                               size_t *bad_index, ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context) {
    size_t in_pos = 0;
    size_t out_pos = 0;
    if (stream == NULL || (input == NULL && input_size != 0) ||
        (output == NULL && output_capacity != 0)) {
        if (consumed != NULL) *consumed = 0;
        if (written != NULL) *written = 0;
        return -3;
    }

    for (;;) {
        while (stream->carry_len < 9 && in_pos < input_size) {
            stream->carry[stream->carry_len++] = input[in_pos++];
        }

        if (stream->carry_len == 9) {
            if (!stream->has_held) {
                memcpy(stream->held, stream->carry, 9);
                stream->has_held = 1;
                stream->carry_len = 0;
                continue;
            } else {
                if (out_pos + 9 > output_capacity) {
                    break;
                }
                uint64_t value = 0;
                int corrected = 0;
                int pos = 0;
                if (ecc64_decode(stream->held, &value, &corrected, &pos) != 0) {
                    if (bad_index != NULL) *bad_index = stream->processed_bytes * 9u;
                    if (consumed != NULL) *consumed = in_pos;
                    if (written != NULL) *written = out_pos;
                    if (stats != NULL) stats->uncorrectable = 1;
                    return -1;
                }
                if (corrected) {
                    if (stats != NULL) stats->corrected_bits++;
                    if (on_corrected != NULL) on_corrected(context, stream->payload_blocks, pos);
                }
                ecc64_encode(value, output + out_pos);
                out_pos += 9;
                stream->processed_bytes++;
                stream->payload_blocks++;
                memcpy(stream->held, stream->carry, 9);
                stream->has_held = 1;
                stream->carry_len = 0;
                continue;
            }
        }
        break;
    }

    if (consumed != NULL) *consumed = in_pos;
    if (written != NULL) *written = out_pos;
    if (stats != NULL) stats->bytes = stream->processed_bytes * 9u;
    return 0;
}

int ecc64_repair_stream_finish(ecc64_repair_stream *stream,
                               uint8_t *output, size_t output_capacity,
                               size_t *written, size_t *bad_index,
                               ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context) {
    size_t out_pos = 0;
    if (stream == NULL || (output == NULL && output_capacity != 0)) {
        if (written != NULL) *written = 0;
        return -3;
    }
    if (stream->carry_len != 0) {
        if (written != NULL) *written = 0;
        return -2;
    }
    if (!stream->has_held) {
        if (stream->raw) {
            if (written != NULL) *written = 0;
            return 0;
        }
        /* empty buffer format: length 0 */
        if (out_pos + 9 > output_capacity) {
            if (written != NULL) *written = 0;
            return -4;
        }
        ecc64_encode(0, output + out_pos);
        out_pos += 9;
        if (written != NULL) *written = out_pos;
        if (stats != NULL) stats->bytes = 9;
        return 0;
    }

    if (stream->raw) {
        uint64_t value = 0;
        int corrected = 0;
        int pos = 0;
        if (ecc64_decode(stream->held, &value, &corrected, &pos) != 0) {
            if (bad_index != NULL) *bad_index = stream->processed_bytes * 9u;
            if (written != NULL) *written = out_pos;
            if (stats != NULL) stats->uncorrectable = 1;
            return -1;
        }
        if (corrected) {
            if (stats != NULL) stats->corrected_bits++;
            if (on_corrected != NULL) on_corrected(context, stream->payload_blocks, pos);
        }
        if (out_pos + 9 > output_capacity) {
            if (written != NULL) *written = out_pos;
            return -4;
        }
        ecc64_encode(value, output + out_pos);
        out_pos += 9;
        stream->processed_bytes++;
        stream->payload_blocks++;
    } else {
        /* buffer format: held is length word */
        uint64_t length = 0;
        int corrected = 0;
        int pos = 0;
        if (ecc64_decode(stream->held, &length, &corrected, &pos) != 0) {
            if (bad_index != NULL) *bad_index = stream->processed_bytes * 9u;
            if (written != NULL) *written = out_pos;
            if (stats != NULL) stats->uncorrectable = 1;
            return -1;
        }
        if (corrected) {
            if (stats != NULL) stats->corrected_bits++;
            if (on_corrected != NULL) on_corrected(context, stream->payload_blocks, pos);
        }
        if (out_pos + 9 > output_capacity) {
            if (written != NULL) *written = out_pos;
            return -4;
        }
        ecc64_encode(length, output + out_pos);
        out_pos += 9;
        stream->processed_bytes++;
    }

    stream->has_held = 0;
    if (written != NULL) *written = out_pos;
    if (stats != NULL) stats->bytes = stream->processed_bytes * 9u;
    return 0;
}

/* Buffer-level repair helpers */
ecc_error_code ecc_repair_buffer(const uint8_t *input, size_t input_size,
                                uint8_t *output, size_t *bad_index,
                                ecc_decode_stats *stats,
                                ecc_corrected_fn on_corrected, void *context) {
    if ((input == NULL && input_size != 0) || output == NULL) {
        return ECC_ERROR_BAD_ARGUMENT;
    }
    if (input_size % 2u != 0) {
        if (bad_index != NULL) *bad_index = 0;
        return ECC_ERROR_BAD_LENGTH;
    }
    if (stats != NULL) {
        stats->bytes = input_size / 2u;
        stats->corrected_bits = 0;
        stats->uncorrectable = 0;
    }
    if (bad_index != NULL) *bad_index = 0;

    for (size_t i = 0; i < input_size / 2u; i++) {
        uint8_t low = 0, high = 0;
        int c0 = 0, p0 = 0, c1 = 0, p1 = 0;
        if (ecc_decode(input[i * 2u], &low, &c0, &p0) != 0) {
            if (bad_index != NULL) *bad_index = i * 2u;
            if (stats != NULL) stats->uncorrectable = 1;
            return ECC_ERROR_UNCORRECTABLE;
        }
        if (ecc_decode(input[i * 2u + 1u], &high, &c1, &p1) != 0) {
            if (bad_index != NULL) *bad_index = i * 2u + 1u;
            if (stats != NULL) stats->uncorrectable = 1;
            return ECC_ERROR_UNCORRECTABLE;
        }
        uint8_t value = (uint8_t)(low | (high << 4));
        if (c0 && on_corrected != NULL) on_corrected(context, i * 2u, p0);
        if (c1 && on_corrected != NULL) on_corrected(context, i * 2u + 1u, p1);
        if (stats != NULL) {
            if (c0) stats->corrected_bits++;
            if (c1) stats->corrected_bits++;
        }
        ecc_encode_buffer(&value, 1, output + i * 2u);
    }
    return ECC_OK;
}

ecc_error_code ecc64_repair_buffer(const uint8_t *input, size_t input_size,
                                  uint8_t *output, size_t *bad_index,
                                  ecc_decode_stats *stats,
                                  ecc_corrected_fn on_corrected, void *context) {
    if ((input == NULL && input_size != 0) || output == NULL) {
        return ECC_ERROR_BAD_ARGUMENT;
    }
    if (input_size == 0 || input_size % ECC64_CODE_BYTES != 0) {
        if (bad_index != NULL) *bad_index = 0;
        return ECC_ERROR_BAD_LENGTH;
    }
    size_t blocks = input_size / ECC64_CODE_BYTES;
    if (stats != NULL) {
        stats->bytes = input_size;
        stats->corrected_bits = 0;
        stats->uncorrectable = 0;
    }
    if (bad_index != NULL) *bad_index = 0;

    uint8_t held[ECC64_CODE_BYTES];
    memcpy(held, input, ECC64_CODE_BYTES);
    for (size_t i = 1; i < blocks; i++) {
        uint64_t value = 0;
        int corrected = 0;
        int pos = 0;
        if (ecc64_decode(held, &value, &corrected, &pos) != 0) {
            if (bad_index != NULL) *bad_index = (i - 1) * ECC64_CODE_BYTES;
            if (stats != NULL) stats->uncorrectable = 1;
            return ECC_ERROR_UNCORRECTABLE;
        }
        if (corrected) {
            if (stats != NULL) stats->corrected_bits++;
            if (on_corrected != NULL) on_corrected(context, i - 1, pos);
        }
        ecc64_encode(value, output + (i - 1) * ECC64_CODE_BYTES);
        memcpy(held, input + i * ECC64_CODE_BYTES, ECC64_CODE_BYTES);
    }
    /* last is length word */
    uint64_t length = 0;
    int corrected = 0;
    int pos = 0;
    if (ecc64_decode(held, &length, &corrected, &pos) != 0) {
        if (bad_index != NULL) *bad_index = (blocks - 1) * ECC64_CODE_BYTES;
        if (stats != NULL) stats->uncorrectable = 1;
        return ECC_ERROR_UNCORRECTABLE;
    }
    if (corrected) {
        if (stats != NULL) stats->corrected_bits++;
        if (on_corrected != NULL) on_corrected(context, blocks - 1, pos);
    }
    ecc64_encode(length, output + (blocks - 1) * ECC64_CODE_BYTES);
    return ECC_OK;
}

ecc_error_code ecc64_repair_buffer_raw(const uint8_t *input, size_t input_size,
                                      uint8_t *output, size_t *bad_index,
                                      ecc_decode_stats *stats,
                                      ecc_corrected_fn on_corrected, void *context) {
    if ((input == NULL && input_size != 0) || output == NULL) {
        return ECC_ERROR_BAD_ARGUMENT;
    }
    if (input_size % ECC64_CODE_BYTES != 0) {
        if (bad_index != NULL) *bad_index = 0;
        return ECC_ERROR_BAD_LENGTH;
    }
    size_t blocks = input_size / ECC64_CODE_BYTES;
    if (stats != NULL) {
        stats->bytes = input_size;
        stats->corrected_bits = 0;
        stats->uncorrectable = 0;
    }
    if (bad_index != NULL) *bad_index = 0;

    for (size_t i = 0; i < blocks; i++) {
        uint64_t value = 0;
        int corrected = 0;
        int pos = 0;
        if (ecc64_decode(input + i * ECC64_CODE_BYTES, &value, &corrected, &pos) != 0) {
            if (bad_index != NULL) *bad_index = i * ECC64_CODE_BYTES;
            if (stats != NULL) stats->uncorrectable = 1;
            return ECC_ERROR_UNCORRECTABLE;
        }
        if (corrected) {
            if (stats != NULL) stats->corrected_bits++;
            if (on_corrected != NULL) on_corrected(context, i, pos);
        }
        ecc64_encode(value, output + i * ECC64_CODE_BYTES);
    }
    return ECC_OK;
}

uint32_t ecc_crc32(const uint8_t *data, size_t size) {
    uint32_t crc = 0xFFFFFFFFu;
    if (data == NULL) return 0;
    for (size_t i = 0; i < size; i++) {
        crc ^= data[i];
        for (int k = 0; k < 8; k++) {
            if (crc & 1) crc = (crc >> 1) ^ 0xEDB88320u;
            else crc >>= 1;
        }
    }
    return crc ^ 0xFFFFFFFFu;
}

int ecc_header_write(uint8_t output[ECC_HEADER_SIZE], ecc_file_mode mode) {
    return ecc_header_write_hash(output, mode, 0);
}

int ecc_header_write_hash(uint8_t output[ECC_HEADER_SIZE], ecc_file_mode mode,
                          uint32_t content_hash) {
    if (output == NULL) {
        return ECC_ERROR_BAD_ARGUMENT;
    }
    uint8_t mode_code = 0;
    switch (mode) {
    case ECC_FILE_4: mode_code = 0x34; break;
    case ECC_FILE_64: mode_code = 0x36; break;
    case ECC_FILE_64RAW: mode_code = 0x52; break;
    case ECC_FILE_64RAWLEN: mode_code = 0x4C; break;
    default: return ECC_ERROR_BAD_ARGUMENT;
    }
    output[0] = 0x45;
    output[1] = 0x43;
    output[2] = 0x43;
    output[3] = 0x46;
    output[4] = 0x02;
    output[5] = mode_code;
    output[6] = (uint8_t)(content_hash & 0xFFu);
    output[7] = (uint8_t)((content_hash >> 8) & 0xFFu);
    output[8] = (uint8_t)((content_hash >> 16) & 0xFFu);
    output[9] = (uint8_t)((content_hash >> 24) & 0xFFu);
    return ECC_OK;
}

int ecc_header_read(const uint8_t *input, size_t input_size) {
    if (input == NULL) {
        return ECC_ERROR_BAD_ARGUMENT;
    }
    if (input_size < 6 || input[0] != 0x45 ||
        input[1] != 0x43 || input[2] != 0x43 || input[3] != 0x46) {
        return ECC_FILE_NONE;
    }
    if (input[4] == 0x01) {
        /* Version 1: 6-byte header, no hash. */
        switch (input[5]) {
        case 0x34: return ECC_FILE_4;
        case 0x36: return ECC_FILE_64;
        case 0x52: return ECC_FILE_64RAW;
        case 0x4C: return ECC_FILE_64RAWLEN;
        default: return ECC_ERROR_BAD_HEADER_MODE;
        }
    }
    if (input[4] != 0x02) {
        return ECC_ERROR_BAD_HEADER_VERSION;
    }
    if (input_size < ECC_HEADER_SIZE) {
        return ECC_ERROR_BAD_HEADER_VERSION;
    }
    switch (input[5]) {
    case 0x34: return ECC_FILE_4;
    case 0x36: return ECC_FILE_64;
    case 0x52: return ECC_FILE_64RAW;
    case 0x4C: return ECC_FILE_64RAWLEN;
    default: return ECC_ERROR_BAD_HEADER_MODE;
    }
}

uint32_t ecc_header_read_hash(const uint8_t *input, size_t input_size) {
    if (input == NULL || input_size < ECC_HEADER_SIZE ||
        input[0] != 0x45 || input[1] != 0x43 ||
        input[2] != 0x43 || input[3] != 0x46 || input[4] != 0x02) {
        return 0;
    }
    return (uint32_t)input[6] | ((uint32_t)input[7] << 8) |
           ((uint32_t)input[8] << 16) | ((uint32_t)input[9] << 24);
}

int ecc_header_read_version(const uint8_t *input, size_t input_size) {
    if (input == NULL || input_size < 6 ||
        input[0] != 0x45 || input[1] != 0x43 ||
        input[2] != 0x43 || input[3] != 0x46) {
        return 0;
    }
    return input[4];
}
