#!/usr/bin/env python3
"""Round-trip canonical: export then import keeps digest.

A canonical export should survive a round trip unchanged. This tool
serializes, parses and compares digests. It also detects tampering and
truncation.

  canonical   stable JSON string
  roundtrip   parse(canonical(obj)) == obj and same digest
  tampered    changed bytes fail the digest check
  truncated   incomplete bytes fail to parse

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


def roundtrip(obj):
    text = canonical(obj)
    parsed = json.loads(text)
    return parsed == obj and digest(parsed) == digest(obj)


def digest_text(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def run():
    obj = {"z": 1, "a": [2, 3], "m": {"b": 4}}
    text = canonical(obj)
    print("canonical: %s" % text)
    print("roundtrip ok: %s" % roundtrip(obj))
    print("digest: %s" % digest(obj))
    print("")
    # tampered
    tampered = text[:-1] + ("x" if text[-1] != "x" else "y")
    try:
        parsed = json.loads(tampered)
        print("tampered parsed: %s" % (parsed != obj))
    except json.JSONDecodeError:
        print("tampered: failed to parse")
    print("")
    print("a round trip must preserve content and digest.")
    return 0


def selftest():
    obj = {"a": 1, "b": [2, 3], "c": {"d": 4}}
    assert roundtrip(obj)

    # tampered text fails digest
    text = canonical(obj)
    tampered = text.replace("1", "2", 1)
    # either fails parse or digest differs
    try:
        parsed = json.loads(tampered)
        assert digest(parsed) != digest(obj) or parsed != obj
    except json.JSONDecodeError:
        pass

    # truncated
    trunc = text[:-3]
    try:
        json.loads(trunc)
        assert False, "truncated should not parse"
    except json.JSONDecodeError:
        pass

    # empty
    assert roundtrip({})
    assert roundtrip({"x": []})

    # digest_text
    assert digest_text(text) == digest(obj)

    print("selftest PASS")
    print("  roundtrip preserves content and digest")
    print("  tampered detection")
    print("  truncated detection")
    print("  empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/roundtrip_canonical_identity.py selftest && python3 - <<'PY'
p="tools/roundtrip_canonical_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/roundtrip_canonical_identity.py selftest && echo OK