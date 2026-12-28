#!/usr/bin/env python3
"""EC point: validate a point on secp256k1.

A public key point (x, y) must lie on the curve y^2 = x^3 + 7 (mod p)
and both coordinates must be in range. This tool validates that.

  p        secp256k1 field prime
  curve    y^2 == x^3 + 7 (mod p)
  valid    point is on curve and in range
  infinity the point at infinity is allowed only if requested

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

# secp256k1
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
A = 0
B = 7


def in_range(x, y):
    return 0 <= x < P and 0 <= y < P


def on_curve(x, y):
    return (y * y - (x * x * x + A * x + B)) % P == 0


def valid_point(x, y, allow_infinity=False):
    if x is None and y is None:
        return allow_infinity
    if not isinstance(x, int) or not isinstance(y, int):
        return False
    if not in_range(x, y):
        return False
    return on_curve(x, y)


def audit(x, y, allow_infinity=False):
    problems = []
    if x is None and y is None:
        if not allow_infinity:
            problems.append("point at infinity not allowed")
        return problems
    if not isinstance(x, int) or not isinstance(y, int):
        problems.append("coordinates must be ints")
        return problems
    if not (0 <= x < P):
        problems.append("x out of range")
    if not (0 <= y < P):
        problems.append("y out of range")
    if 0 <= x < P and 0 <= y < P and not on_curve(x, y):
        problems.append("not on curve")
    return problems


def run():
    # generator point G for secp256k1
    Gx = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
    Gy = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
    print("G on curve: %s" % on_curve(Gx, Gy))
    print("valid G: %s" % valid_point(Gx, Gy))
    print("audit G: %s" % audit(Gx, Gy))
    print("")
    # off-curve point
    print("audit (1,1): %s" % audit(1, 1))
    print("valid (1,1): %s" % valid_point(1, 1))
    return 0


def selftest():
    Gx = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
    Gy = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
    assert valid_point(Gx, Gy)
    assert audit(Gx, Gy) == []
    assert on_curve(Gx, Gy)

    # off-curve
    assert not valid_point(1, 1)
    assert "not on curve" in audit(1, 1)

    # out of range
    assert not valid_point(P, 0)
    assert "x out of range" in audit(P, 0)
    assert not valid_point(0, P)
    assert "y out of range" in audit(0, P)

    # negative
    assert not valid_point(-1, 0)
    assert "x out of range" in audit(-1, 0)

    # non-int
    assert not valid_point(1.0, 2.0)
    assert "coordinates must be ints" in audit(1.0, 2.0)

    # infinity
    assert not valid_point(None, None)
    assert "point at infinity not allowed" in audit(None, None)
    assert valid_point(None, None, allow_infinity=True)
    assert audit(None, None, allow_infinity=True) == []

    # another known point: 2*G? compute via doubling not needed; use (Gx, P-Gy) is reflection, also on curve
    assert on_curve(Gx, (P - Gy) % P)
    assert valid_point(Gx, (P - Gy) % P)

    print("selftest PASS")
    print("  generator on curve")
    print("  off-curve, range, type")
    print("  infinity handling")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/ec_point_identity.py selftest && python3 - <<'PY'
p="tools/ec_point_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/ec_point_identity.py selftest && echo OK