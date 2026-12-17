#ifndef ECC_H
#define ECC_H

#include <stddef.h>
#include <stdint.h>

#define ECC_DATA_BITS 4
#define ECC_CODE_BITS 8

typedef struct {
    size_t bytes;
    size_t corrected_bits;
    size_t uncorrectable;
} ecc_decode_stats;

/*
 * Encode the low 4 bits of data into one 8-bit codeword.
 * The high 4 bits of data are ignored.
 */
uint8_t ecc_encode(uint8_t data);

/*
 * Decode one 8-bit codeword.
 *
 * Returns 0 when the codeword is clean or a single-bit error was corrected.
 * Returns -1 when a double-bit error is detected.
 *
 * data       receives the 4 data bits (may be NULL).
 * corrected  receives 1 if a bit was flipped, else 0 (may be NULL).
 * error_pos  receives 1..8 for a corrected bit, 0 for a clean word
 *            (may be NULL).
 */
int ecc_decode(uint8_t codeword, uint8_t *data, int *corrected, int *error_pos);

/* Number of encoded bytes for input_size bytes, or 0 on overflow. */
size_t ecc_encoded_size(size_t input_size);

/*
 * Encode a byte buffer. Each input byte becomes two codewords:
 * the low nibble first, then the high nibble. output must hold
 * 2 * input_size bytes.
 */
int ecc_encode_buffer(const uint8_t *input, size_t input_size, uint8_t *output);

/*
 * Decode a byte buffer produced by ecc_encode_buffer.
 * input_size must be even. output must hold input_size / 2 bytes.
 *
 * Returns 0 on success. Returns -1 on a bad length, a bad argument,
 * or an uncorrectable codeword. On an uncorrectable codeword,
 * bad_index receives the output byte index.
 */
int ecc_decode_buffer(const uint8_t *input, size_t input_size, uint8_t *output,
                      size_t *bad_index);

/*
 * Same as ecc_decode_buffer, and fills stats when stats is not NULL.
 * stats->corrected_bits counts corrected codewords.
 */
int ecc_decode_buffer_stats(const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t *bad_index,
                            ecc_decode_stats *stats);

#endif
