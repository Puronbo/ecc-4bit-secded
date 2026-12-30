#ifndef ECC_H
#define ECC_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ECC_VERSION "1.5.0"

#define ECC_DATA_BITS 4
#define ECC_CODE_BITS 8

#define ECC64_DATA_BITS 64
#define ECC64_CODE_BITS 72
#define ECC64_CODE_BYTES 9

#define ECC_HEADER_SIZE 10

/* File header modes (SPEC.md, File header). */
typedef enum {
    ECC_FILE_NONE = 0,
    ECC_FILE_4 = 1,
    ECC_FILE_64 = 2,
    ECC_FILE_64RAW = 3,
    ECC_FILE_64RAWLEN = 4
} ecc_file_mode;

typedef struct {
    size_t bytes;
    size_t corrected_bits;
    size_t uncorrectable;
} ecc_decode_stats;

/*
 * 4-bit mode: encode the low 4 bits of data into one 8-bit codeword.
 * The high 4 bits of data are ignored.
 */
uint8_t ecc_encode(uint8_t data);

/*
 * 4-bit mode: decode one 8-bit codeword.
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

/*
 * Called once for each corrected bit by the detailed decode functions.
 * index is the 0-based codeword index. In 4-bit mode, codeword 2*i is the
 * low codeword of output byte i and codeword 2*i+1 is the high codeword.
 * In 64-bit buffer mode, payload codewords are 0..blocks-1 and the length
 * word has index blocks. bit_pos is 1..8 in 4-bit mode and 1..72 in 64-bit
 * mode.
 */
typedef void (*ecc_corrected_fn)(void *context, size_t index, int bit_pos);

/*
 * Same as ecc_decode_buffer_stats, and calls on_corrected for each corrected
 * bit when on_corrected is not NULL.
 */
int ecc_decode_buffer_cb(const uint8_t *input, size_t input_size,
                         uint8_t *output, size_t *bad_index,
                         ecc_decode_stats *stats,
                         ecc_corrected_fn on_corrected, void *context);

/*
 * 64-bit mode: encode one 64-bit value into a 9-byte codeword.
 * Bit k of the codeword is bit (k % 8) of codeword[k / 8].
 */
void ecc64_encode(uint64_t data, uint8_t codeword[ECC64_CODE_BYTES]);

/*
 * 64-bit mode: decode one 9-byte codeword.
 *
 * Returns 0 when the codeword is clean or a single-bit error was corrected.
 * Returns -1 when the error is uncorrectable.
 *
 * data       receives the 64 data bits (may be NULL).
 * corrected  receives 1 if a bit was flipped, else 0 (may be NULL).
 * error_pos  receives 1..72 for a corrected bit, 0 for a clean word
 *            (may be NULL).
 */
int ecc64_decode(const uint8_t codeword[ECC64_CODE_BYTES], uint64_t *data,
                 int *corrected, int *error_pos);

/*
 * 64-bit buffer format: input is split into 8-byte blocks. The last block
 * is padded with zero bytes. Each block becomes one 9-byte codeword
 * (little-endian byte order for the 64-bit value). After the blocks is
 * one 9-byte length codeword that holds the original input size.
 *
 * ecc64_encoded_size returns the exact output size, or 0 on overflow.
 */
size_t ecc64_encoded_size(size_t input_size);

/*
 * Maximum output size for an encoded buffer of encoded_size bytes.
 * Returns 0 when encoded_size is not a valid nonzero multiple of 9
 * or on overflow.
 */
size_t ecc64_decoded_capacity(size_t encoded_size);

/*
 * Encode a byte buffer. output must hold ecc64_encoded_size(input_size)
 * bytes, which is (ceil(input_size / 8) + 1) * 9.
 */
int ecc64_encode_buffer(const uint8_t *input, size_t input_size,
                        uint8_t *output);

/*
 * Decode a buffer produced by ecc64_encode_buffer.
 * input_size must be a nonzero multiple of 9.
 * output must hold ecc64_decoded_capacity(input_size) bytes.
 *
 * Returns 0 on success. written receives the exact decoded size
 * (may be NULL). Returns -1 on a bad argument, a bad length word,
 * or an uncorrectable codeword. On an uncorrectable codeword,
 * bad_index receives the output byte index of the bad block
 * (or the end index when the length word is bad).
 */
int ecc64_decode_buffer(const uint8_t *input, size_t input_size,
                        uint8_t *output, size_t *written, size_t *bad_index);

/*
 * Same as ecc64_decode_buffer, and fills stats when stats is not NULL.
 * stats->corrected_bits counts corrected codewords.
 */
