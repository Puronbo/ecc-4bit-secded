#!/usr/bin/env python3
"""Append-only: a ledger grows by appending, never editing.

An append-only ledger must have strictly increasing sequence numbers with
no gaps or duplicates, valid links and matching digests. This tool audits
all of that.

  entry      seq, prev_hash, payload, hash
  digest     sha256 of seq + prev_hash + payload
  audit      list of problems (empty if valid)
  valid      audit returns no problems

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


def make_entry(seq, prev, payload):
    e = {"seq": seq, "prev_hash": prev, "payload": payload}
    e["hash"] = digest(e)
    return e


def audit(entries):
    problems = []
    if not entries:
        return problems

    # sequence checks
    seqs = [e["seq"] for e in entries]
    if len(set(seqs)) != len(seqs):
        problems.append("duplicate seq")
    if seqs != sorted(seqs):
        problems.append("seq not increasing")
    expected = list(range(seqs[0], seqs[0] + len(seqs)))
    if seqs != expected:
        problems.append("seq has gaps or wrong start")

    # links
    if entries[0]["prev_hash"] != "0" * 64:
        problems.append("bad first prev_hash")
    for i in range(1, len(entries)):
        if entries[i]["prev_hash"] != entries[i - 1]["hash"]:
            problems.append("broken link at %d" % i)

    # digests
    for i, e in enumerate(entries):
        if e["hash"] != digest(e):
            problems.append("bad digest at %d" % i)

    return problems


def valid(entries):
    return audit(entries) == []


def run():
    e1 = make_entry(1, "0" * 64, "x")
    e2 = make_entry(2, e1["hash"], "y")
    e3 = make_entry(3, e2["hash"], "z")
    good = [e1, e2, e3]
    print("good problems: %s" % audit(good))
    print("valid: %s" % valid(good))
    print("")
    # gap
    bad = [make_entry(1, "0" * 64, "x"),
           make_entry(3, e1["hash"], "y")]
    print("gap problems:")
    for p in audit(bad):
        print("  - %s" % p)
    print("")
    print("append-only means no gaps, duplicates or edits.")
    return 0


def selftest():
    e1 = make_entry(1, "0" * 64, "x")
    e2 = make_entry(2, e1["hash"], "y")
    good = [e1, e2]
    assert valid(good)
    assert audit(good) == []

    # duplicate seq
    bad = [make_entry(1, "0" * 64, "x"),
           make_entry(1, e1["hash"], "y")]
    assert not valid(bad)
    assert any("duplicate seq" in p for p in audit(bad))

    # gap
    bad2 = [make_entry(1, "0" * 64, "x"),
            make_entry(3, e1["hash"], "y")]
    assert not valid(bad2)
    assert any("gaps" in p for p in audit(bad2))

    # not increasing
    bad3 = [make_entry(2, "0" * 64, "x"),
            make_entry(1, "0" * 64, "y")]
    assert not valid(bad3)
    assert any("increasing" in p for p in audit(bad3))

    # bad digest
    bad4 = [dict(e) for e in good]
    bad4[0]["hash"] = "0" * 64
    assert not valid(bad4)

    # broken link
    bad5 = [dict(e) for e in good]
    bad5[1]["prev_hash"] = "f" * 64
    assert not valid(bad5)

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  seq gaps, duplicates, order")
    print("  links and digests")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/append_only_identity.py selftest && python3 - <<'PY'
p="tools/append_only_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/append_only_identity.py selftest && echo OK