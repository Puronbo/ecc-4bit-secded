#include "ecc.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHUNK_SIZE 65536u

enum {
    STREAM_OK = 0,
    STREAM_UNCORRECTABLE = -1,
    STREAM_ODD_LENGTH = -2,
    STREAM_IO = -3,
    STREAM_BAD_FORMAT = -4,
    STREAM_UNCORRECTABLE_LENGTH = -5
};

enum {
    CODEC_ENCODE = 0,
    CODEC_DECODE,
    CODEC_ENCODE64,
    CODEC_DECODE64,
    CODEC_CHECK,
    CODEC_CHECK64,
    CODEC_ENCODE64RAW,
    CODEC_DECODE64RAW,
    CODEC_CHECK64RAW,
    CODEC_REPAIR,
    CODEC_REPAIR64,
    CODEC_REPAIR64RAW
};

static void usage(const char *program) {
    fprintf(stderr,
            "usage:\n"
            "  %s encode [--header] <input> <output>\n"
            "  %s decode <input> <output>\n"
            "  %s encode64 [--header] <input> <output>\n"
            "  %s decode64 <input> <output>\n"
            "  %s encode64raw [--header] <input> <output>\n"
            "  %s decode64raw <input> <output>\n"
            "  %s repair <input> <output>\n"
            "  %s repair64 <input> <output>\n"
            "  %s repair64raw <input> <output>\n"
            "  %s check <input>\n"
            "  %s check64 <input>\n"
            "  %s check64raw <input>\n"
            "  %s flip <input> <output> <byte> <bit>\n"
            "  %s --version\n"
            "Use - for stdin or stdout. Bit is 0..7.\n"
            "check, check64, and check64raw verify files and write no output.\n"
            "repair, repair64, and repair64raw correct bit errors in encoded\n"
            "files and write a valid encoded copy.\n"
            "encode64raw, decode64raw, repair64raw, and check64raw use 64-bit\n"
            "codewords with no length word. decode64raw keeps the zero padding\n"
            "of the last block.\n"
            "--header adds the 6-byte ECCF mode header when encoding. Decode,\n"
            "check, and repair read a header automatically, use its mode, and\n"
            "repair keeps the header. Output is raw without --header.\n",
            program, program, program, program, program, program, program,
            program, program, program, program, program, program, program);
}

static int read_all(FILE *file, uint8_t **data, size_t *size) {
    size_t capacity = 65536;
    size_t length = 0;
    uint8_t *buffer = malloc(capacity);
    if (buffer == NULL) {
        return -1;
    }

    for (;;) {
        if (length == capacity) {
            if (capacity > SIZE_MAX / 2u) {
                free(buffer);
                return -1;
            }
            capacity *= 2u;
            uint8_t *next = realloc(buffer, capacity);
            if (next == NULL) {
                free(buffer);
                return -1;
            }
            buffer = next;
        }

        size_t got = fread(buffer + length, 1, capacity - length, file);
        length += got;
        if (got == 0) {
            if (ferror(file)) {
                free(buffer);
                return -1;
            }
            break;
        }
    }

    *data = buffer;
    *size = length;
    return 0;
}

static int write_all(FILE *file, const uint8_t *data, size_t size) {
    return fwrite(data, 1, size, file) == size ? 0 : -1;
}

static FILE *open_input(const char *path) {
    if (strcmp(path, "-") == 0) {
        return stdin;
    }
    return fopen(path, "rb");
}

static FILE *open_output(const char *path) {
    if (strcmp(path, "-") == 0) {
        return stdout;
    }
    return fopen(path, "wb");
}

static int load_file(const char *path, uint8_t **data, size_t *size) {
    FILE *file = open_input(path);
    if (file == NULL) {
        perror(path);
        return -1;
    }
    int status = read_all(file, data, size);
    if (file != stdin) {
        fclose(file);
    }
    if (status != 0) {
        fprintf(stderr, "%s: cannot read input\n", path);
    }
    return status;
}

static int save_file(const char *path, const uint8_t *data, size_t size) {
    FILE *file = open_output(path);
    if (file == NULL) {
        perror(path);
        return -1;
    }
    int status = write_all(file, data, size);
    if (status != 0) {
        fprintf(stderr, "%s: cannot write output\n", path);
    }
    if (file != stdout) {
        fclose(file);
    }
    return status;
}

static int parse_uint(const char *text, unsigned long long *value) {
    char *end = NULL;
    errno = 0;
    unsigned long long parsed = strtoull(text, &end, 10);
    if (end == text || *end != '\0' || errno == ERANGE) {
        return -1;
    }
    *value = parsed;
    return 0;
}

static uint64_t load_le64(const uint8_t *bytes) {
    uint64_t value = 0;
    for (int i = 0; i < 8; i++) {
        value |= (uint64_t)bytes[i] << (8 * i);
    }
    return value;
}

#define REPORT_LIMIT 16u

typedef struct {
    size_t index;
    int pos;
} cli_position;

typedef struct {
    cli_position items[REPORT_LIMIT];
    size_t count;
    size_t omitted;
} cli_report;

typedef struct {
    cli_report *report;
    size_t base;
} report_offset;

static void report_init(cli_report *report) {
    report->count = 0;
    report->omitted = 0;
}

static void report_add(cli_report *report, size_t index, int pos) {
    if (report->count < REPORT_LIMIT) {
        report->items[report->count].index = index;
        report->items[report->count].pos = pos;
        report->count++;
    } else {
        report->omitted++;
    }
}

