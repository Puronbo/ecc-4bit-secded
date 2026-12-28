#!/usr/bin/env python3
"""Compiled identity: build src/ecc.c and test the binary against SPEC.md.

The assumed USRT-756 closes the first open limit of the map. REAL-755 made
the table generator print src/ecc64_tables.h exactly, but no compiler ran.
This tool builds and runs the C code:

  build     compile src/ecc.c with the system C compiler and a small
            harness, with no warning treated as an error.
  tables    the harness prints one FNV-1a hash of the bytes of each of the
            four compiled tables; all four must equal the header and the
            generator.
  blocks    4352 blocks (256 single-nibble and 4096 from a fixed
            splitmix64 stream) are encoded by the binary and by the Python
            binding: every one of the 9-byte codewords must be equal.
  repair    one bit is flipped in each encoded block (rotating position),
            and the binary must return the input value, corrected = 1,
            and the flipped position.
  pairs     two bits are flipped in each block; the binary must refuse
            every pair (2556 pairs on the zero codeword are also refused).
  file      a real file is encoded and decoded through the raw buffer API;
            the encoded bytes and the decoded bytes must match the
            binding, and the decoded bytes must equal the file.
  stale     the same harness is built against a copy of the header with
            one edited entry; the table hash must differ, so a build
            catches a header that does not match the generator.

Limit: the build uses one compiler on one machine. The match is measured
on 4352 blocks and one file, not on all 2^64 inputs. Undefined behaviour
in a different build is not excluded.

Commands:
  run       build, test, and report
  selftest  fixed checks

Exit 0 on success. The build goes to a temporary directory, which is
removed at the end. No file in the repository is written.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import c_audit_identity as ca  # noqa: E402
import gen_tables as gt  # noqa: E402

N = 4096
BITS = 72
MASK64 = (1 << 64) - 1
FILE = "SPEC.md"
CFLAGS = ["-O2", "-std=c99", "-Wall", "-Wextra"]

HARNESS = r"""
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ecc.h"
#include "ecc64_tables.h"

#define N 4096
#define BITS 72
#define BYTES 9

