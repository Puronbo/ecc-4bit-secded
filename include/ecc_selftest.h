#ifndef ECC_SELFTEST_H
#define ECC_SELFTEST_H

#include "ecc.h"

/* Returns 0 if all built-in checks pass, nonzero otherwise. */
int ecc_self_test(void);

#endif
