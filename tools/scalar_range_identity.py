#!/usr/bin/env python3
"""Scalar range: validate a private scalar on secp256k1.

A private scalar d must be an integer with 1 <= d < n (curve order).
This tool validates that range.

  n        secp256k1 curve order
  valid    1 <= d < n
  audit    list of problems (empty if valid)

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

# secp256k1 order
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141


def audit(d):
    problems = []
    if not isinstance(d, int):
        problems.append("not an int")
        return problems
    if isinstance(d, bool):
        problems.append("bool is not a scalar")
        return problems
    if d < 1:
        problems.append("scalar too small")
    if d >= N:
        problems.append("scalar too large")
    return problems


def valid(d):
    return audit(d) == []


def run():
    good = 12345
    print("valid(1): %s" % valid(1))
    print("valid(N-1): %s" % valid(N - 1))
    print("audit(0): %s" % audit(0))
    print("audit(N): %s" % audit(N))
    print("audit(1.5): %s" % audit(1.5))
    print("")
    print("scalar must be in [1, N-1].")
    return 0


def selftest():
    assert valid(1)
    assert valid(N - 1)
    assert audit(1) == []
    assert audit(N - 1) == []

    # zero
    assert not valid(0)
    assert "scalar too small" in audit(0)

    # negative
    assert not valid(-1)
    assert "scalar too small" in audit(-1)

    # too large
    assert not valid(N)
    assert "scalar too large" in audit(N)
    assert not valid(N + 1)

    # bool
    assert not valid(True)
    assert "bool is not a scalar" in audit(True)

    # non-int
    assert not valid(1.5)
    assert "not an int" in audit(1.5)
    assert not valid("abc")
    assert "not an int" in audit("abc")

    # None
    assert not valid(None)
    assert "not an int" in audit(None)

    print("selftest PASS")
    print("  range [1, N-1]")
    print("  zero, negative, too large")
    print("  bool, non-int, None")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/scalar_range_identity.py selftest && python3 - <<'PY'
p="tools/scalar_range_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/scalar_range_identity.py selftest && echo OK