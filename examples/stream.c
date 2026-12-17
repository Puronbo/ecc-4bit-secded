#include "ecc.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    const char *text = "example";
    size_t n = strlen(text);
    const uint8_t *input = (const uint8_t *)text;

    uint8_t encoded[128];
    ecc_encode_buffer(input, n, encoded);

    uint8_t decoded[128];
    ecc_decode_stream stream;
    ecc_decode_stream_init(&stream);
    size_t pos = 0, total = 0;
    while (pos < n * 2) {
        size_t chunk = (n * 2 - pos) > 4 ? 4 : (n * 2 - pos);
        size_t c = 0, w = 0;
        if (ecc_decode_stream_update(&stream, encoded + pos, chunk, decoded + total,
                                     n - total, &c, &w, NULL, NULL, NULL, NULL) != 0) {
            return 1;
        }
        pos += c;
        total += w;
        if (c == 0 && w == 0) break;
    }
    if (ecc_decode_stream_finish(&stream) != 0) return 1;
    fwrite(decoded, 1, total, stdout);
    fputc('\n', stdout);
    return 0;
}
