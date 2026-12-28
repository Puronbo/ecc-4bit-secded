#!/usr/bin/env python3
"""Event chain: sequence, links, duplicate ids and replay.

A ledger event chain must have unique ids, contiguous sequence numbers,
valid links and matching digests. This tool audits all four.

  event      id, seq, prev_hash, payload, hash
  digest     sha256 of id + seq + prev_hash + payload
  audit      returns list of problems
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def digest(ev):
    data = "%s|%d|%s|%s" % (ev["id"], ev["seq"], ev["prev_hash"],
                             ev["payload"])
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def make_event(eid, seq, prev, payload):
    e = {"id": eid, "seq": seq, "prev_hash": prev, "payload": payload}
    e["hash"] = digest(e)
    return e


def audit(events):
    problems = []
    if not events:
        return problems

    # duplicate ids
    seen_ids = set()
    for e in events:
        if e["id"] in seen_ids:
            problems.append("duplicate id: %s" % e["id"])
        seen_ids.add(e["id"])

    # sequence contiguity
    seqs = [e["seq"] for e in events]
    if seqs != list(range(seqs[0], seqs[0] + len(seqs))):
        problems.append("sequence not contiguous")

    # duplicate seqs
    if len(set(seqs)) != len(seqs):
        problems.append("duplicate seq")

    # links and digests
    if events[0]["prev_hash"] != "0" * 64:
        problems.append("bad first prev_hash")
    for i in range(1, len(events)):
        if events[i]["prev_hash"] != events[i - 1]["hash"]:
            problems.append("broken link at %d" % i)
    for i, e in enumerate(events):
        if e["hash"] != digest(e):
            problems.append("bad digest at %d" % i)

    return problems


def valid(events):
    return audit(events) == []


def run():
    e1 = make_event("a", 1, "0" * 64, "x")
    e2 = make_event("b", 2, e1["hash"], "y")
    e3 = make_event("c", 3, e2["hash"], "z")
    good = [e1, e2, e3]
    print("good chain problems: %s" % audit(good))
    print("valid: %s" % valid(good))
    print("")
    # duplicate id
    bad = [make_event("a", 1, "0" * 64, "x"),
           make_event("a", 2, "0" * 64, "y")]
    print("duplicate id problems:")
    for p in audit(bad):
        print("  - %s" % p)
    print("")
    print("unique ids, contiguous seqs, valid links and digests.")
    return 0


def selftest():
    e1 = make_event("a", 1, "0" * 64, "x")
    e2 = make_event("b", 2, e1["hash"], "y")
    good = [e1, e2]
    assert valid(good)
    assert audit(good) == []

    # duplicate id
    bad = [make_event("a", 1, "0" * 64, "x"),
           make_event("a", 2, e1["hash"], "y")]
    assert not valid(bad)
    assert any("duplicate id" in p for p in audit(bad))

    # gap in seq
    bad2 = [make_event("a", 1, "0" * 64, "x"),
            make_event("b", 3, e1["hash"], "y")]
    assert not valid(bad2)
    assert any("contiguous" in p for p in audit(bad2))

    # broken link
    bad3 = [dict(e) for e in good]
    bad3[1]["prev_hash"] = "f" * 64
    assert not valid(bad3)

    # bad digest
    bad4 = [dict(e) for e in good]
    bad4[0]["hash"] = "0" * 64
    assert not valid(bad4)

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  unique ids, contiguous seqs")
    print("  links and digests")
    print("  empty chain")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/event_chain_identity.py selftest && python3 - <<'PY'
p="tools/event_chain_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/event_chain_identity.py selftest && echo OK