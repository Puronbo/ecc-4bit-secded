# Usage Examples

## C

```c
#include "ecc.h"
#include <stdio.h>

int main(void) {
    uint8_t code = ecc_encode(0x0a);
    uint8_t data = 0;
    int corrected = 0, pos = 0;
    if (ecc_decode(code, &data, &corrected, &pos) == 0) {
        printf("data=%u corrected=%d pos=%d\n", data, corrected, pos);
    }
    return 0;
}
```

## Buffer round trip

```c
uint8_t input[] = {0x00, 0x0f, 0xa5};
uint8_t encoded[6];
uint8_t decoded[3];
ecc_encode_buffer(input, 3, encoded);
ecc_decode_buffer(encoded, 6, decoded, NULL);
```

## 64-bit mode

```c
uint8_t code[9];
ecc64_encode(0x0123456789abcdefULL, code);
uint64_t value = 0;
ecc64_decode(code, &value, NULL, NULL);
```
