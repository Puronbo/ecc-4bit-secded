#!/usr/bin/env python3
"""Identity number-theory payload scan: surface hidden code in identifiers.

An identity identifier can be read as an integer. Hidden data may live in
its low bits, its residues, or its digits in another base. This tool scans
identifiers and reports candidate payloads. A candidate is a hint, not
proof: coincidence is possible.

  value       integer form of an identity identifier
  as_int      convert a value to int
  low_bits    last n bits of a value
  residue     value mod m
  to_base     digits of a value in a base
  base_letters  digits as letters in a base (2..26)
  ascii_runs  printable runs inside a string
  scan        candidate payloads for one value
  audit       problems (empty if none)
  ok          True if no problems
  identity_key  the raw value (not collapsed)

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

SMALL_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 31)


def as_int(value):
    if isinstance(value, int):
        return value
    s = str(value).strip()
    if s[:2].lower() in ("0x", "0b", "0o"):
        return int(s, 0)
    return int(s, 10)


def low_bits(value, n=8):
    v = as_int(value)
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return 0
    return v & ((1 << n) - 1)


def residue(value, mod):
    if mod == 0:
        raise ZeroDivisionError("mod must be non-zero")
    return as_int(value) % mod


def to_base(value, base):
    v = as_int(value)
    if base < 2 or base > 36:
        raise ValueError("base must be 2..36")
    if v == 0:
        return "0"
    neg = v < 0
    v = abs(v)
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = []
    while v:
        out.append(digits[v % base])
        v //= base
    if neg:
        out.append("-")
    out.reverse()
    return "".join(out)


def base_letters(value, base):
    v = as_int(value)
    if base < 2 or base > 26:
        raise ValueError("base must be 2..26")
    if v == 0:
        return ""
    neg = v < 0
    v = abs(v)
    out = []
    while v:
        out.append(chr(ord("a") + (v % base)))
        v //= base
    if neg:
        out.append("-")
    out.reverse()
    return "".join(out)


def ascii_runs(s, min_len=3):
    runs = []
    cur = []
    for ch in s:
        if 32 <= ord(ch) <= 126:
            cur.append(ch)
        else:
            if len(cur) >= min_len:
                runs.append("".join(cur))
            cur = []
    if len(cur) >= min_len:
        runs.append("".join(cur))
    return runs


def scan(value):
    v = as_int(value)
    runs = ascii_runs(to_base(v, 36))
    runs = runs + ascii_runs(base_letters(v, 26))
    return {
        "value": v,
        "low8": low_bits(v, 8),
        "residues": {m: v % m for m in SMALL_PRIMES},
        "base2": to_base(v, 2),
        "base16": to_base(v, 16),
        "base26": base_letters(v, 26),
        "base36": to_base(v, 36),
        "ascii_runs": runs,
    }


def scan_all(values):
    return [scan(v) for v in values]


def _trailing_zeros(v):
    if v == 0:
        return 0
    return (v & -v).bit_length() - 1


def audit(values):
    problems = []
    for raw in values:
        v = as_int(raw)
        if v != 0 and low_bits(v, 8) == 0:
            problems.append("low byte zero: %d" % v)
        tz = _trailing_zeros(v)
        if v != 0 and tz >= 8:
            problems.append("aligned to 2^%d: %d" % (tz, v))
        for run in ascii_runs(to_base(v, 36)):
            if len(run) >= 4 and run.isalpha():
                problems.append("text in base36: %s" % run)
        for run in ascii_runs(base_letters(v, 26)):
            if len(run) >= 4 and run.isalpha():
                problems.append("text in base26: %s" % run)
        if v != 0 and v % 31 == 0:
            problems.append("divisible by 31: %d" % v)
    return problems


def ok(values):
    return audit(values) == []


def identity_key(value):
    # Candidate payloads are hints only; identity stays the raw value.
    return value


def run():
    values = [0x68656c6c6f, 1234567890, 0x41414141, 7]
    print("payload scan:")
    for v in values:
        r = scan(v)
        print("  value: %d (0x%x)" % (r["value"], r["value"]))
        print("    low8: %d" % r["low8"])
        print("    base36: %s" % r["base36"])
        print("    base26: %s" % r["base26"])
        runs = r["ascii_runs"]
        print("    ascii runs: %s" % (runs if runs else "none"))
    print("")
    print("problems:")
    for p in audit(values):
        print("  - %s" % p)
    print("ok: %s" % ok(values))
    print("")
    print("candidates are hints, not proof.")
    return 0


def selftest():
    assert as_int(42) == 42
    assert as_int("0x2a") == 42
    assert as_int("10") == 10
    assert low_bits(0b10101100, 4) == 0b1100
    assert low_bits(5, 0) == 0
    assert residue(10, 3) == 1
    assert to_base(255, 16) == "ff"
    assert to_base(0, 2) == "0"
    assert to_base(42, 2) == "101010"
    assert base_letters(0, 26) == ""
    assert ascii_runs("abc\x00def") == ["abc", "def"]
    assert ascii_runs("ab") == []
    r = scan(0x68656c6c6f)
    assert r["value"] == 0x68656c6c6f
    assert r["low8"] == 0x6f
    assert "ascii_runs" in r
    assert scan_all([]) == []
    assert any("low byte zero" in p for p in audit([0x100]))
    assert audit([7]) == []
    assert ok([7]) is True
    assert identity_key("abc") == "abc"
    assert identity_key(5) == 5
    assert audit([]) == []
    assert ok([]) is True

    print("selftest PASS")
    print("  as_int, low_bits, residue, to_base")
    print("  base_letters, ascii_runs, scan, audit")
    print("  ok, identity_key, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
