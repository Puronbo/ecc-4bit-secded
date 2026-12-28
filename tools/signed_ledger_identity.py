#!/usr/bin/env python3
"""Signed ledger: audit signatures, links and digests.

A signed ledger entry carries a signature from a key. This tool audits
links, digests, duplicate seqs and signatures.

  key        id -> secret (string)
  entry      seq, prev_hash, payload, key_id, sig, hash
  digest     sha256 of seq + prev_hash + payload
  sig        sha256 of key_secret + payload + prev_hash
  audit      list of problems (empty if valid)

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def digest(entry):
    data = "%d|%s|%s" % (entry["seq"], entry["prev_hash"], entry["payload"])
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def sign(key_secret, payload, prev_hash):
    data = "%s|%s|%s" % (key_secret, payload, prev_hash)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def make_entry(seq, prev, payload, key_id, keys):
    e = {"seq": seq, "prev_hash": prev, "payload": payload,
         "key_id": key_id}
    e["hash"] = digest(e)
    e["sig"] = sign(keys[key_id], payload, prev)
    return e


def audit(entries, keys):
    problems = []
    if not entries:
        return problems

    seqs = [e["seq"] for e in entries]
    if len(set(seqs)) != len(seqs):
        problems.append("duplicate seq")

    if entries[0]["prev_hash"] != "0" * 64:
        problems.append("bad first prev_hash")

    for i in range(1, len(entries)):
        if entries[i]["prev_hash"] != entries[i - 1]["hash"]:
            problems.append("broken link at %d" % i)

    for i, e in enumerate(entries):
        if e["hash"] != digest(e):
            problems.append("bad digest at %d" % i)
        # signature
        if e["key_id"] not in keys:
            problems.append("unknown key at %d" % i)
        else:
            expected = sign(keys[e["key_id"]], e["payload"], e["prev_hash"])
            if e["sig"] != expected:
                problems.append("bad signature at %d" % i)

    return problems


def valid(entries, keys):
    return audit(entries, keys) == []


def run():
    keys = {"k1": "secret1", "k2": "secret2"}
    e1 = make_entry(1, "0" * 64, "x", "k1", keys)
    e2 = make_entry(2, e1["hash"], "y", "k2", keys)
    good = [e1, e2]
    print("good problems: %s" % audit(good, keys))
    print("valid: %s" % valid(good, keys))
    print("")
    # tamper sig
    bad = [dict(e) for e in good]
    bad[1]["sig"] = "0" * 64
    print("tampered sig problems:")
    for p in audit(bad, keys):
        print("  - %s" % p)
    print("")
    print("every entry must link, digest and signature must hold.")
    return 0


def selftest():
    keys = {"k1": "s1", "k2": "s2"}
    e1 = make_entry(1, "0" * 64, "x", "k1", keys)
    e2 = make_entry(2, e1["hash"], "y", "k2", keys)
    good = [e1, e2]
    assert valid(good, keys)
    assert audit(good, keys) == []

    # bad sig
    bad = [dict(e) for e in good]
    bad[1]["sig"] = "0" * 64
    assert not valid(bad, keys)
    assert any("signature" in p for p in audit(bad, keys))

    # unknown key
    bad2 = [dict(e) for e in good]
    bad2[1]["key_id"] = "nope"
    assert not valid(bad2, keys)
    assert any("unknown key" in p for p in audit(bad2, keys))

    # bad digest
    bad3 = [dict(e) for e in good]
    bad3[0]["hash"] = "0" * 64
    assert not valid(bad3, keys)

    # broken link
    bad4 = [dict(e) for e in good]
    bad4[1]["prev_hash"] = "f" * 64
    assert not valid(bad4, keys)

    # duplicate seq
    bad5 = [make_entry(1, "0" * 64, "x", "k1", keys),
            make_entry(1, e1["hash"], "y", "k2", keys)]
    assert not valid(bad5, keys)
    assert any("duplicate seq" in p for p in audit(bad5, keys))

    # empty
    assert valid([], keys)
    assert audit([], keys) == []

    print("selftest PASS")
    print("  links, digests, signatures")
    print("  unknown key, duplicate seq")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/signed_ledger_identity.py selftest && python3 - <<'PY'
p="tools/signed_ledger_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/signed_ledger_identity.py selftest && echo OK