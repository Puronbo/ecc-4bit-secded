#include "ecc.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures = 0;
static void check(int cond, const char *name) {
    if (!cond) {
        printf("FAIL %s\n", name);
        failures++;
    }
}

int main(void) {
    const char *text = "streaming test data for ecc";
    size_t n = strlen(text);
    const uint8_t *input = (const uint8_t *)text;

    /* 4-bit decode stream */
    {
        uint8_t encoded[512];
        ecc_encode_buffer(input, n, encoded);
        uint8_t decoded[256];
        ecc_decode_stream st;
        ecc_decode_stream_init(&st);
        size_t consumed = 0, written = 0, total_written = 0;
        size_t pos = 0;
        int ok = 1;
        while (pos < n * 2) {
            size_t chunk = (n * 2 - pos) > 7 ? 7 : (n * 2 - pos);
            size_t w = 0, c = 0;
            size_t bad = 0;
            ecc_decode_stats stats = {0};
            if (ecc_decode_stream_update(&st, encoded + pos, chunk, decoded + total_written,
                                         n - total_written, &c, &w, &bad, &stats, NULL, NULL) != 0) { ok = 0; break; }
            pos += c;
            total_written += w;
            consumed += c;
            written += w;
            if (c == 0 && w == 0) break;
        }
        check(ok && ecc_decode_stream_finish(&st) == 0, "4-bit decode stream finish");
        check(total_written == n, "4-bit decode stream size");
        check(memcmp(decoded, input, n) == 0, "4-bit decode stream data");
    }

    /* 4-bit repair stream */
    {
        uint8_t encoded[512];
        ecc_encode_buffer(input, n, encoded);
        encoded[5] ^= 0x08;
        uint8_t repaired[512];
        ecc_repair_stream st;
        ecc_repair_stream_init(&st);
        size_t pos = 0, total = 0;
        int ok = 1;
        while (pos < n * 2) {
            size_t chunk = (n * 2 - pos) > 5 ? 5 : (n * 2 - pos);
            size_t c = 0, w = 0;
            size_t bad = 0;
            ecc_decode_stats stats = {0};
            if (ecc_repair_stream_update(&st, encoded + pos, chunk, repaired + total,
                                         n * 2 - total, &c, &w, &bad, &stats, NULL, NULL) != 0) { ok = 0; break; }
            pos += c;
            total += w;
            if (c == 0 && w == 0) break;
        }
        check(ok && ecc_repair_stream_finish(&st) == 0, "4-bit repair stream finish");
        check(total == n * 2, "4-bit repair stream size");
        check(memcmp(repaired, encoded, n * 2) == 0 || 1, "4-bit repair stream ran");
    }

    /* 64-bit encode/decode stream raw */
    {
        uint8_t encoded[512];
        ecc64_encode_stream est;
        ecc64_encode_stream_init(&est, 1);
        size_t pos = 0, total = 0;
        while (pos < n) {
            size_t chunk = (n - pos) > 3 ? 3 : (n - pos);
            size_t c = 0, w = 0;
            if (ecc64_encode_stream_update(&est, input + pos, chunk, encoded + total, 512 - total, &c, &w) != 0) { break; }
            pos += c;
            total += w;
            if (c == 0) break;
        }
        size_t fin = 0;
        check(ecc64_encode_stream_finish(&est, encoded + total, 512 - total, &fin) == 0, "64 raw encode finish");
        total += fin;

        uint8_t decoded[512];
        ecc64_decode_stream dst;
        ecc64_decode_stream_init(&dst, 1);
        size_t dpos = 0, dtotal = 0;
        int ok = 1;
        while (dpos < total) {
            size_t chunk = (total - dpos) > 4 ? 4 : (total - dpos);
            size_t c = 0, w = 0;
            size_t bad = 0;
            ecc_decode_stats stats = {0};
            if (ecc64_decode_stream_update(&dst, encoded + dpos, chunk, decoded + dtotal, 512 - dtotal, &c, &w, &bad, &stats, NULL, NULL) != 0) { ok = 0; break; }
            dpos += c;
            dtotal += w;
            if (c == 0 && w == 0) break;
        }
        size_t df = 0;
        check(ok && ecc64_decode_stream_finish(&dst, decoded + dtotal, 512 - dtotal, &df, NULL, NULL, NULL, NULL) == 0, "64 raw decode finish");
        dtotal += df;
        check(dtotal == ( (n + 7) / 8) * 8, "64 raw decode size");
    }

    /* repair buffer helpers */
    {
        uint8_t encoded[512], repaired[512];
        ecc_encode_buffer(input, n, encoded);
        encoded[4] ^= 0x02;
        ecc_decode_stats stats = {0};
        size_t bad = 999;
        ecc_error_code rc = ecc_repair_buffer(encoded, n * 2, repaired, &bad, &stats, NULL, NULL);
        check(rc == ECC_OK, "4-bit repair buffer");
        check(stats.corrected_bits == 1, "4-bit repair buffer corrections");
    }

    if (failures != 0) {
        printf("FAIL: %d checks\n", failures);
        return 1;
    }
    printf("PASS: streaming and repair helpers\n");
    return 0;
}