static void report_cb_offset(void *context, size_t index, int pos) {
    report_offset *offset = context;
    report_add(offset->report, offset->base + index, pos);
}

static void print_positions_4(const cli_report *report) {
    for (size_t i = 0; i < report->count; i++) {
        fprintf(stderr, "%sbyte %zu %s position %d", i == 0 ? " (" : ", ",
                report->items[i].index / 2u,
                report->items[i].index % 2u == 0 ? "low" : "high",
                report->items[i].pos);
    }
    if (report->count > 0) {
        if (report->omitted > 0) {
            fprintf(stderr, ", and %zu more", report->omitted);
        }
        fprintf(stderr, ")");
    }
}

static void print_positions_64(const cli_report *report, size_t payload_blocks) {
    for (size_t i = 0; i < report->count; i++) {
        const char *prefix = i == 0 ? " (" : ", ";
        if (report->items[i].index < payload_blocks) {
            fprintf(stderr, "%sblock %zu position %d", prefix,
                    report->items[i].index, report->items[i].pos);
        } else {
            fprintf(stderr, "%slength word position %d", prefix,
                    report->items[i].pos);
        }
    }
    if (report->count > 0) {
        if (report->omitted > 0) {
            fprintf(stderr, ", and %zu more", report->omitted);
        }
        fprintf(stderr, ")");
    }
}

static void print_summary(const char *label, const ecc_decode_stats *stats,
                          const cli_report *report, int mode64,
                          size_t payload_blocks) {
    fprintf(stderr, "%s: %zu bytes, %zu corrected bit%s", label, stats->bytes,
            stats->corrected_bits,
            stats->corrected_bits == 1 ? "" : "s");
    if (stats->corrected_bits > 0) {
        if (mode64) {
            print_positions_64(report, payload_blocks);
        } else {
            print_positions_4(report);
        }
    }
    fprintf(stderr, "\n");
}

typedef struct {
    FILE *file;
    uint8_t prefix[ECC_HEADER_SIZE];
    size_t prefix_len;
    size_t prefix_pos;
} cli_input;

static size_t input_read(cli_input *input, uint8_t *buffer, size_t capacity) {
    size_t total = 0;
    while (input->prefix_pos < input->prefix_len && total < capacity) {
        buffer[total++] = input->prefix[input->prefix_pos++];
    }
    if (total < capacity) {
        total += fread(buffer + total, 1, capacity - total, input->file);
    }
    return total;
}

