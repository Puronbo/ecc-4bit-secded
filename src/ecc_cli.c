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
    STREAM_IO = -3
};

static void usage(const char *program) {
    fprintf(stderr,
            "usage:\n"
            "  %s encode <input> <output>\n"
            "  %s decode <input> <output>\n"
            "  %s flip <input> <output> <byte> <bit>\n"
            "Use - for stdin or stdout. Bit is 0..7.\n",
            program, program, program);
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

static int encode_stream(FILE *input, FILE *output) {
    uint8_t *in_buffer = malloc(CHUNK_SIZE);
    uint8_t *out_buffer = malloc(CHUNK_SIZE * 2u);
    if (in_buffer == NULL || out_buffer == NULL) {
        free(in_buffer);
        free(out_buffer);
        return STREAM_IO;
    }

    int status = STREAM_OK;
    for (;;) {
        size_t got = fread(in_buffer, 1, CHUNK_SIZE, input);
        if (got > 0) {
            if (ecc_encode_buffer(in_buffer, got, out_buffer) != 0 ||
                fwrite(out_buffer, 1, got * 2u, output) != got * 2u) {
                status = STREAM_IO;
                break;
            }
        }
        if (got < CHUNK_SIZE) {
            if (ferror(input)) {
                status = STREAM_IO;
            }
            break;
        }
    }

    free(in_buffer);
    free(out_buffer);
    return status;
}

static int decode_stream(FILE *input, FILE *output, ecc_decode_stats *stats,
                         size_t *bad_index) {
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

    uint8_t carry = 0;
    int have_carry = 0;
    size_t out_index = 0;
    int status = STREAM_OK;

    for (;;) {
        size_t got = fread(in_buffer, 1, CHUNK_SIZE, input);
        if (got > 0) {
            size_t offset = 0;

            if (have_carry) {
                uint8_t pair[2] = {carry, in_buffer[0]};
                uint8_t byte = 0;
                ecc_decode_stats chunk;
                if (ecc_decode_buffer_stats(pair, 2, &byte, NULL, &chunk) != 0) {
                    *bad_index = out_index;
                    stats->uncorrectable = 1;
                    status = STREAM_UNCORRECTABLE;
                    break;
                }
                if (fwrite(&byte, 1, 1, output) != 1) {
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
                if (ecc_decode_buffer_stats(in_buffer + offset, pairs * 2u,
                                            out_buffer, &local_bad,
                                            &chunk) != 0) {
                    *bad_index = out_index + local_bad;
                    stats->uncorrectable = 1;
                    status = STREAM_UNCORRECTABLE;
                    break;
                }
                if (fwrite(out_buffer, 1, pairs, output) != pairs) {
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
            if (ferror(input)) {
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

static int run_codec(int encode, const char *input_path,
                     const char *output_path) {
    FILE *input = open_input(input_path);
    if (input == NULL) {
        perror(input_path);
        return 1;
    }

    char *temp_path = NULL;
    FILE *output = NULL;
    if (strcmp(output_path, "-") == 0) {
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
    ecc_decode_stats stats;
    if (encode) {
        status = encode_stream(input, output);
        if (status != STREAM_OK) {
            fprintf(stderr, "encode: read or write failed\n");
        }
    } else {
        status = decode_stream(input, output, &stats, &bad_index);
        if (status == STREAM_UNCORRECTABLE) {
            fprintf(stderr, "decode: uncorrectable error at output byte %zu\n",
                    bad_index);
        } else if (status == STREAM_ODD_LENGTH) {
            fprintf(stderr, "decode: input length must be even\n");
        } else if (status != STREAM_OK) {
            fprintf(stderr, "decode: read or write failed\n");
        } else {
            fprintf(stderr, "decode: %zu bytes, %zu corrected bit%s\n",
                    stats.bytes, stats.corrected_bits,
                    stats.corrected_bits == 1 ? "" : "s");
        }
    }

    if (input != stdin) {
        fclose(input);
    }
    if (output != stdout) {
        if (fclose(output) != 0 && status == STREAM_OK) {
            fprintf(stderr, "%s: cannot close output\n", output_path);
            status = STREAM_IO;
        }
    } else if (fflush(output) != 0 && status == STREAM_OK) {
        fprintf(stderr, "stdout: cannot write output\n");
        status = STREAM_IO;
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

    if (strcmp(argv[1], "flip") == 0) {
        if (argc != 6) {
            usage(argv[0]);
            return 2;
        }
        return run_flip(argv[2], argv[3], argv[4], argv[5]);
    }

    if (strcmp(argv[1], "encode") == 0 || strcmp(argv[1], "decode") == 0) {
        if (argc != 4) {
            usage(argv[0]);
            return 2;
        }
        return run_codec(strcmp(argv[1], "encode") == 0, argv[2], argv[3]);
    }

    usage(argv[0]);
    return 2;
}
