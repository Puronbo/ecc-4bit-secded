#!/usr/bin/env python3
"""Ledger integrity: ordering, links and digests.

A ledger is valid only if every entry links to the previous one and its
digest matches. This tool audits a list of entries for broken links and
bad digests.

  entry      id, prev_hash, payload, hash
  digest     sha256 of id + prev_hash + payload
  link_ok    entry.prev_hash == previous.hash
  digest_ok  entry.hash == recomputed digest
  audit      returns list of problems (empty if valid)

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def digest(entry):
    data = "%s|%s|%s" % (entry["id"], entry["prev_hash"], entry["payload"])
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def make_entry(eid, prev, payload):
    e = {"id": eid, "prev_hash": prev, "payload": payload}
    e["hash"] = digest(e)
    return e


def link_ok(entries, i):
    if i == 0:
        return entries[0]["prev_hash"] == "0" * 64
    return entries[i]["prev_hash"] == entries[i - 1]["hash"]


def digest_ok(entries, i):
    return entries[i]["hash"] == digest(entries[i])


def audit(entries):
    problems = []
    if not entries:
        return problems
    for i, e in enumerate(entries):
        if not link_ok(entries, i):
            problems.append("broken link at %d" % i)
        if not digest_ok(entries, i):
            problems.append("bad digest at %d" % i)
    return problems


def valid(entries):
    return audit(entries) == []


def run():
    good = []
    e1 = make_entry("a", "0" * 64, "x")
    e2 = make_entry("b", e1["hash"], "y")
    e3 = make_entry("c", e2["hash"], "z")
    good = [e1, e2, e3]
    print("good ledger problems: %s" % audit(good))
    print("valid: %s" % valid(good))
    print("")
    # tamper
    bad = [dict(e) for e in good]
    bad[1]["payload"] = "Y"
    print("tampered ledger problems:")
    for p in audit(bad):
        print("  - %s" % p)
    print("valid: %s" % valid(bad))
    print("")
    print("every entry must link and its digest must match.")
    return 0


def selftest():
    e1 = make_entry("a", "0" * 64, "x")
    e2 = make_entry("b", e1["hash"], "y")
    good = [e1, e2]
    assert valid(good)
    assert audit(good) == []

    # tamper payload
    bad = [dict(e) for e in good]
    bad[1]["payload"] = "Y"
    assert not valid(bad)
    assert any("digest" in p for p in audit(bad))

    # broken link
    bad2 = [dict(e) for e in good]
    bad2[1]["prev_hash"] = "f" * 64
    assert not valid(bad2)
    assert any("link" in p for p in audit(bad2))

    # empty
    assert valid([])
    assert audit([]) == []

    # single entry with wrong prev
    e = make_entry("a", "f" * 64, "x")
    assert not valid([e])

    # digest function
    assert len(digest(e1)) == 64

    print("selftest PASS")
    print("  link and digest checks")
    print("  tamper detection")
    print("  empty ledger")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/ledger_integrity_identity.py selftest && python3 - <<'PY'
p="tools/ledger_integrity_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/ledger_integrity_identity.py selftest && echo OK