static int encode_stream(cli_input *input, FILE *output) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE);
    uint8_t *out_buffer = malloc(CHUNK_SIZE * 2u);
    if (in_buffer == NULL || out_buffer == NULL) {
        free(in_buffer);
        free(out_buffer);
        return STREAM_IO;
    }

    int status = STREAM_OK;
    for (;;) {
        size_t got = input_read(input, in_buffer, CHUNK_SIZE);
        if (got > 0) {
            if (ecc_encode_buffer(in_buffer, got, out_buffer) != 0 ||
                fwrite(out_buffer, 1, got * 2u, output) != got * 2u) {
                status = STREAM_IO;
                break;
            }
        }
        if (got < CHUNK_SIZE) {
            if (ferror(input->file)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    free(in_buffer);
    free(out_buffer);
    return status;
}

static int decode_stream(cli_input *input, FILE *output, ecc_decode_stats *stats,
                         size_t *bad_index, cli_report *report) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE);
    uint8_t *out_buffer = malloc(CHUNK_SIZE / 2u);
    if (in_buffer == NULL || out_buffer == NULL) {
        free(in_buffer);
        free(out_buffer);
        return STREAM_IO;
    }

    stats->bytes = 0;
    stats->corrected_bits = 0;
    stats->uncorrectable = 0;
    *bad_index = 0;
    report_init(report);

    uint8_t carry = 0;
    int have_carry = 0;
    size_t out_index = 0;
    int status = STREAM_OK;

    for (;;) {
        size_t got = input_read(input, in_buffer, CHUNK_SIZE);
        if (got > 0) {
            size_t offset = 0;

            if (have_carry) {
                uint8_t pair[2] = {carry, in_buffer[0]};
                uint8_t byte = 0;
                ecc_decode_stats chunk;
                report_offset offset_ctx = {report, out_index * 2u};
                if (ecc_decode_buffer_cb(pair, 2, &byte, NULL, &chunk,
                                         report_cb_offset, &offset_ctx) != 0) {
                    *bad_index = out_index;
                    stats->uncorrectable = 1;
                    status = STREAM_UNCORRECTABLE;
                    break;
                }
                if (output != NULL && fwrite(&byte, 1, 1, output) != 1) {
                    status = STREAM_IO;
                    break;
                }
                stats->bytes += chunk.bytes;
                stats->corrected_bits += chunk.corrected_bits;
                out_index++;
                offset = 1;
                have_carry = 0;
            }

            size_t pairs = (got - offset) / 2u;
            if (pairs > 0) {
                size_t local_bad = 0;
                ecc_decode_stats chunk;
                report_offset offset_ctx = {report, out_index * 2u};
                if (ecc_decode_buffer_cb(in_buffer + offset, pairs * 2u,
                                         out_buffer, &local_bad, &chunk,
                                         report_cb_offset, &offset_ctx) != 0) {
                    *bad_index = out_index + local_bad;
                    stats->uncorrectable = 1;
                    status = STREAM_UNCORRECTABLE;
                    break;
                }
                if (output != NULL &&
                    fwrite(out_buffer, 1, pairs, output) != pairs) {
                    status = STREAM_IO;
                    break;
                }
                stats->bytes += chunk.bytes;
                stats->corrected_bits += chunk.corrected_bits;
                out_index += pairs;
                offset += pairs * 2u;
            }

            if (offset < got) {
                carry = in_buffer[offset];
                have_carry = 1;
            }
        }

        if (got < CHUNK_SIZE) {
            if (ferror(input->file)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    free(in_buffer);
    free(out_buffer);

    if (status == STREAM_OK && have_carry) {
        return STREAM_ODD_LENGTH;
    }
    stats->bytes = out_index;
    return status;
}

static int encode64_stream(cli_input *input, FILE *output, int raw) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE);
    size_t max_blocks = CHUNK_SIZE / 8u;
    uint8_t *out_buffer = malloc(max_blocks * 9u);
    if (in_buffer == NULL || out_buffer == NULL) {
        free(in_buffer);
        free(out_buffer);
        return STREAM_IO;
    }

    uint8_t carry[8];
    size_t carry_len = 0;
    uint64_t total_size = 0;
    int status = STREAM_OK;

    for (;;) {
        size_t got = input_read(input, in_buffer, CHUNK_SIZE);
        if (got > 0) {
            if (total_size > UINT64_MAX - (uint64_t)got) {
                status = STREAM_IO;
                break;
            }
            total_size += (uint64_t)got;
            size_t offset = 0;

            if (carry_len > 0) {
                size_t need = 8u - carry_len;
                size_t take = got < need ? got : need;
                memcpy(carry + carry_len, in_buffer, take);
                carry_len += take;
                offset = take;
                if (carry_len == 8u) {
                    uint8_t codeword[ECC64_CODE_BYTES];
                    ecc64_encode(load_le64(carry), codeword);
                    if (fwrite(codeword, 1, ECC64_CODE_BYTES, output) !=
                        ECC64_CODE_BYTES) {
                        status = STREAM_IO;
                        break;
                    }
                    carry_len = 0;
                }
            }

            size_t available = got - offset;
            size_t blocks = available / 8u;
            if (blocks > 0) {
                for (size_t i = 0; i < blocks; i++) {
                    ecc64_encode(load_le64(in_buffer + offset + i * 8u),
                                 out_buffer + i * 9u);
                }
                if (fwrite(out_buffer, 1, blocks * 9u, output) !=
                    blocks * 9u) {
                    status = STREAM_IO;
                    break;
                }
                offset += blocks * 8u;
            }

            if (offset < got) {
                carry_len = got - offset;
                memcpy(carry, in_buffer + offset, carry_len);
            }
        }

        if (got < CHUNK_SIZE) {
            if (ferror(input->file)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    if (status == STREAM_OK) {
        if (carry_len > 0) {
            memset(carry + carry_len, 0, 8u - carry_len);
            uint8_t codeword[ECC64_CODE_BYTES];
            ecc64_encode(load_le64(carry), codeword);
            if (fwrite(codeword, 1, ECC64_CODE_BYTES, output) !=
                ECC64_CODE_BYTES) {
                status = STREAM_IO;
            }
        }
        if (status == STREAM_OK && !raw) {
            uint8_t codeword[ECC64_CODE_BYTES];
            ecc64_encode(total_size, codeword);
            if (fwrite(codeword, 1, ECC64_CODE_BYTES, output) !=
                ECC64_CODE_BYTES) {
                status = STREAM_IO;
            }
        }
    }

    free(in_buffer);
    free(out_buffer);
    return status;
}

static int decode64_stream(cli_input *input, FILE *output, ecc_decode_stats *stats,
                           size_t *bad_index, cli_report *report,
                           size_t *payload_blocks_out) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE + 8u);
    if (in_buffer == NULL) {
        return STREAM_IO;
    }

    stats->bytes = 0;
    stats->corrected_bits = 0;
    stats->uncorrectable = 0;
    *bad_index = 0;
    *payload_blocks_out = 0;
    report_init(report);

    uint8_t held[ECC64_CODE_BYTES];
    int have_held = 0;
    uint8_t pending[8];
    int have_pending = 0;
    size_t out_index = 0;
    size_t payload_blocks = 0;
    size_t carry_len = 0;
    int status = STREAM_OK;

    for (;;) {
        size_t got = input_read(input, in_buffer + carry_len, CHUNK_SIZE);
        size_t total = carry_len + got;
        size_t offset = 0;

        while (total - offset >= ECC64_CODE_BYTES) {
            const uint8_t *codeword = in_buffer + offset;
            offset += ECC64_CODE_BYTES;

            if (!have_held) {
                memcpy(held, codeword, ECC64_CODE_BYTES);
                have_held = 1;
                continue;
            }

            uint64_t value = 0;
            int corrected = 0;
            int pos = 0;
            if (ecc64_decode(held, &value, &corrected, &pos) != 0) {
                *bad_index = out_index + (have_pending ? 8u : 0u);
                stats->uncorrectable = 1;
                status = STREAM_UNCORRECTABLE;
                break;
            }
            if (corrected) {
                stats->corrected_bits++;
                report_add(report, payload_blocks, pos);
            }
            if (have_pending) {
                if (output != NULL && fwrite(pending, 1, 8u, output) != 8u) {
                    status = STREAM_IO;
                    break;
                }
                out_index += 8u;
            }
            for (int i = 0; i < 8; i++) {
                pending[i] = (uint8_t)(value >> (8 * i));
            }
            have_pending = 1;
            payload_blocks++;
            memcpy(held, codeword, ECC64_CODE_BYTES);
        }
        if (status != STREAM_OK) {
            break;
        }

        size_t remaining = total - offset;
        if (remaining > 0) {
            memmove(in_buffer, in_buffer + offset, remaining);
        }
        carry_len = remaining;

        if (got < CHUNK_SIZE) {
            if (ferror(input->file)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    free(in_buffer);
    if (status != STREAM_OK) {
        return status;
    }
    if (carry_len != 0 || !have_held) {
        return STREAM_BAD_FORMAT;
    }

    uint64_t length = 0;
    int corrected = 0;
    int pos = 0;
    if (ecc64_decode(held, &length, &corrected, &pos) != 0) {
        *bad_index = out_index + (have_pending ? 8u : 0u);
        stats->uncorrectable = 1;
        return STREAM_UNCORRECTABLE_LENGTH;
    }

    int bad_length = 0;
    if (payload_blocks == 0) {
        if (length != 0) {
            bad_length = 1;
        }
    } else if (payload_blocks > SIZE_MAX / 8u ||
               length > (uint64_t)payload_blocks * 8u ||
               length <= (uint64_t)(payload_blocks - 1u) * 8u) {
        bad_length = 1;
    }
    if (bad_length) {
        return STREAM_BAD_FORMAT;
    }
    if (corrected) {
        stats->corrected_bits++;
        report_add(report, payload_blocks, pos);
    }

    if (payload_blocks > 0) {
        size_t tail = (size_t)length - (payload_blocks - 1u) * 8u;
        if (!have_pending) {
            return STREAM_IO;
        }
        if (output != NULL && fwrite(pending, 1, tail, output) != tail) {
            return STREAM_IO;
        }
        out_index += tail;
    }

    *payload_blocks_out = payload_blocks;
    stats->bytes = out_index;
    return STREAM_OK;
}

static int decode64raw_stream(cli_input *input, FILE *output,
                              ecc_decode_stats *stats, size_t *bad_index,
                              cli_report *report) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE + 8u);
    if (in_buffer == NULL) {
        return STREAM_IO;
    }

    stats->bytes = 0;
    stats->corrected_bits = 0;
    stats->uncorrectable = 0;
    *bad_index = 0;
    report_init(report);

    size_t blocks = 0;
    size_t carry_len = 0;
    int status = STREAM_OK;

    for (;;) {
        size_t got = input_read(input, in_buffer + carry_len, CHUNK_SIZE);
        size_t total = carry_len + got;
        size_t offset = 0;

        while (total - offset >= ECC64_CODE_BYTES) {
            uint64_t value = 0;
            int corrected = 0;
            int pos = 0;
            if (ecc64_decode(in_buffer + offset, &value, &corrected, &pos) !=
                0) {
                *bad_index = blocks * 8u;
                stats->uncorrectable = 1;
                status = STREAM_UNCORRECTABLE;
                break;
            }
            if (corrected) {
                stats->corrected_bits++;
                report_add(report, blocks, pos);
            }
            uint8_t bytes[8];
            for (int i = 0; i < 8; i++) {
                bytes[i] = (uint8_t)(value >> (8 * i));
            }
            if (output != NULL && fwrite(bytes, 1, 8u, output) != 8u) {
                status = STREAM_IO;
                break;
            }
            blocks++;
            offset += ECC64_CODE_BYTES;
        }
        if (status != STREAM_OK) {
            break;
        }

        size_t remaining = total - offset;
        if (remaining > 0) {
            memmove(in_buffer, in_buffer + offset, remaining);
        }
        carry_len = remaining;

        if (got < CHUNK_SIZE) {
            if (ferror(input->file)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    free(in_buffer);
    if (status != STREAM_OK) {
        return status;
    }
    if (carry_len != 0) {
        return STREAM_BAD_FORMAT;
    }
    stats->bytes = blocks * 8u;
    return STREAM_OK;
}

static int scrub64raw_stream(cli_input *input, FILE *output,
                             ecc_decode_stats *stats, size_t *bad_index,
                             cli_report *report) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE + 8u);
    if (in_buffer == NULL) {
        return STREAM_IO;
    }

    stats->bytes = 0;
    stats->corrected_bits = 0;
    stats->uncorrectable = 0;
    *bad_index = 0;
    report_init(report);

    size_t blocks = 0;
    size_t carry_len = 0;
    int status = STREAM_OK;

    for (;;) {
        size_t got = input_read(input, in_buffer + carry_len, CHUNK_SIZE);
        size_t total = carry_len + got;
        size_t offset = 0;

        while (total - offset >= ECC64_CODE_BYTES) {
            uint64_t value = 0;
            int corrected = 0;
            int pos = 0;
            if (ecc64_decode(in_buffer + offset, &value, &corrected, &pos) !=
                0) {
                *bad_index = blocks * ECC64_CODE_BYTES;
                stats->uncorrectable = 1;
                status = STREAM_UNCORRECTABLE;
                break;
            }
            if (corrected) {
                stats->corrected_bits++;
                report_add(report, blocks, pos);
            }
            uint8_t fixed[ECC64_CODE_BYTES];
            ecc64_encode(value, fixed);
            if (fwrite(fixed, 1, ECC64_CODE_BYTES, output) !=
                ECC64_CODE_BYTES) {
                status = STREAM_IO;
                break;
            }
            blocks++;
            offset += ECC64_CODE_BYTES;
        }
        if (status != STREAM_OK) {
            break;
        }

        size_t remaining = total - offset;
        if (remaining > 0) {
            memmove(in_buffer, in_buffer + offset, remaining);
        }
        carry_len = remaining;

        if (got < CHUNK_SIZE) {
            if (ferror(input->file)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    free(in_buffer);
    if (status != STREAM_OK) {
        return status;
    }
    if (carry_len != 0) {
        return STREAM_BAD_FORMAT;
    }
    stats->bytes = blocks * ECC64_CODE_BYTES;
    return STREAM_OK;
}

static int scrub_stream(cli_input *input, FILE *output, ecc_decode_stats *stats,
                        size_t *bad_index, cli_report *report) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE);
    uint8_t *mid_buffer = malloc(CHUNK_SIZE / 2u);
    uint8_t *out_buffer = malloc(CHUNK_SIZE);
    if (in_buffer == NULL || mid_buffer == NULL || out_buffer == NULL) {
        free(in_buffer);
        free(mid_buffer);
        free(out_buffer);
        return STREAM_IO;
    }

    stats->bytes = 0;
    stats->corrected_bits = 0;
    stats->uncorrectable = 0;
    *bad_index = 0;
    report_init(report);

    uint8_t carry = 0;
    int have_carry = 0;
    size_t byte_index = 0;
    size_t written = 0;
    int status = STREAM_OK;

    for (;;) {
        size_t got = input_read(input, in_buffer, CHUNK_SIZE);
        if (got > 0) {
            size_t offset = 0;

            if (have_carry) {
                uint8_t pair[2] = {carry, in_buffer[0]};
                uint8_t byte = 0;
                ecc_decode_stats chunk;
                report_offset offset_ctx = {report, byte_index * 2u};
                if (ecc_decode_buffer_cb(pair, 2, &byte, NULL, &chunk,
                                         report_cb_offset, &offset_ctx) != 0) {
                    *bad_index = byte_index * 2u;
                    stats->uncorrectable = 1;
                    status = STREAM_UNCORRECTABLE;
                    break;
                }
                ecc_encode_buffer(&byte, 1, out_buffer);
                if (fwrite(out_buffer, 1, 2u, output) != 2u) {
                    status = STREAM_IO;
                    break;
                }
                stats->corrected_bits += chunk.corrected_bits;
                byte_index++;
                written += 2u;
                offset = 1;
                have_carry = 0;
            }

            size_t pairs = (got - offset) / 2u;
            if (pairs > 0) {
                size_t local_bad = 0;
                ecc_decode_stats chunk;
                report_offset offset_ctx = {report, byte_index * 2u};
                if (ecc_decode_buffer_cb(in_buffer + offset, pairs * 2u,
                                         mid_buffer, &local_bad, &chunk,
                                         report_cb_offset, &offset_ctx) != 0) {
                    *bad_index = (byte_index + local_bad) * 2u;
                    stats->uncorrectable = 1;
                    status = STREAM_UNCORRECTABLE;
                    break;
                }
                ecc_encode_buffer(mid_buffer, pairs, out_buffer);
                if (fwrite(out_buffer, 1, pairs * 2u, output) != pairs * 2u) {
                    status = STREAM_IO;
                    break;
                }
                stats->corrected_bits += chunk.corrected_bits;
                byte_index += pairs;
                written += pairs * 2u;
                offset += pairs * 2u;
            }

            if (offset < got) {
                carry = in_buffer[offset];
                have_carry = 1;
            }
        }

        if (got < CHUNK_SIZE) {
            if (ferror(input->file)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    free(in_buffer);
    free(mid_buffer);
    free(out_buffer);

    if (status == STREAM_OK && have_carry) {
        return STREAM_ODD_LENGTH;
    }
    stats->bytes = written;
    return status;
}

static int scrub64_stream(cli_input *input, FILE *output, ecc_decode_stats *stats,
                          size_t *bad_index, cli_report *report,
                          size_t *payload_blocks_out) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE + 8u);
    if (in_buffer == NULL) {
        return STREAM_IO;
    }

    stats->bytes = 0;
    stats->corrected_bits = 0;
    stats->uncorrectable = 0;
    *bad_index = 0;
    *payload_blocks_out = 0;
    report_init(report);

    uint8_t held[ECC64_CODE_BYTES];
    int have_held = 0;
    size_t payload_blocks = 0;
    size_t carry_len = 0;
    int status = STREAM_OK;

    for (;;) {
        size_t got = input_read(input, in_buffer + carry_len, CHUNK_SIZE);
        size_t total = carry_len + got;
        size_t offset = 0;

        while (total - offset >= ECC64_CODE_BYTES) {
            const uint8_t *codeword = in_buffer + offset;
            offset += ECC64_CODE_BYTES;

            if (!have_held) {
                memcpy(held, codeword, ECC64_CODE_BYTES);
                have_held = 1;
                continue;
            }

            uint64_t value = 0;
            int corrected = 0;
            int pos = 0;
            if (ecc64_decode(held, &value, &corrected, &pos) != 0) {
                *bad_index = payload_blocks * ECC64_CODE_BYTES;
                stats->uncorrectable = 1;
                status = STREAM_UNCORRECTABLE;
                break;
            }
            if (corrected) {
                stats->corrected_bits++;
                report_add(report, payload_blocks, pos);
            }
            uint8_t fixed[ECC64_CODE_BYTES];
            ecc64_encode(value, fixed);
            if (fwrite(fixed, 1, ECC64_CODE_BYTES, output) !=
                ECC64_CODE_BYTES) {
                status = STREAM_IO;
                break;
            }
            payload_blocks++;
            memcpy(held, codeword, ECC64_CODE_BYTES);
        }
        if (status != STREAM_OK) {
            break;
        }

        size_t remaining = total - offset;
        if (remaining > 0) {
            memmove(in_buffer, in_buffer + offset, remaining);
        }
        carry_len = remaining;

        if (got < CHUNK_SIZE) {
            if (ferror(input->file)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    free(in_buffer);
    if (status != STREAM_OK) {
        return status;
    }
    if (carry_len != 0 || !have_held) {
        return STREAM_BAD_FORMAT;
    }

    uint64_t length = 0;
    int corrected = 0;
    int pos = 0;
    if (ecc64_decode(held, &length, &corrected, &pos) != 0) {
        *bad_index = payload_blocks * ECC64_CODE_BYTES;
        stats->uncorrectable = 1;
        return STREAM_UNCORRECTABLE_LENGTH;
    }

    int bad_length = 0;
    if (payload_blocks == 0) {
        if (length != 0) {
            bad_length = 1;
        }
    } else if (payload_blocks > SIZE_MAX / 8u ||
               length > (uint64_t)payload_blocks * 8u ||
               length <= (uint64_t)(payload_blocks - 1u) * 8u) {
        bad_length = 1;
    }
    if (bad_length) {
        return STREAM_BAD_FORMAT;
    }
    if (corrected) {
        stats->corrected_bits++;
        report_add(report, payload_blocks, pos);
    }

    uint8_t fixed[ECC64_CODE_BYTES];
    ecc64_encode(length, fixed);
    if (fwrite(fixed, 1, ECC64_CODE_BYTES, output) != ECC64_CODE_BYTES) {
        return STREAM_IO;
    }

    *payload_blocks_out = payload_blocks;
    stats->bytes = (payload_blocks + 1u) * ECC64_CODE_BYTES;
    return STREAM_OK;
}

static char *temp_path_for(const char *path) {
    size_t length = strlen(path);
    if (length > SIZE_MAX - 5u) {
        return NULL;
    }
    char *temp = malloc(length + 5u);
    if (temp == NULL) {
        return NULL;
    }
    memcpy(temp, path, length);
    memcpy(temp + length, ".tmp", 5u);
    return temp;
}

static const char *codec_label(int mode) {
    switch (mode) {
    case CODEC_ENCODE: return "encode";
    case CODEC_DECODE: return "decode";
    case CODEC_ENCODE64: return "encode64";
    case CODEC_DECODE64: return "decode64";
    case CODEC_CHECK: return "check";
    case CODEC_CHECK64: return "check64";
    case CODEC_ENCODE64RAW: return "encode64raw";
    case CODEC_DECODE64RAW: return "decode64raw";
    case CODEC_CHECK64RAW: return "check64raw";
    case CODEC_REPAIR: return "repair";
    case CODEC_REPAIR64: return "repair64";
    case CODEC_REPAIR64RAW: return "repair64raw";
    default: return "decode";
    }
}

static int codec_action(int mode) {
    if (mode == CODEC_CHECK || mode == CODEC_CHECK64 ||
        mode == CODEC_CHECK64RAW) {
        return 1;
    }
    if (mode == CODEC_REPAIR || mode == CODEC_REPAIR64 ||
        mode == CODEC_REPAIR64RAW) {
        return 2;
    }
    return 0;
}

static int codec_for_action(int action, int header_mode) {
    if (action == 1) {
        if (header_mode == ECC_FILE_4) return CODEC_CHECK;
        if (header_mode == ECC_FILE_64) return CODEC_CHECK64;
        return CODEC_CHECK64RAW;
    }
    if (action == 2) {
        if (header_mode == ECC_FILE_4) return CODEC_REPAIR;
        if (header_mode == ECC_FILE_64) return CODEC_REPAIR64;
        return CODEC_REPAIR64RAW;
    }
    if (header_mode == ECC_FILE_4) return CODEC_DECODE;
    if (header_mode == ECC_FILE_64) return CODEC_DECODE64;
    return CODEC_DECODE64RAW;
}

static int run_codec(int mode, const char *input_path,
                     const char *output_path, int with_header) {
    FILE *input = open_input(input_path);
    if (input == NULL) {
        perror(input_path);
        return 1;
    }

    cli_input in;
    in.file = input;
    in.prefix_len = 0;
    in.prefix_pos = 0;
    uint8_t header_bytes[ECC_HEADER_SIZE];
    int header_mode = ECC_FILE_NONE;
    int encode_mode = (mode == CODEC_ENCODE || mode == CODEC_ENCODE64 ||
                       mode == CODEC_ENCODE64RAW);
    if (!encode_mode) {
        size_t got = fread(header_bytes, 1, ECC_HEADER_SIZE, input);
        if (got == ECC_HEADER_SIZE) {
            header_mode = ecc_header_read(header_bytes, got);
            if (header_mode == ECC_ERROR_BAD_HEADER_VERSION ||
                header_mode == ECC_ERROR_BAD_HEADER_MODE) {
                fprintf(stderr, "%s: %s\n", codec_label(mode),
                        header_mode == ECC_ERROR_BAD_HEADER_VERSION
                            ? "bad header version"
                            : "bad header mode");
                if (input != stdin) {
                    fclose(input);
                }
                return 1;
            }
        }
        if (header_mode > 0) {
            mode = codec_for_action(codec_action(mode), header_mode);
        } else {
            memcpy(in.prefix, header_bytes, got);
            in.prefix_len = got;
        }
    }

    const char *label = codec_label(mode);
    int verify_only = (mode == CODEC_CHECK || mode == CODEC_CHECK64 ||
                       mode == CODEC_CHECK64RAW);

    char *temp_path = NULL;
    FILE *output = NULL;
    if (verify_only) {
        output = NULL;
    } else if (strcmp(output_path, "-") == 0) {
        output = stdout;
    } else {
        temp_path = temp_path_for(output_path);
        if (temp_path == NULL) {
            fprintf(stderr, "out of memory\n");
            if (input != stdin) {
                fclose(input);
            }
            return 1;
        }
        output = fopen(temp_path, "wb");
        if (output == NULL) {
            perror(temp_path);
            free(temp_path);
            if (input != stdin) {
                fclose(input);
            }
            return 1;
        }
    }

    int status = STREAM_OK;
    size_t bad_index = 0;
    size_t payload_blocks = 0;
    ecc_decode_stats stats;
    cli_report report;

    if (output != NULL) {
        uint8_t out_header[ECC_HEADER_SIZE];
        int write_header = 0;
        if (with_header && encode_mode) {
            ecc_file_mode file_mode = ECC_FILE_4;
            if (mode == CODEC_ENCODE64) file_mode = ECC_FILE_64;
            if (mode == CODEC_ENCODE64RAW) file_mode = ECC_FILE_64RAW;
            if (ecc_header_write(out_header, file_mode) == ECC_OK) {
                write_header = 1;
            }
        } else if (header_mode > 0 && codec_action(mode) == 2) {
            memcpy(out_header, header_bytes, ECC_HEADER_SIZE);
            write_header = 1;
        }
        if (write_header && write_all(output, out_header, ECC_HEADER_SIZE) != 0) {
            fprintf(stderr, "%s: read or write failed\n", label);
            status = STREAM_IO;
        }
    }

    if (status != STREAM_OK) {
        /* The header write failed; skip the codec work. */
    } else if (mode == CODEC_ENCODE) {
        status = encode_stream(&in, output);
        if (status != STREAM_OK) {
            fprintf(stderr, "%s: read or write failed\n", label);
        }
    } else if (mode == CODEC_DECODE || mode == CODEC_CHECK) {
        status = decode_stream(&in, output, &stats, &bad_index, &report);
        if (status == STREAM_UNCORRECTABLE) {
            fprintf(stderr, "%s: uncorrectable error at output byte %zu\n",
                    label, bad_index);
        } else if (status == STREAM_ODD_LENGTH) {
            fprintf(stderr, "%s: input length must be even\n", label);
        } else if (status != STREAM_OK) {
            fprintf(stderr, "%s: %s\n", label,
                    verify_only ? "read failed" : "read or write failed");
        } else {
            print_summary(label, &stats, &report, 0, 0);
        }
    } else if (mode == CODEC_ENCODE64) {
        status = encode64_stream(&in, output, 0);
        if (status != STREAM_OK) {
            fprintf(stderr, "%s: read or write failed\n", label);
        }
    } else if (mode == CODEC_ENCODE64RAW) {
        status = encode64_stream(&in, output, 1);
        if (status != STREAM_OK) {
            fprintf(stderr, "%s: read or write failed\n", label);
        }
    } else if (mode == CODEC_REPAIR) {
        status = scrub_stream(&in, output, &stats, &bad_index, &report);
        if (status == STREAM_UNCORRECTABLE) {
            fprintf(stderr, "%s: uncorrectable error at encoded byte %zu\n",
                    label, bad_index);
        } else if (status == STREAM_ODD_LENGTH) {
            fprintf(stderr, "%s: input length must be even\n", label);
        } else if (status != STREAM_OK) {
            fprintf(stderr, "%s: read or write failed\n", label);
        } else {
            print_summary(label, &stats, &report, 0, 0);
        }
    } else if (mode == CODEC_REPAIR64) {
        status = scrub64_stream(&in, output, &stats, &bad_index, &report,
                                &payload_blocks);
        if (status == STREAM_UNCORRECTABLE) {
            fprintf(stderr, "%s: uncorrectable error at encoded byte %zu\n",
                    label, bad_index);
        } else if (status == STREAM_UNCORRECTABLE_LENGTH) {
            fprintf(stderr, "%s: uncorrectable error in length word\n",
                    label);
        } else if (status == STREAM_BAD_FORMAT) {
            fprintf(stderr, "%s: invalid 64-bit encoded stream\n", label);
        } else if (status != STREAM_OK) {
            fprintf(stderr, "%s: read or write failed\n", label);
        } else {
            print_summary(label, &stats, &report, 1, payload_blocks);
        }
    } else if (mode == CODEC_REPAIR64RAW) {
        status = scrub64raw_stream(&in, output, &stats, &bad_index,
                                   &report);
        if (status == STREAM_UNCORRECTABLE) {
            fprintf(stderr, "%s: uncorrectable error at encoded byte %zu\n",
                    label, bad_index);
        } else if (status == STREAM_BAD_FORMAT) {
            fprintf(stderr, "%s: invalid 64-bit encoded stream\n", label);
        } else if (status != STREAM_OK) {
            fprintf(stderr, "%s: read or write failed\n", label);
        } else {
            print_summary(label, &stats, &report, 1,
                          stats.bytes / ECC64_CODE_BYTES);
        }
    } else if (mode == CODEC_DECODE64RAW || mode == CODEC_CHECK64RAW) {
        status = decode64raw_stream(&in, output, &stats, &bad_index,
                                    &report);
        if (status == STREAM_UNCORRECTABLE) {
            fprintf(stderr, "%s: uncorrectable error at output byte %zu\n",
                    label, bad_index);
        } else if (status == STREAM_BAD_FORMAT) {
            fprintf(stderr, "%s: invalid 64-bit encoded stream\n", label);
        } else if (status != STREAM_OK) {
            fprintf(stderr, "%s: %s\n", label,
                    verify_only ? "read failed" : "read or write failed");
        } else {
            print_summary(label, &stats, &report, 1, stats.bytes / 8u);
        }
    } else {
        status = decode64_stream(&in, output, &stats, &bad_index, &report,
                                 &payload_blocks);
        if (status == STREAM_UNCORRECTABLE) {
            fprintf(stderr, "%s: uncorrectable error at output byte %zu\n",
                    label, bad_index);
        } else if (status == STREAM_UNCORRECTABLE_LENGTH) {
            fprintf(stderr, "%s: uncorrectable error in length word\n",
                    label);
        } else if (status == STREAM_BAD_FORMAT) {
            fprintf(stderr, "%s: invalid 64-bit encoded stream\n", label);
        } else if (status != STREAM_OK) {
            fprintf(stderr, "%s: %s\n", label,
                    verify_only ? "read failed" : "read or write failed");
        } else {
            print_summary(label, &stats, &report, 1, payload_blocks);
        }
    }

    if (input != stdin) {
        fclose(input);
    }
    if (output != NULL) {
        if (output != stdout) {
            if (fclose(output) != 0 && status == STREAM_OK) {
                fprintf(stderr, "%s: cannot close output\n", output_path);
                status = STREAM_IO;
            }
        } else if (fflush(output) != 0 && status == STREAM_OK) {
            fprintf(stderr, "stdout: cannot write output\n");
            status = STREAM_IO;
        }
    }

    if (status == STREAM_OK && temp_path != NULL) {
        if (rename(temp_path, output_path) != 0) {
            perror(output_path);
            remove(temp_path);
            status = STREAM_IO;
        }
    } else if (temp_path != NULL) {
        remove(temp_path);
    }

    free(temp_path);
    return status == STREAM_OK ? 0 : 1;
}

static int run_flip(const char *input_path, const char *output_path,
                    const char *byte_text, const char *bit_text) {
    unsigned long long byte_index = 0;
    unsigned long long bit = 0;

    if (parse_uint(byte_text, &byte_index) != 0) {
        fprintf(stderr, "flip: bad byte index\n");
        return 2;
    }
    if (parse_uint(bit_text, &bit) != 0 || bit > 7) {
        fprintf(stderr, "flip: bit must be 0..7\n");
        return 2;
    }
    if (byte_index > SIZE_MAX) {
        fprintf(stderr, "flip: byte index is too large\n");
        return 2;
    }

    uint8_t *data = NULL;
    size_t size = 0;
    if (load_file(input_path, &data, &size) != 0) {
        return 1;
    }

    if (byte_index >= size) {
        fprintf(stderr, "flip: byte index %llu is out of range (size %zu)\n",
                byte_index, size);
        free(data);
        return 2;
    }

    data[(size_t)byte_index] ^= (uint8_t)(1u << bit);
    int status = save_file(output_path, data, size);
    free(data);
    return status == 0 ? 0 : 1;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        usage(argv[0]);
        return 2;
    }

    if (strcmp(argv[1], "--version") == 0) {
        if (argc != 2) {
            usage(argv[0]);
            return 2;
        }
        printf("ecc %s\n", ECC_VERSION);
        return 0;
    }

    if (strcmp(argv[1], "flip") == 0) {
        if (argc != 6) {
            usage(argv[0]);
            return 2;
        }
        return run_flip(argv[2], argv[3], argv[4], argv[5]);
    }

    int mode = -1;
    if (strcmp(argv[1], "encode") == 0) {
        mode = CODEC_ENCODE;
    } else if (strcmp(argv[1], "decode") == 0) {
        mode = CODEC_DECODE;
    } else if (strcmp(argv[1], "encode64") == 0) {
        mode = CODEC_ENCODE64;
    } else if (strcmp(argv[1], "decode64") == 0) {
        mode = CODEC_DECODE64;
    } else if (strcmp(argv[1], "check") == 0) {
        mode = CODEC_CHECK;
    } else if (strcmp(argv[1], "check64") == 0) {
        mode = CODEC_CHECK64;
    } else if (strcmp(argv[1], "encode64raw") == 0) {
        mode = CODEC_ENCODE64RAW;
    } else if (strcmp(argv[1], "decode64raw") == 0) {
        mode = CODEC_DECODE64RAW;
    } else if (strcmp(argv[1], "check64raw") == 0) {
        mode = CODEC_CHECK64RAW;
    } else if (strcmp(argv[1], "repair") == 0) {
        mode = CODEC_REPAIR;
    } else if (strcmp(argv[1], "repair64") == 0) {
        mode = CODEC_REPAIR64;
    } else if (strcmp(argv[1], "repair64raw") == 0) {
        mode = CODEC_REPAIR64RAW;
    }
    if (mode >= 0) {
        int argi = 2;
        int with_header = 0;
        if (argi < argc && strcmp(argv[argi], "--header") == 0) {
            with_header = 1;
            argi++;
        }
        int verify_only = (mode == CODEC_CHECK || mode == CODEC_CHECK64 ||
                           mode == CODEC_CHECK64RAW);
        int wants_output = !verify_only;
        if (argc - argi != (wants_output ? 2 : 1)) {
            usage(argv[0]);
            return 2;
        }
        return run_codec(mode, argv[argi], wants_output ? argv[argi + 1] : NULL,
                         with_header);
    }

    usage(argv[0]);
    return 2;
}