int ecc64_decode_buffer_stats(const uint8_t *input, size_t input_size,
                              uint8_t *output, size_t *written,
                              size_t *bad_index, ecc_decode_stats *stats);

/*
 * Same as ecc64_decode_buffer_stats, and calls on_corrected for each
 * corrected bit when on_corrected is not NULL.
 */
int ecc64_decode_buffer_cb(const uint8_t *input, size_t input_size,
                           uint8_t *output, size_t *written,
                           size_t *bad_index, ecc_decode_stats *stats,
                           ecc_corrected_fn on_corrected, void *context);

/*
 * 64-bit raw format: the same 9-byte codewords as the buffer format, but
 * with no length word. The last block is padded with zero bytes.
 *
 * ecc64_raw_encoded_size returns ceil(input_size / 8) * 9, or 0 on overflow.
 * ecc64_raw_decoded_capacity returns (encoded_size / 9) * 8, or 0 when
 * encoded_size is not a multiple of 9 or on overflow. encoded_size 0 is
 * valid and gives 0 bytes.
 */
size_t ecc64_raw_encoded_size(size_t input_size);
size_t ecc64_raw_decoded_capacity(size_t encoded_size);

/*
 * Encode a byte buffer in the raw format. output must hold
 * ecc64_raw_encoded_size(input_size) bytes.
 */
int ecc64_encode_buffer_raw(const uint8_t *input, size_t input_size,
                            uint8_t *output);

/*
 * Decode a raw buffer. input_size must be a multiple of 9.
 * output must hold ecc64_raw_decoded_capacity(input_size) bytes.
 *
 * The output is whole 8-byte blocks, so it includes the zero padding of
 * the last block. written receives blocks * 8 (may be NULL).
 * Returns 0 on success. Returns -1 on a bad argument or an uncorrectable
 * codeword. On an uncorrectable codeword, bad_index receives the output
 * byte index of the bad block.
 */
int ecc64_decode_buffer_raw(const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t *written,
                            size_t *bad_index);

/*
 * Same as ecc64_decode_buffer_raw, and fills stats when stats is not NULL.
 */
int ecc64_decode_buffer_raw_stats(const uint8_t *input, size_t input_size,
                                  uint8_t *output, size_t *written,
                                  size_t *bad_index,
                                  ecc_decode_stats *stats);

/*
 * Same as ecc64_decode_buffer_raw_stats, and calls on_corrected for each
 * corrected bit when on_corrected is not NULL. index is the 0-based block
 * index.
 */
int ecc64_decode_buffer_raw_cb(const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t *written,
                               size_t *bad_index, ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context);

/* Streaming decode state for 4-bit mode. */
typedef struct {
    int has_carry;
    uint8_t carry;
    size_t decoded_bytes;
} ecc_decode_stream;

void ecc_decode_stream_init(ecc_decode_stream *stream);

/* Process a chunk. consumed and written may be NULL. */
int ecc_decode_stream_update(ecc_decode_stream *stream,
                             const uint8_t *input, size_t input_size,
                             uint8_t *output, size_t output_capacity,
                             size_t *consumed, size_t *written,
                             size_t *bad_index, ecc_decode_stats *stats,
                             ecc_corrected_fn on_corrected, void *context);

/* Returns 0 if no leftover byte, -1 otherwise. */
int ecc_decode_stream_finish(ecc_decode_stream *stream);

/* Streaming repair state for 4-bit mode. */
typedef struct {
    int has_carry;
    uint8_t carry;
    size_t processed_bytes;
} ecc_repair_stream;

void ecc_repair_stream_init(ecc_repair_stream *stream);
int ecc_repair_stream_update(ecc_repair_stream *stream,
                             const uint8_t *input, size_t input_size,
                             uint8_t *output, size_t output_capacity,
                             size_t *consumed, size_t *written,
                             size_t *bad_index, ecc_decode_stats *stats,
                             ecc_corrected_fn on_corrected, void *context);
int ecc_repair_stream_finish(ecc_repair_stream *stream);

/* Streaming encode state for 64-bit mode. */
typedef struct {
    uint8_t pending[8];
    size_t pending_len;
    uint64_t total_size;
    int raw;
} ecc64_encode_stream;

void ecc64_encode_stream_init(ecc64_encode_stream *stream, int raw);
int ecc64_encode_stream_update(ecc64_encode_stream *stream,
                               const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t output_capacity,
                               size_t *consumed, size_t *written);
int ecc64_encode_stream_finish(ecc64_encode_stream *stream,
                               uint8_t *output, size_t output_capacity,
                               size_t *written);

