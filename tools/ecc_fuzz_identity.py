#!/usr/bin/env python3
"""ECC fuzz: malformed inputs and boundary values.

This tool builds a small set of adversarial vectors for keys and
signatures: bad hex, wrong length, empty, boundary. It does not implement
ECC; it only produces vectors for a consumer to test.

  vector     category, name, value
  categories bad_hex, wrong_length, empty, boundary
  count      number of vectors
  by_cat     vectors grouped by category

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def vectors():
    out = []
    # bad hex
    out.append({"cat": "bad_hex", "name": "odd_length", "value": "abc"})
    out.append({"cat": "bad_hex", "name": "non_hex", "value": "zzzz"})
    # wrong length
    out.append({"cat": "wrong_length", "name": "too_short", "value": "aa"})
    out.append({"cat": "wrong_length", "name": "too_long",
                "value": "aa" * 64})
    # empty
    out.append({"cat": "empty", "name": "empty_string", "value": ""})
    out.append({"cat": "empty", "name": "none", "value": None})
    # boundary
    out.append({"cat": "boundary", "name": "all_zero", "value": "00" * 32})
    out.append({"cat": "boundary", "name": "all_ff", "value": "ff" * 32})
    return out


def by_cat(vecs):
    result = {}
    for v in vecs:
        result.setdefault(v["cat"], []).append(v)
    return result


def count(vecs):
    return len(vecs)


def run():
    vs = vectors()
    print("vectors: %d" % count(vs))
    for cat, items in by_cat(vs).items():
        print("  %-14s %d" % (cat, len(items)))
    print("")
    print("vectors are inputs for a consumer; no ECC is implemented here.")
    return 0


def selftest():
    vs = vectors()
    assert count(vs) == 8
    cats = by_cat(vs)
    assert set(cats.keys()) == {"bad_hex", "wrong_length", "empty",
                                "boundary"}
    assert len(cats["bad_hex"]) == 2
    assert len(cats["empty"]) == 2
    assert len(cats["boundary"]) == 2

    # each vector has cat, name, value
    for v in vs:
        assert "cat" in v and "name" in v and "value" in v

    # empty value present
    empties = [v for v in vs if v["value"] in ("", None)]
    assert len(empties) == 2

    print("selftest PASS")
    print("  8 vectors, 4 categories")
    print("  each has cat, name, value")
    print("  empty and boundary present")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/ecc_fuzz_identity.py selftest && python3 - <<'PY'
p="tools/ecc_fuzz_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/ecc_fuzz_identity.py selftest && echo OK