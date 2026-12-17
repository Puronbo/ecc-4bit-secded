#!/usr/bin/env python3
"""Generate the 4-bit ECC tables used by src/ecc.c."""

import itertools


def encode_nibble(value):
    # SECDED(8,4): even parity over the data bits, plus an overall parity.
    bits = [(value >> i) & 1 for i in range(4)]
    p0 = bits[0] ^ bits[1] ^ bits[2]
    p1 = bits[0] ^ bits[1] ^ bits[3]
    p2 = bits[0] ^ bits[2] ^ bits[3]
    p3 = bits[1] ^ bits[2] ^ bits[3]
    overall = bits[0] ^ bits[1] ^ bits[2] ^ bits[3] ^ p0 ^ p1 ^ p2 ^ p3
    code = 0
    code |= bits[0] << 0
    code |= bits[1] << 1
    code |= bits[2] << 2
    code |= bits[3] << 3
    code |= p0 << 4
    code |= p1 << 5
    code |= p2 << 6
    code |= overall << 7
    return code


def main():
    table = [encode_nibble(v) for v in range(16)]
    print("static const uint8_t ecc_encode_table[16] = {")
    for row in range(0, 16, 8):
        print("    " + ", ".join("0x%02x" % table[v] for v in range(row, row + 8)) + ",")
    print("};")


if __name__ == "__main__":
    main()
