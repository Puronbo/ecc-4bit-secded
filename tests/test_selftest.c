#include "ecc_selftest.h"

#include <stdio.h>

int main(void) {
    if (ecc_self_test() != 0) {
        printf("FAIL self-test\n");
        return 1;
    }
    printf("PASS self-test\n");
    return 0;
}
