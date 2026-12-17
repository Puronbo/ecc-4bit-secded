#include "ecc.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    if (size == 0) {
        return 0;
    }
    uint8_t *encoded = malloc(size * 2u);
    if (encoded == NULL) {
        return 0;
    }
    if (ecc_encode_buffer(data, size, encoded) != 0) {
        free(encoded);
        return 0;
    }
    uint8_t *decoded = malloc(size);
    if (decoded == NULL) {
        free(encoded);
        return 0;
    }
    size_t bad_index = 0;
    if (ecc_decode_buffer(encoded, size * 2u, decoded, &bad_index) != 0) {
        /* Single-bit flips are expected to fail; ignore the result. */
    }
    free(decoded);
    free(encoded);
    return 0;
}
