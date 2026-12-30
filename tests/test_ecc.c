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

typedef struct {
    size_t indices[8];
    int positions[8];
    size_t count;
} event_log;

static void log_event(void *context, size_t index, int pos) {
    event_log *log = context;
    if (log->count < 8) {
        log->indices[log->count] = index;
        log->positions[log->count] = pos;
    }
    log->count++;
}

static int has_event(const event_log *log, size_t index, int pos) {
    size_t count = log->count < 8 ? log->count : 8;
    for (size_t i = 0; i < count; i++) {
        if (log->indices[i] == index && log->positions[i] == pos) {
            return 1;
        }
    }
    return 0;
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

    {
        /* Buffer test vector from SPEC.md. */
        static const uint8_t input[] = {0x00, 0x0f, 0xa5, 0x5a, 0xff, 0x12};
        static const uint8_t expected[] = {0x00, 0x00, 0xff, 0x00, 0x2d, 0xd2,
                                           0xd2, 0x2d, 0xff, 0xff, 0x99, 0x87};
        uint8_t encoded[sizeof(expected)];
        uint8_t decoded[sizeof(input)];
        ecc_decode_stats stats;
        event_log log = {.count = 0};

        check(ecc_encode_buffer(input, sizeof(input), encoded) == 0,
              "4-bit buffer vector encode");
        check(memcmp(encoded, expected, sizeof(expected)) == 0,
              "4-bit buffer vector");
        encoded[2] ^= 0x08;
        check(ecc_decode_buffer_cb(encoded, sizeof(encoded), decoded, NULL,
                                   &stats, log_event, &log) == 0,
              "4-bit buffer vector decode");
        check(memcmp(decoded, input, sizeof(input)) == 0,
              "4-bit buffer vector data");
        check(stats.corrected_bits == 1 && log.count == 1 &&
                  has_event(&log, 2, 4),
              "4-bit buffer vector correction");
    }

    /* ---- 64-bit mode ---- */
    static const struct {
        uint64_t data;
        uint8_t code[ECC64_CODE_BYTES];
    } vectors64[] = {
        {0x0000000000000000ULL, {0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                                  0x00, 0x00}},
        {0x0000000000000001ULL, {0x07, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                                  0x00, 0x80}},
        {0x0000000000000005ULL, {0x2d, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                                  0x00, 0x00}},
        {0x0123456789abcdefULL, {0xfc, 0xde, 0x79, 0x35, 0xe2, 0x59, 0xd1,
                                  0x48, 0x80}},
        {0xaaaaaaaaaaaaaaaaULL, {0xd2, 0x2a, 0x55, 0xd5, 0xaa, 0xaa, 0xaa,
                                  0x2a, 0xd5}},
        {0xffffffffffffffffULL, {0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
                                  0xff, 0xff}},
    };

    for (size_t i = 0; i < sizeof(vectors64) / sizeof(vectors64[0]); i++) {
        uint64_t value = vectors64[i].data;
        uint8_t code[ECC64_CODE_BYTES];
        ecc64_encode(value, code);
        check(memcmp(code, vectors64[i].code, ECC64_CODE_BYTES) == 0,
              "known 64-bit codeword");

        uint64_t data = 0;
        int corrected = -1;
        int pos = -1;
        check(ecc64_decode(code, &data, &corrected, &pos) == 0,
              "64-bit clean decode");
        check(data == value, "64-bit clean data");
        check(corrected == 0, "64-bit clean corrected");
        check(pos == 0, "64-bit clean position");

        for (int bit = 0; bit < ECC64_CODE_BITS; bit++) {
            uint8_t bad[ECC64_CODE_BYTES];
            memcpy(bad, code, ECC64_CODE_BYTES);
            bad[bit / 8] ^= (uint8_t)(1u << (bit % 8));
            data = 0;
            corrected = -1;
            pos = -1;
            check(ecc64_decode(bad, &data, &corrected, &pos) == 0,
                  "64-bit single decode");
            check(data == value, "64-bit single data");
            check(corrected == 1, "64-bit single corrected");
            check(pos == bit + 1, "64-bit single position");
        }

        for (int first = 0; first < ECC64_CODE_BITS; first++) {
            for (int second = first + 1; second < ECC64_CODE_BITS; second++) {
                uint8_t bad[ECC64_CODE_BYTES];
                memcpy(bad, code, ECC64_CODE_BYTES);
                bad[first / 8] ^= (uint8_t)(1u << (first % 8));
                bad[second / 8] ^= (uint8_t)(1u << (second % 8));
                check(ecc64_decode(bad, NULL, NULL, NULL) == -1,
                      "64-bit double rejected");
            }
        }
    }

    {
        uint8_t payload[37];
        for (size_t i = 0; i < sizeof(payload); i++) {
            payload[i] = (uint8_t)(0x31u * i + 7u);
        }

        for (size_t length = 0; length <= sizeof(payload); length++) {
            uint8_t encoded[(sizeof(payload) + 7u) / 8u * 9u + 9u];
            uint8_t decoded[sizeof(payload)];
            size_t written = 999;
            size_t bad_index = 999;
            size_t expected = ((length + 7u) / 8u + 1u) * 9u;
            size_t encoded_size = ecc64_encoded_size(length);

            check(encoded_size == expected, "64-bit encoded size");
            check(ecc64_decoded_capacity(encoded_size) ==
                      (length + 7u) / 8u * 8u,
                  "64-bit capacity");
            check(ecc64_encode_buffer(length == 0 ? NULL : payload, length,
                                      encoded) == 0,
                  "64-bit buffer encode");

            ecc_decode_stats stats;
            check(ecc64_decode_buffer_stats(encoded, encoded_size, decoded,
                                            &written, &bad_index,
                                            &stats) == 0,
                  "64-bit buffer decode");
            check(written == length, "64-bit written");
            check(stats.bytes == length, "64-bit stats bytes");
            check(stats.corrected_bits == 0, "64-bit stats corrected");
            check(stats.uncorrectable == 0, "64-bit stats clean");
            check(bad_index == 0, "64-bit bad index reset");
            check(length == 0 ||
                      memcmp(payload, decoded, length) == 0,
                  "64-bit buffer round trip");
        }
    }

    {
        const uint8_t payload[37] = {0};
        uint8_t encoded[(sizeof(payload) + 7u) / 8u * 9u + 9u];
        uint8_t decoded[sizeof(payload)];
        size_t written = 0;
        size_t bad_index = 0;
        size_t encoded_size = ecc64_encoded_size(sizeof(payload));
        ecc_decode_stats stats;

        check(ecc64_encode_buffer(payload, sizeof(payload), encoded) == 0,
              "64-bit corrupt encode");
        check(ecc64_decode_buffer(encoded, encoded_size, decoded, &written,
                                  &bad_index) == 0,
              "64-bit corrupt clean decode");

        encoded[2u * 9u + 3u] ^= 0x08;
        check(ecc64_decode_buffer_stats(encoded, encoded_size, decoded,
                                        &written, &bad_index, &stats) == 0,
              "64-bit payload single decode");
        check(written == sizeof(payload), "64-bit payload single written");
        check(memcmp(payload, decoded, sizeof(payload)) == 0,
              "64-bit payload single data");
        check(stats.corrected_bits == 1, "64-bit payload single corrected");
        encoded[2u * 9u + 3u] ^= 0x08;

        encoded[2u * 9u + 3u] ^= 0x18;
        bad_index = 999;
        check(ecc64_decode_buffer_stats(encoded, encoded_size, decoded,
                                        &written, &bad_index, &stats) == -1,
              "64-bit payload double rejected");
        check(bad_index == 16, "64-bit payload double index");
        check(stats.uncorrectable == 1, "64-bit payload double stats");
        encoded[2u * 9u + 3u] ^= 0x18;

        size_t trailer = encoded_size - ECC64_CODE_BYTES;
        encoded[trailer] ^= 0x01;
        check(ecc64_decode_buffer_stats(encoded, encoded_size, decoded,
                                        &written, &bad_index, &stats) == 0,
              "64-bit trailer single decode");
        check(written == sizeof(payload), "64-bit trailer single written");
        check(memcmp(payload, decoded, sizeof(payload)) == 0,
              "64-bit trailer single data");
        check(stats.corrected_bits == 1, "64-bit trailer single corrected");
        encoded[trailer] ^= 0x01;

        encoded[trailer] ^= 0x03;
        bad_index = 999;
        check(ecc64_decode_buffer_stats(encoded, encoded_size, decoded,
                                        &written, &bad_index, &stats) == -1,
              "64-bit trailer double rejected");
        check(bad_index == 40, "64-bit trailer double index");
        check(stats.uncorrectable == 1, "64-bit trailer double stats");
        encoded[trailer] ^= 0x03;
    }

    {
        uint8_t block[9] = {0};
        uint8_t supported[9];
        uint8_t decoded[8];
        size_t written = 0;
        size_t bad_index = 0;
        uint8_t length_word[ECC64_CODE_BYTES];

        ecc64_encode(0, supported);
        check(ecc64_encode_buffer(NULL, 0, block) == 0,
              "64-bit empty encode");
        check(memcmp(block, supported, ECC64_CODE_BYTES) == 0,
              "64-bit empty codeword");
        check(ecc64_encoded_size(0) == ECC64_CODE_BYTES,
              "64-bit empty size");
        check(ecc64_encode_buffer(NULL, 1, block) == -1,
              "64-bit null input rejected");
        check(ecc64_encode_buffer(block, 1, NULL) == -1,
              "64-bit null output rejected");
        check(ecc64_decode_buffer(NULL, 9, decoded, &written, NULL) == -1,
              "64-bit null decode input rejected");
        check(ecc64_decode_buffer(block, 9, NULL, &written, NULL) == -1,
              "64-bit null decode output rejected");
        check(ecc64_decode_buffer(block, 0, decoded, &written, NULL) == -1,
              "64-bit zero input rejected");
        check(ecc64_decode_buffer(block, 8, decoded, &written, NULL) == -1,
              "64-bit bad input length rejected");
        check(ecc64_decode_buffer(block, 10, decoded, &written, NULL) == -1,
              "64-bit non-multiple rejected");
        check(ecc64_encoded_size(SIZE_MAX) == 0, "64-bit size overflow");
        check(ecc64_encoded_size(SIZE_MAX - 6u) == 0,
              "64-bit size overflow near max");
        check(ecc64_decoded_capacity(0) == 0, "64-bit capacity zero");
        check(ecc64_decoded_capacity(10) == 0, "64-bit capacity bad");
        check(ecc64_decoded_capacity(9) == 0, "64-bit capacity empty");
        check(ecc64_decoded_capacity(18) == 8, "64-bit capacity one block");

        uint8_t payload8[8] = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08};
        uint8_t encoded18[18];
        check(ecc64_encode_buffer(payload8, 8, encoded18) == 0,
              "64-bit one block encode");

        ecc64_encode(9, length_word);
        memcpy(encoded18 + 9, length_word, ECC64_CODE_BYTES);
        check(ecc64_decode_buffer(encoded18, 18, decoded, &written, NULL) == -1,
              "64-bit length too large rejected");

        ecc64_encode(0, length_word);
        memcpy(encoded18 + 9, length_word, ECC64_CODE_BYTES);
        check(ecc64_decode_buffer(encoded18, 18, decoded, &written, NULL) == -1,
              "64-bit length zero with block rejected");

        memset(encoded18, 0, sizeof(encoded18));
        ecc64_encode(5, length_word);
        memcpy(encoded18, length_word, ECC64_CODE_BYTES);
        check(ecc64_decode_buffer(encoded18, 9, decoded, &written, NULL) == -1,
              "64-bit length without blocks rejected");

        bad_index = 999;
        ecc64_encode(0, encoded18);
        check(ecc64_decode_buffer(encoded18, 9, decoded, &written,
                                  &bad_index) == 0,
              "64-bit length-only buffer decode");
        check(written == 0, "64-bit length-only written");
        check(bad_index == 0, "64-bit length-only bad index");
    }

    {
        const uint8_t payload[] = {0x00, 0x0f, 0xa5, 0x5a, 0xff, 0x12};
        uint8_t encoded[sizeof(payload) * 2u];
        uint8_t decoded[sizeof(payload)];
        ecc_decode_stats stats;
        event_log log = {.count = 0};

        check(ecc_encode_buffer(payload, sizeof(payload), encoded) == 0,
              "callback encode");
        encoded[2] ^= 0x08;
        check(ecc_decode_buffer_cb(encoded, sizeof(encoded), decoded, NULL,
                                   &stats, log_event, &log) == 0,
              "4-bit callback decode");
        check(log.count == 1, "4-bit callback count");
        check(has_event(&log, 2, 4), "4-bit callback position");
        check(stats.corrected_bits == 1, "4-bit callback stats");
        check(memcmp(payload, decoded, sizeof(payload)) == 0,
              "4-bit callback data");
    }

    {
        const uint8_t payload[37] = {0};
        uint8_t encoded[(sizeof(payload) + 7u) / 8u * 9u + 9u];
        uint8_t decoded[sizeof(payload)];
        size_t written = 0;
        size_t encoded_size = ecc64_encoded_size(sizeof(payload));
        ecc_decode_stats stats;
        event_log log = {.count = 0};

        check(ecc64_encode_buffer(payload, sizeof(payload), encoded) == 0,
              "64-bit callback encode");
        encoded[2u * 9u + 3u] ^= 0x08;
        encoded[encoded_size - ECC64_CODE_BYTES] ^= 0x01;
        check(ecc64_decode_buffer_cb(encoded, encoded_size, decoded, &written,
                                     NULL, &stats, log_event, &log) == 0,
              "64-bit callback decode");
        check(written == sizeof(payload), "64-bit callback written");
        check(log.count == 2, "64-bit callback count");
        check(has_event(&log, 2, 28), "64-bit callback block");
        check(has_event(&log, 5, 1), "64-bit callback length word");
        check(stats.corrected_bits == 2, "64-bit callback stats");
        check(memcmp(payload, decoded, sizeof(payload)) == 0,
              "64-bit callback data");
    }

    {
        const uint8_t payload[] = {0x00, 0x0f, 0xa5, 0x5a, 0xff, 0x12,
                                   0x34, 0x56, 0x78};
        uint8_t encoded[64];
        uint8_t decoded[64];
        size_t written = 0;
        size_t bad_index = 0;
        ecc_decode_stats stats;

        for (size_t length = 0; length <= sizeof(payload); length++) {
            size_t blocks = (length + 7u) / 8u;
            size_t expected = blocks * 9u;
            size_t encoded_size = ecc64_raw_encoded_size(length);

            check(encoded_size == expected, "64-bit raw encoded size");
            check(ecc64_raw_decoded_capacity(encoded_size) == blocks * 8u,
                  "64-bit raw capacity");
            check(ecc64_encode_buffer_raw(length == 0 ? NULL : payload,
                                          length, encoded) == 0,
                  "64-bit raw encode");
            check(ecc64_decode_buffer_raw(encoded, encoded_size, decoded,
                                          &written, &bad_index) == 0,
                  "64-bit raw decode");
            check(written == blocks * 8u, "64-bit raw written");
            check(bad_index == 0, "64-bit raw bad index reset");
            if (length > 0) {
                check(memcmp(payload, decoded, length) == 0,
                      "64-bit raw round trip");
            }
            for (size_t i = length; i < blocks * 8u; i++) {
                check(decoded[i] == 0, "64-bit raw zero padding");
            }
        }

        check(ecc64_raw_encoded_size(0) == 0, "64-bit raw empty size");
        check(ecc64_raw_encoded_size(8) == 9, "64-bit raw one block size");
        check(ecc64_raw_encoded_size(9) == 18, "64-bit raw two block size");
        check(ecc64_raw_decoded_capacity(0) == 0,
              "64-bit raw capacity empty");
        check(ecc64_raw_decoded_capacity(10) == 0,
              "64-bit raw capacity bad");
        check(ecc64_raw_decoded_capacity(9) == 8,
              "64-bit raw capacity one");
        check(ecc64_raw_decoded_capacity(18) == 16,
              "64-bit raw capacity two");
        check(ecc64_raw_encoded_size(SIZE_MAX) == 0,
              "64-bit raw size overflow");
        check(ecc64_encode_buffer_raw(NULL, 1, encoded) == -1,
              "64-bit raw null input rejected");
        check(ecc64_encode_buffer_raw(encoded, 1, NULL) == -1,
              "64-bit raw null output rejected");
        check(ecc64_decode_buffer_raw(NULL, 9, decoded, &written, NULL) == -1,
              "64-bit raw null decode input rejected");
        check(ecc64_decode_buffer_raw(encoded, 9, NULL, &written, NULL) == -1,
              "64-bit raw null decode output rejected");
        check(ecc64_decode_buffer_raw(encoded, 8, decoded, &written, NULL) ==
                  -1,
              "64-bit raw bad input length rejected");
        check(ecc64_decode_buffer_raw(encoded, 10, decoded, &written, NULL) ==
                  -1,
              "64-bit raw non-multiple rejected");
        check(ecc64_decode_buffer_raw(NULL, 0, decoded, &written,
                                      &bad_index) == 0,
              "64-bit raw empty decode");
        check(written == 0, "64-bit raw empty written");

        check(ecc64_encode_buffer_raw(payload, sizeof(payload), encoded) == 0,
              "64-bit raw corrupt encode");
        check(ecc64_raw_encoded_size(sizeof(payload)) == 18,
              "64-bit raw corrupt size");
        encoded[9 + 4] ^= 0x10;
        check(ecc64_decode_buffer_raw_stats(encoded, 18, decoded, &written,
                                            &bad_index, &stats) == 0,
              "64-bit raw single decode");
        check(written == 16, "64-bit raw single written");
        check(memcmp(payload, decoded, sizeof(payload)) == 0,
              "64-bit raw single data");
        check(stats.bytes == 16, "64-bit raw single stats bytes");
        check(stats.corrected_bits == 1, "64-bit raw single corrected");
        check(stats.uncorrectable == 0, "64-bit raw single clean");
        encoded[9 + 4] ^= 0x10;

        encoded[9 + 4] ^= 0x30;
        bad_index = 999;
        check(ecc64_decode_buffer_raw_stats(encoded, 18, decoded, &written,
                                            &bad_index, &stats) == -1,
              "64-bit raw double rejected");
        check(bad_index == 8, "64-bit raw double index");
        check(stats.uncorrectable == 1, "64-bit raw double stats");
        encoded[9 + 4] ^= 0x30;
    }

    {
        const uint8_t payload[9] = {0};
        uint8_t encoded[18];
        uint8_t decoded[16];
        size_t written = 0;
        ecc_decode_stats stats;
        event_log log = {.count = 0};

        check(ecc64_encode_buffer_raw(payload, sizeof(payload), encoded) == 0,
              "64-bit raw callback encode");
        encoded[9] ^= 0x01;
        check(ecc64_decode_buffer_raw_cb(encoded, 18, decoded, &written, NULL,
                                         &stats, log_event, &log) == 0,
              "64-bit raw callback decode");
        check(written == 16, "64-bit raw callback written");
        check(log.count == 1, "64-bit raw callback count");
        check(has_event(&log, 1, 1), "64-bit raw callback position");
        check(stats.corrected_bits == 1, "64-bit raw callback stats");
        check(memcmp(payload, decoded, sizeof(payload)) == 0,
              "64-bit raw callback data");
    }

    {
        /* Buffer and raw test vectors from SPEC.md ("hello"). */
        static const uint8_t input[] = {0x68, 0x65, 0x6c, 0x6c, 0x6f};
        static const uint8_t expected[] = {
            0xc2, 0x56, 0x8c, 0x0d, 0xdb, 0x1b, 0x00, 0x00, 0x80,
            0x2d, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00};
        uint8_t encoded[sizeof(expected)];
        uint8_t decoded[8];
        size_t written = 0;
        ecc_decode_stats stats;

        check(ecc64_encode_buffer(input, sizeof(input), encoded) == 0,
              "64-bit buffer vector encode");
        check(memcmp(encoded, expected, sizeof(expected)) == 0,
              "64-bit buffer vector");
        encoded[0] ^= 0x10;
        check(ecc64_decode_buffer_stats(encoded, sizeof(encoded), decoded,
                                        &written, NULL, &stats) == 0,
              "64-bit buffer vector decode");
        check(written == sizeof(input) &&
                  memcmp(decoded, input, sizeof(input)) == 0,
              "64-bit buffer vector data");
        check(stats.corrected_bits == 1 && stats.bytes == sizeof(input),
              "64-bit buffer vector correction");
        encoded[0] ^= 0x10;
        encoded[0] ^= 0x11;
        check(ecc64_decode_buffer(encoded, sizeof(encoded), decoded, &written,
                                  NULL) == -1,
              "64-bit buffer vector double rejected");
        encoded[0] ^= 0x11;

        check(ecc64_encode_buffer_raw(input, sizeof(input), encoded) == 0,
              "64-bit raw vector encode");
        check(memcmp(encoded, expected, ECC64_CODE_BYTES) == 0,
              "64-bit raw vector");
        encoded[0] ^= 0x10;
        check(ecc64_decode_buffer_raw_stats(encoded, ECC64_CODE_BYTES,
                                            decoded, &written, NULL,
                                            &stats) == 0,
              "64-bit raw vector decode");
        check(written == 8,
              "64-bit raw vector written");
        check(memcmp(decoded, input, sizeof(input)) == 0,
              "64-bit raw vector data");
        check(decoded[5] == 0 && decoded[6] == 0 && decoded[7] == 0,
              "64-bit raw vector padding");
        check(stats.corrected_bits == 1, "64-bit raw vector correction");
        encoded[0] ^= 0x10;
        encoded[0] ^= 0x11;
        check(ecc64_decode_buffer_raw(encoded, ECC64_CODE_BYTES, decoded,
                                      &written, NULL) == -1,
              "64-bit raw vector double rejected");
        encoded[0] ^= 0x11;
    }

    /* File header helpers. */
    {
        uint8_t header[ECC_HEADER_SIZE];
        check(ecc_header_write(header, ECC_FILE_4) == ECC_OK,
              "header write 4-bit");
        check(header[0] == 0x45 && header[1] == 0x43 && header[2] == 0x43 &&
              header[3] == 0x46 && header[4] == 0x02 && header[5] == 0x34,
              "header bytes 4-bit");
        check(ecc_header_write(header, ECC_FILE_64) == ECC_OK &&
              header[5] == 0x36, "header bytes 64-bit");
        check(ecc_header_write(header, ECC_FILE_64RAW) == ECC_OK &&
              header[5] == 0x52, "header bytes 64-bit raw");
        check(ecc_header_write(header, ECC_FILE_NONE) ==
              ECC_ERROR_BAD_ARGUMENT, "header write rejects no mode");
        check(ecc_header_read(header, ECC_HEADER_SIZE) == ECC_FILE_64RAW,
              "header read 64-bit raw");
        header[5] = 0x39;
        check(ecc_header_read(header, ECC_HEADER_SIZE) ==
              ECC_ERROR_BAD_HEADER_MODE, "header read bad mode");
        header[5] = 0x34;
        header[4] = 0x03;
        check(ecc_header_read(header, ECC_HEADER_SIZE) ==
              ECC_ERROR_BAD_HEADER_VERSION, "header read bad version");
        header[0] = 0x00;
        check(ecc_header_read(header, ECC_HEADER_SIZE) == ECC_FILE_NONE,
              "header read no magic");
        check(ecc_header_read(header, 3) == ECC_FILE_NONE,
              "header read short input");
    }

    if (failures != 0) {
        printf("FAIL: %d checks\n", failures);
        return 1;
    }
    printf("PASS: known vectors, all single-bit errors, all double-bit errors, "
           "64-bit mode, raw mode, buffers, stats, invalid arguments, header\n");
    return 0;
}
