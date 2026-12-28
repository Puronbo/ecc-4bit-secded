#!/usr/bin/env python3
"""Continuity audit: unbroken chain continuity.

A chain is continuous when sequence numbers are consecutive, each event
links to the prior, and there are no gaps or duplicates. This tool audits
all of that.

  event      id, seq, prev_id (or None for first)
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(events):
    problems = []
    if not events:
        return problems

    # first event must have no prev
    if events[0].get("prev_id") is not None:
        problems.append("first event has prev_id")

    seen_ids = set()
    seen_seqs = set()
    for i, e in enumerate(events):
        eid = e["id"]
        if eid in seen_ids:
            problems.append("duplicate id: %s" % eid)
        seen_ids.add(eid)
        seq = e["seq"]
        if seq in seen_seqs:
            problems.append("duplicate seq: %s" % seq)
        seen_seqs.add(seq)

        if i > 0:
            if e.get("prev_id") != events[i - 1]["id"]:
                problems.append("broken continuity: %s" % eid)

    # consecutive seqs
    seqs = [e["seq"] for e in events]
    if seqs == sorted(set(seqs)):
        expected = list(range(seqs[0], seqs[0] + len(seqs)))
        if seqs != expected:
            problems.append("seq gap")

    return problems


def valid(events):
    return audit(events) == []


def run():
    events = [
        {"id": "e1", "seq": 1, "prev_id": None},
        {"id": "e2", "seq": 2, "prev_id": "e1"},
        {"id": "e4", "seq": 4, "prev_id": "e2"},   # gap
        {"id": "e3", "seq": 3, "prev_id": "e1"},   # broken link + dup seq? no
    ]
    print("problems:")
    for p in audit(events):
        print("  - %s" % p)
    print("valid: %s" % valid(events))
    print("")
    print("sequence must be consecutive and linked.")
    return 0


def selftest():
    good = [
        {"id": "e1", "seq": 1, "prev_id": None},
        {"id": "e2", "seq": 2, "prev_id": "e1"},
        {"id": "e3", "seq": 3, "prev_id": "e2"},
    ]
    assert valid(good)
    assert audit(good) == []

    # gap
    gap = [
        {"id": "e1", "seq": 1, "prev_id": None},
        {"id": "e2", "seq": 3, "prev_id": "e1"},
    ]
    assert not valid(gap)
    assert any("seq gap" in p for p in audit(gap))

    # broken continuity
    broken = [
        {"id": "e1", "seq": 1, "prev_id": None},
        {"id": "e2", "seq": 2, "prev_id": "nope"},
    ]
    assert not valid(broken)
    assert any("broken continuity" in p for p in audit(broken))

    # duplicate id
    dup = [
        {"id": "e1", "seq": 1, "prev_id": None},
        {"id": "e1", "seq": 2, "prev_id": "e1"},
    ]
    assert not valid(dup)
    assert any("duplicate id" in p for p in audit(dup))

    # duplicate seq
    dupseq = [
        {"id": "e1", "seq": 1, "prev_id": None},
        {"id": "e2", "seq": 1, "prev_id": "e1"},
    ]
    assert not valid(dupseq)
    assert any("duplicate seq" in p for p in audit(dupseq))

    # first has prev
    badfirst = [{"id": "e1", "seq": 1, "prev_id": "x"}]
    assert not valid(badfirst)
    assert any("first event has prev_id" in p for p in audit(badfirst))

    # empty
    assert valid([])
    assert audit([]) == []

    # single
    assert valid([{"id": "e1", "seq": 1, "prev_id": None}])

    print("selftest PASS")
    print("  gap, broken continuity")
    print("  duplicate id/seq, first prev")
    print("  empty, single")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/continuity_audit_identity.py selftest && python3 - <<'PY'
p="tools/continuity_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/continuity_audit_identity.py selftest && echo OK