#!/usr/bin/env python3
"""Commit-proof verify: digest, count and version compatibility.

A commit proof must match its payload digest, stay within an occurrence
limit and use a compatible version. This tool verifies all three.

  proof      version, digest, payload, occurrence_count
  digest_ok  digest == sha256(payload)
  count_ok   occurrence_count <= MAX_OCCURRENCES
  version_ok version in COMPATIBLE
  verify     True if all three hold

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


MAX_OCCURRENCES = 10
COMPATIBLE = {"1", "2", "3", "4"}
LEGACY = {"3"}


def digest_ok(proof):
    calc = hashlib.sha256(proof["payload"].encode("ascii")).hexdigest()
    return calc == proof["digest"]


def count_ok(proof):
    return 0 <= proof["occurrence_count"] <= MAX_OCCURRENCES


def version_ok(proof):
    return proof["version"] in COMPATIBLE


def legacy(proof):
    return proof["version"] in LEGACY


def verify(proof):
    return (digest_ok(proof) and count_ok(proof) and version_ok(proof))


def run():
    good = {"version": "4", "digest": None, "payload": "abc",
            "occurrence_count": 3}
    good["digest"] = hashlib.sha256(b"abc").hexdigest()
    bad_digest = dict(good, digest="0" * 64)
    bad_count = dict(good, occurrence_count=99)
    bad_ver = dict(good, version="9")
    print("good verify: %s" % verify(good))
    print("bad digest: %s" % verify(bad_digest))
    print("bad count:  %s" % verify(bad_count))
    print("bad version: %s" % verify(bad_ver))
    print("legacy(good): %s" % legacy(good))
    print("")
    print("a proof needs matching digest, valid count and version.")
    return 0


def selftest():
    payload = "hello"
    d = hashlib.sha256(payload.encode("ascii")).hexdigest()
    good = {"version": "4", "digest": d, "payload": payload,
            "occurrence_count": 2}
    assert verify(good)
    assert digest_ok(good)
    assert count_ok(good)
    assert version_ok(good)

    # bad digest
    bad = dict(good, digest="0" * 64)
    assert not verify(bad)
    assert not digest_ok(bad)

    # bad count
    bad2 = dict(good, occurrence_count=MAX_OCCURRENCES + 1)
    assert not verify(bad2)
    assert not count_ok(bad2)
    # negative count
    bad2b = dict(good, occurrence_count=-1)
    assert not count_ok(bad2b)

    # bad version
    bad3 = dict(good, version="9")
    assert not verify(bad3)
    assert not version_ok(bad3)

    # legacy
    leg = dict(good, version="3")
    assert legacy(leg)
    assert not legacy(good)

    # boundary count
    b = dict(good, occurrence_count=MAX_OCCURRENCES)
    assert count_ok(b)

    print("selftest PASS")
    print("  digest, count, version")
    print("  legacy detection")
    print("  boundary count")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/commit_proof_verify_identity.py selftest && python3 - <<'PY'
p="tools/commit_proof_verify_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/commit_proof_verify_identity.py selftest && echo OK