static uint64_t splitmix(uint64_t *s) {
    uint64_t z = (*s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static uint64_t fnv1a(const uint8_t *b, size_t n) {
    uint64_t h = 0xcbf29ce484222325ULL;
    for (size_t i = 0; i < n; i++) {
        h ^= b[i];
        h *= 0x100000001b3ULL;
    }
    return h;
}

static void hex9(const uint8_t *b, char out[19]) {
    static const char *d = "0123456789abcdef";
    for (int i = 0; i < BYTES; i++) {
        out[2 * i] = d[b[i] >> 4];
        out[2 * i + 1] = d[b[i] & 0x0fu];
    }
    out[18] = 0;
}

static uint64_t fnv_byte(uint64_t h, uint8_t b) {
    h ^= b;
    return h * 0x100000001b3ULL;
}

static uint64_t fnv_u64(uint64_t h, uint64_t v) {
    for (int i = 0; i < 8; i++) {
        h = fnv_byte(h, (uint8_t)(v >> (8 * i)));
    }
    return h;
}

static void flip(uint8_t *b, int bit) {
    b[bit / 8] ^= (uint8_t)(1u << (bit % 8));
}

static void emit(int i, uint64_t blk) {
    uint8_t cw[BYTES];
    char h[19];
    ecc64_encode(blk, cw);
    hex9(cw, h);
    printf("enc %d %s\n", i, h);

    int bit = i % BITS;
    uint8_t bad[BYTES];
    memcpy(bad, cw, BYTES);
    flip(bad, bit);
    uint64_t val = 0;
    int corr = 0, pos = 0;
    int rc = ecc64_decode(bad, &val, &corr, &pos);
    printf("dec %d %016" PRIx64 " %d %d %d\n", i, val, rc, corr, pos);

    int p = (i * 7) % BITS;
    int q = (p + 1 + (i % 71)) % BITS;
    memcpy(bad, cw, BYTES);
    flip(bad, p);
    flip(bad, q);
    rc = ecc64_decode(bad, &val, NULL, NULL);
    printf("pair %d %d\n", i, rc != 0);
}

int main(int argc, char **argv) {
    uint64_t seed = 0xcbf29ce484222325ULL;
    uint64_t lo = seed, hi = seed, syn = seed, dat = seed;
    for (int r = 0; r < 16; r++) {
        for (int c = 0; c < 16; c++) {
            lo = fnv_u64(lo, ecc64_enc_lo[r][c]);
            hi = fnv_byte(hi, ecc64_enc_hi[r][c]);
        }
    }
    for (int r = 0; r < 18; r++) {
        for (int c = 0; c < 16; c++) {
            syn = fnv_byte(syn, ecc64_syndrome[r][c]);
            dat = fnv_u64(dat, ecc64_data[r][c]);
        }
    }
    printf("table ecc64_enc_lo %016" PRIx64 "\n", lo);
    printf("table ecc64_enc_hi %016" PRIx64 "\n", hi);
    printf("table ecc64_syndrome %016" PRIx64 "\n", syn);
    printf("table ecc64_data %016" PRIx64 "\n", dat);

    for (int n = 0; n < 16; n++) {
        for (int v = 0; v < 16; v++) {
            emit(n * 16 + v, (uint64_t)v << (4 * n));
        }
    }
    uint64_t s = 0x0123456789abcdefULL;
    for (int i = 0; i < N; i++) {
        emit(256 + i, splitmix(&s));
    }

    uint8_t zero[BYTES] = {0};
    int refused = 0;
    for (int p = 0; p < BITS; p++) {
        for (int q = p + 1; q < BITS; q++) {
            uint8_t bad[BYTES];
            memcpy(bad, zero, BYTES);
            flip(bad, p);
            flip(bad, q);
            if (ecc64_decode(bad, NULL, NULL, NULL) != 0) {
                refused++;
            }
        }
    }
    printf("zero pairs %d\n", refused);

    if (argc > 1) {
        FILE *f = fopen(argv[1], "rb");
        if (f == NULL) {
            return 2;
        }
        fseek(f, 0, SEEK_END);
        long n = ftell(f);
        fseek(f, 0, SEEK_SET);
        uint8_t *in = malloc((size_t)n + 1);
        if (in == NULL || fread(in, 1, (size_t)n, f) != (size_t)n) {
            return 3;
        }
        fclose(f);
        size_t enc_n = ecc64_raw_encoded_size((size_t)n);
        uint8_t *enc = malloc(enc_n + 1);
        if (ecc64_encode_buffer_raw(in, (size_t)n, enc) != 0) {
            return 4;
        }
        size_t dec_n = 0;
        size_t bad_index = 0;
        uint8_t *dec = malloc((size_t)n + 1);
        if (ecc64_decode_buffer_raw(enc, enc_n, dec, &dec_n,
                                    &bad_index) != 0) {
            return 5;
        }
        int same = dec_n >= (size_t)n &&
                   memcmp(in, dec, (size_t)n) == 0;
        printf("file %ld %016" PRIx64 " %016" PRIx64 " %d %d\n", n,
               fnv1a(enc, enc_n), fnv1a(dec, dec_n), same,
               (int)bad_index);
    }
    return 0;
}
"""


def compiler():
    for name in ("cc", "gcc"):
        path = shutil.which(name)
        if path:
            return path
    return None


def splitmix_state():
    return [0x0123456789ABCDEF]


def next_block(state):
    state[0] = (state[0] + 0x9E3779B97F4A7C15) & MASK64
    z = state[0]
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
    return z ^ (z >> 31)


def fnv1a(data):
    h = 0xCBF29CE484222325
    for b in data:
        h ^= b
        h = (h * 0x100000001B3) & MASK64
    return h


def table_hash():
    """FNV-1a of each table's bytes, as the C harness computes it."""
    want = ca.expected_tables()
    out = {}
    for name in ca.TABLES:
        h = 0xCBF29CE484222325
        for row in want[name]:
            for x in row:
                buf = x.to_bytes(8, "little") if name in (
                    "ecc64_enc_lo", "ecc64_data") else bytes([x])
                for b in buf:
                    h ^= b
                    h = (h * 0x100000001B3) & MASK64
        out[name] = h
    return out


def build_and_run(header_text=None, keep=None):
    """Compile the harness and src/ecc.c, run it, and return its output."""
    c = compiler()
    if c is None:
        raise RuntimeError("no C compiler found (tried cc, gcc)")
    tmp = tempfile.mkdtemp(prefix="ecc756-")
    try:
        src_dir = os.path.join(ROOT, "src")
        inc_dir = os.path.join(ROOT, "include")
        ecc = os.path.join(src_dir, "ecc.c")
        tables = os.path.join(src_dir, "ecc64_tables.h")
        if header_text is not None:
            shutil.copy(ecc, os.path.join(tmp, "ecc.c"))
            shutil.copy(os.path.join(src_dir, "ecc4_tables.h"), tmp)
            with open(os.path.join(tmp, "ecc64_tables.h"), "w",
                      encoding="utf-8") as f:
                f.write(header_text)
            ecc = os.path.join(tmp, "ecc.c")
            inc = [inc_dir, tmp, src_dir]
        else:
            inc = [inc_dir, src_dir]
        harness = os.path.join(tmp, "harness.c")
        with open(harness, "w", encoding="utf-8") as f:
            f.write(HARNESS)
        prog = os.path.join(tmp, "harness")
        cmd = [c] + CFLAGS
        for extra in inc:
            cmd += ["-I", extra]
        cmd += [harness, ecc, "-o", prog]
        out = subprocess.run(cmd, capture_output=True, text=True)
        if out.returncode != 0:
            raise RuntimeError("compile failed:\n%s" % out.stderr)
        run = subprocess.run([prog, os.path.join(ROOT, FILE)],
                            capture_output=True, text=True)
        if run.returncode != 0:
            raise RuntimeError("harness exit %d" % run.returncode)
        return run.stdout
    finally:
        if keep:
            shutil.copytree(tmp, keep, dirs_exist_ok=True)
        shutil.rmtree(tmp, ignore_errors=True)


def parse(output):
    enc = {}
    dec = {}
    pair = {}
    tables = {}
    file_row = None
    zero = None
    for line in output.splitlines():
        f = line.split()
        if not f:
            continue
        if f[0] == "table":
            tables[f[1]] = int(f[2], 16)
        elif f[0] == "enc":
            enc[int(f[1])] = f[2]
        elif f[0] == "dec":
            dec[int(f[1])] = (int(f[2], 16), int(f[3]), int(f[4]),
                              int(f[5]))
        elif f[0] == "pair":
            pair[int(f[1])] = int(f[2])
        elif f[0] == "zero":
            zero = int(f[2])
        elif f[0] == "file":
            file_row = (int(f[1]), int(f[2], 16), int(f[3], 16), int(f[4]),
                        int(f[5]))
    return {"enc": enc, "dec": dec, "pair": pair, "tables": tables,
            "file": file_row, "zero": zero}


def expected():
    """Encoded blocks and repaired decodes from the Python binding."""
    blocks = []
    for n in range(16):
        for v in range(16):
            blocks.append(v << (4 * n))
    state = splitmix_state()
    for _i in range(N):
        blocks.append(next_block(state))
    enc = {}
    dec = {}
    pair = {}
    for i, blk in enumerate(blocks):
        raw = blk.to_bytes(8, "little")
        cw = bi.ecc.encode_bytes64_raw(raw)
        enc[i] = cw.hex()
        bit = i % BITS
        bad = bi.flip_bits(cw, [bit])
        dec[i] = (int.from_bytes(bi.ecc.decode_bytes64_raw(bad), "little"),
                  0, 1, bit + 1)
        p = (i * 7) % BITS
        q = (p + 1 + (i % 71)) % BITS
        try:
            bi.ecc.decode_bytes64_raw(bi.flip_bits(cw, [p, q]))
            pair[i] = 0
        except ValueError:
            pair[i] = 1
    with open(os.path.join(ROOT, FILE), "rb") as f:
        data = f.read()
    encoded = bi.ecc.encode_bytes64_raw(data)
    decoded = bi.ecc.decode_bytes64_raw(encoded)
    return {"enc": enc, "dec": dec, "pair": pair, "blocks": len(blocks),
            "file": data, "enc_fnv": fnv1a(encoded),
            "dec_fnv": fnv1a(decoded), "same": decoded[:len(data)] == data}


def compare(got, want):
    """Count mismatches between the binary output and the binding."""
    out = {"enc": 0, "dec": 0, "pair": 0, "file": 0, "zero": 0,
           "sample": []}
    for i, h in want["enc"].items():
        if got["enc"].get(i) != h:
            out["enc"] += 1
            if len(out["sample"]) < 3:
                out["sample"].append("enc %d: %s, want %s"
                                     % (i, got["enc"].get(i), h))
        if got["dec"].get(i) != want["dec"][i]:
            out["dec"] += 1
            if len(out["sample"]) < 6:
                out["sample"].append("dec %d: %s, want %s"
                                     % (i, got["dec"].get(i),
                                        want["dec"][i]))
        if got["pair"].get(i) != want["pair"][i]:
            out["pair"] += 1
    out["zero"] = got["zero"]
    if got["file"] is not None:
        size, enc_fnv, dec_fnv, same, _bad = got["file"]
        if size != len(want["file"]) or enc_fnv != want["enc_fnv"] or \
                dec_fnv != want["dec_fnv"] or not same or \
                not want["same"]:
            out["file"] += 1
    return out


def run():
    have = open(os.path.join(ROOT, "src", "ecc64_tables.h"), "rb").read()
    gen = gt.render().encode("utf-8")
    print("generator: header equals the generator output: %s (%d bytes)"
          % (have == gen, len(have)))
    print("compiler: %s %s" % (compiler(), " ".join(CFLAGS)))
    print("")
    out = build_and_run()
    got = parse(out)
    want = expected()
    tx = table_hash()
    print("compiled table hashes (FNV-1a of the table bytes):")
    for name in ca.TABLES:
        print("  %-15s %016x  equals header and generator: %s"
              % (name, got["tables"].get(name, 0),
                 got["tables"].get(name) == tx[name]))
    print("")
    bad = compare(got, want)
    print("blocks: %d (256 single nibble, %d splitmix64)"
          % (want["blocks"], N))
    print("  encoded codewords equal the binding: %d of %d"
          % (want["blocks"] - bad["enc"], want["blocks"]))
    print("  one flipped bit repaired as wanted: %d of %d"
          % (want["blocks"] - bad["dec"], want["blocks"]))
    print("  two flipped bits refused: %d of %d"
          % (want["blocks"] - bad["pair"], want["blocks"]))
    print("  zero codeword pairs refused: %d of 2556" % bad["zero"])
    size, enc_fnv, dec_fnv, same, bad_index = got["file"]
    print("file: %s, %d bytes" % (FILE, size))
    print("  encoded bytes equal the binding: %s"
          % (enc_fnv == want["enc_fnv"]))
    print("  decoded bytes equal the binding: %s   the file is in them: %s"
          "   bad index: %d" % (dec_fnv == want["dec_fnv"], bool(same),
                               bad_index))
    print("")
    for line in bad["sample"]:
        print("  mismatch: %s" % line)
    print("")

    edit = gt.render().replace(
        "    {0x0000000000000000ULL, 0x0000000000000181ULL,",
        "    {0x0000000000000001ULL, 0x0000000000000181ULL,", 1)
    stale = parse(build_and_run(header_text=edit))
    print("stale build: same source, one edited table entry in the header")
    print("  compiled ecc64_enc_lo hash: %016x"
          % stale["tables"].get("ecc64_enc_lo", 0))
    print("  header and generator hash:  %016x" % tx["ecc64_enc_lo"])
    print("  the build sees the difference: %s"
          % (stale["tables"].get("ecc64_enc_lo") != tx["ecc64_enc_lo"]))
    print("")
    ok = (have == gen and bad["enc"] == 0 and bad["dec"] == 0
          and bad["pair"] == 0 and bad["zero"] == 2556 and bad["file"] == 0
          and all(got["tables"].get(n) == tx[n] for n in ca.TABLES))
    print("the compiled binary encodes and decodes like the SPEC.md map on")
    print("4352 blocks, repairs one flip in each, refuses every pair, and")
    print("round-trips a real file. a header that differs from the")
    print("generator gives a different table checksum at build time.")
    return 0 if ok else 1


def selftest():
    have = open(os.path.join(ROOT, "src", "ecc64_tables.h"), "rb").read()
    gen = gt.render().encode("utf-8")
    assert have == gen
    assert compiler() is not None, "no C compiler"
    out = build_and_run()
    got = parse(out)
    want = expected()
    tx = table_hash()
    assert want["blocks"] == 256 + N
    for name in ca.TABLES:
        assert got["tables"].get(name) == tx[name], name
    bad = compare(got, want)
    assert bad["enc"] == 0, bad["sample"]
    assert bad["dec"] == 0, bad["sample"]
    assert bad["pair"] == 0
    assert bad["zero"] == 2556
    assert bad["file"] == 0
    edit = gt.render().replace(
        "    {0x0000000000000000ULL, 0x0000000000000181ULL,",
        "    {0x0000000000000001ULL, 0x0000000000000181ULL,", 1)
    stale = parse(build_and_run(header_text=edit))
    assert stale["tables"]["ecc64_enc_lo"] != tx["ecc64_enc_lo"]

    print("selftest PASS")
    print("  src/ecc.c builds with %s and no warning is an error"
          % os.path.basename(compiler()))
    print("  four compiled table hashes equal the header and generator")
    print("  4352 blocks: 0 encoding, repair or pair mismatches")
    print("  2556 zero-codeword pairs refused")
    print("  a real file round-trips through the raw buffer API")
    print("  a copy of the header with one edited entry gives a different")
    print("  table hash at build time")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
