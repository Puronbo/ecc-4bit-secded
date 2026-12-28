#!/usr/bin/env python3
"""Key custody: who holds the signing key.

A key stolen or misused by a hosted generator produces manifests that pass
validation. This tool models key holders, issue and revoke, and checks that
a signature was made by a live key held by the right party.

  holder     a party that holds a key
  issue      issue a new key to a holder
  revoke     revoke a key
  live       a key is live if issued and not revoked
  sign       sign with a live key
  verify     verify only if the key is live and held by the signer

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


KEYS = {}   # key id -> {"holder": name, "live": bool}
HOLDERS = {}


def issue(key_id, holder):
    KEYS[key_id] = {"holder": holder, "live": True}
    HOLDERS.setdefault(holder, []).append(key_id)
    return key_id


def revoke(key_id):
    if key_id in KEYS:
        KEYS[key_id]["live"] = False


def live(key_id):
    return KEYS.get(key_id, {}).get("live", False)


def holder_of(key_id):
    return KEYS.get(key_id, {}).get("holder")


def sign(key_id, data):
    if not live(key_id):
        return None
    return hashlib.sha256((key_id + data).encode("ascii")).hexdigest()


def verify(key_id, data, sig, expected_holder):
    if not live(key_id):
        return False
    if holder_of(key_id) != expected_holder:
        return False
    return sign(key_id, data) == sig


def run():
    k1 = issue("k1", "alice")
    k2 = issue("k2", "bob")
    print("issued k1 to alice, k2 to bob")
    print("k1 live: %s, holder %s" % (live(k1), holder_of(k1)))
    s1 = sign(k1, "doc1")
    print("alice signs doc1: %s" % (s1 is not None))
    print("verify by alice: %s" % verify(k1, "doc1", s1, "alice"))
    print("verify by bob:   %s" % verify(k1, "doc1", s1, "bob"))
    revoke(k1)
    print("after revoke, k1 live: %s" % live(k1))
    s2 = sign(k1, "doc2")
    print("sign with revoked key: %s" % (s2 is not None))
    print("")
    print("a live key held by the right party is required. revoked keys")
    print("cannot sign and do not verify.")
    return 0


def selftest():
    # reset
    KEYS.clear()
    HOLDERS.clear()

    k1 = issue("k1", "alice")
    k2 = issue("k2", "bob")
    assert live(k1) and live(k2)
    assert holder_of(k1) == "alice"

    s1 = sign(k1, "doc")
    assert s1 is not None
    assert verify(k1, "doc", s1, "alice")
    assert not verify(k1, "doc", s1, "bob")
    assert not verify(k1, "docX", s1, "alice")

    revoke(k1)
    assert not live(k1)
    assert sign(k1, "doc2") is None
    assert not verify(k1, "doc", s1, "alice")

    # unknown key
    assert not live("nope")
    assert holder_of("nope") is None

    print("selftest PASS")
    print("  issue, revoke, live, holder")
    print("  sign and verify by right party")
    print("  revoked key cannot sign or verify")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/key_custody_identity.py selftest && python3 tools/key_custody_identity.py run >/dev/null && python3 - <<'PY'
p="tools/key_custody_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/key_custody_identity.py selftest && echo OK