/* Streaming decode state for 64-bit mode. */
typedef struct {
    uint8_t carry[9];
    size_t carry_len;
    int has_held;
    uint8_t held[9];
    int has_pending;
    uint8_t pending[8];
    size_t payload_blocks;
    size_t decoded_bytes;
    int raw;
} ecc64_decode_stream;

void ecc64_decode_stream_init(ecc64_decode_stream *stream, int raw);
int ecc64_decode_stream_update(ecc64_decode_stream *stream,
                               const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t output_capacity,
                               size_t *consumed, size_t *written,
                               size_t *bad_index, ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context);
int ecc64_decode_stream_finish(ecc64_decode_stream *stream,
                               uint8_t *output, size_t output_capacity,
                               size_t *written, size_t *bad_index,
                               ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context);

/* Streaming repair state for 64-bit mode. */
typedef struct {
    uint8_t carry[9];
    size_t carry_len;
    int has_held;
    uint8_t held[9];
    size_t payload_blocks;
    size_t processed_bytes;
    int raw;
} ecc64_repair_stream;

void ecc64_repair_stream_init(ecc64_repair_stream *stream, int raw);
int ecc64_repair_stream_update(ecc64_repair_stream *stream,
                               const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t output_capacity,
                               size_t *consumed, size_t *written,
                               size_t *bad_index, ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context);
int ecc64_repair_stream_finish(ecc64_repair_stream *stream,
                               uint8_t *output, size_t output_capacity,
                               size_t *written, size_t *bad_index,
                               ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context);


/* Machine-readable result codes. */
typedef enum {
    ECC_OK = 0,
    ECC_ERROR_UNCORRECTABLE = -1,
    ECC_ERROR_BAD_LENGTH = -2,
    ECC_ERROR_BAD_ARGUMENT = -3,
    ECC_ERROR_OUTPUT_TOO_SMALL = -4,
    ECC_ERROR_BAD_HEADER_VERSION = -5,
    ECC_ERROR_BAD_HEADER_MODE = -6,
    ECC_ERROR_BAD_HEADER_HASH = -7
} ecc_error_code;

/* Buffer-level repair helpers. */
ecc_error_code ecc_repair_buffer(const uint8_t *input, size_t input_size,
                                uint8_t *output, size_t *bad_index,
                                ecc_decode_stats *stats,
                                ecc_corrected_fn on_corrected, void *context);

ecc_error_code ecc64_repair_buffer(const uint8_t *input, size_t input_size,
                                  uint8_t *output, size_t *bad_index,
                                  ecc_decode_stats *stats,
                                  ecc_corrected_fn on_corrected, void *context);

ecc_error_code ecc64_repair_buffer_raw(const uint8_t *input, size_t input_size,
                                      uint8_t *output, size_t *bad_index,
                                      ecc_decode_stats *stats,
                                      ecc_corrected_fn on_corrected, void *context);

/*
 * File header helpers. The 10-byte header is magic "ECCF", version 2, one
 * mode byte ('4', '6', 'R', or 'L'), and a 4-byte CRC-32 of the decoded content
 * (little-endian). It is not covered by ECC.
 *
 * Version 1 headers (6 bytes) are still read, with a zero hash.
 *
 * ecc_header_write fills output and returns ECC_OK, or
 * ECC_ERROR_BAD_ARGUMENT for an unknown mode.
 *
 * ecc_header_read returns the header mode, ECC_FILE_NONE when the input has
 * no header (short input or different magic), or a negative error code for
 * a bad version or mode byte.
 *
 * ecc_header_read_hash returns the stored CRC-32 (0 for version 1).
 * ecc_crc32 computes the CRC-32 of a buffer.
 */
uint32_t ecc_crc32(const uint8_t *data, size_t size);
int ecc_header_write_hash(uint8_t output[ECC_HEADER_SIZE], ecc_file_mode mode,
                          uint32_t content_hash);
#define ecc_header_write_2(output, mode) ecc_header_write_hash((output), (mode), 0)
#define ecc_header_write_3(output, mode, hash) ecc_header_write_hash((output), (mode), (hash))
#define _ECC_HDR_4TH(_1, _2, _3, _4, ...) _4
#define _ECC_HDR_MACRO(...) _ECC_HDR_4TH(__VA_ARGS__, ecc_header_write_3, ecc_header_write_2, )
#define ecc_header_write(...) _ECC_HDR_MACRO(__VA_ARGS__)(__VA_ARGS__)
int ecc_header_read(const uint8_t *input, size_t input_size);
uint32_t ecc_header_read_hash(const uint8_t *input, size_t input_size);
int ecc_header_read_version(const uint8_t *input, size_t input_size);

#ifdef __cplusplus
}
#endif

#endif
