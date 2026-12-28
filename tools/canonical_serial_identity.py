#!/usr/bin/env python3
"""Canonical serial: deterministic JSON for ledger entries.

Ledger entries must serialize the same way every time. This tool
canonicalizes a dict with sorted keys and compact separators, then hashes
it. Two dicts with the same content yield the same hash.

  canonical   stable JSON string (sorted keys, no spaces)
  digest      sha256 of the canonical string
  equal       True if two dicts have the same digest

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import json
import sys


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def digest(obj):
    return hashlib.sha256(canonical(obj).encode("ascii")).hexdigest()


def equal(a, b):
    return digest(a) == digest(b)


def run():
    a = {"z": 1, "a": 2, "m": {"b": 3, "a": 4}}
    b = {"a": 2, "m": {"a": 4, "b": 3}, "z": 1}
    print("canonical: %s" % canonical(a))
    print("digest a:  %s" % digest(a))
    print("digest b:  %s" % digest(b))
    print("equal: %s" % equal(a, b))
    print("")
    c = {"a": 2, "z": 2}
    print("different content equal: %s" % equal(a, c))
    print("")
    print("sorted keys and compact separators give a stable digest.")
    return 0


def selftest():
    a = {"z": 1, "a": 2}
    b = {"a": 2, "z": 1}
    assert canonical(a) == canonical(b)
    assert equal(a, b)
    assert digest(a) == digest(b)

    # different content
    c = {"a": 2, "z": 2}
    assert not equal(a, c)

    # nested
    n1 = {"x": {"b": 1, "a": 2}}
    n2 = {"x": {"a": 2, "b": 1}}
    assert equal(n1, n2)

    # digest length
    assert len(digest(a)) == 64

    # list order preserved (not sorted)
    l1 = {"items": [3, 1, 2]}
    l2 = {"items": [1, 2, 3]}
    assert not equal(l1, l2)

    # empty
    assert canonical({}) == "{}"
    assert equal({}, {})

    print("selftest PASS")
    print("  sorted keys, compact separators")
    print("  equal and different content")
    print("  nested and list order")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/canonical_serial_identity.py selftest && python3 - <<'PY'
p="tools/canonical_serial_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/canonical_serial_identity.py selftest && echo OK