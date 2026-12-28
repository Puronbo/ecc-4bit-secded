#!/usr/bin/env python3
"""Order audit: event sequence and timestamp order.

Events must carry strictly increasing sequence numbers and non-decreasing
timestamps. This tool audits gaps, duplicates and out-of-order events.

  event      id, seq, time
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

    # duplicate seq
    seen_seq = set()
    for e in events:
        if e["seq"] in seen_seq:
            problems.append("duplicate seq: %s" % e["seq"])
        seen_seq.add(e["seq"])

    # duplicate id
    seen_id = set()
    for e in events:
        if e["id"] in seen_id:
            problems.append("duplicate id: %s" % e["id"])
        seen_id.add(e["id"])

    # sequence strictly increasing in given order
    seqs = [e["seq"] for e in events]
    if seqs != sorted(set(seqs)):
        problems.append("seq not strictly increasing")

    # timestamps non-decreasing
    times = [e["time"] for e in events]
    if times != sorted(times):
        problems.append("time not non-decreasing")

    # gap detection (seq should be consecutive from first)
    if seqs == sorted(set(seqs)) and len(seqs) > 0:
        expected = list(range(seqs[0], seqs[0] + len(seqs)))
        if seqs != expected:
            problems.append("seq gap")

    return problems


def valid(events):
    return audit(events) == []


def run():
    events = [
        {"id": "e1", "seq": 1, "time": 10},
        {"id": "e2", "seq": 2, "time": 20},
        {"id": "e3", "seq": 4, "time": 15},   # gap + time regression
        {"id": "e1", "seq": 5, "time": 30},   # duplicate id
    ]
    print("problems:")
    for p in audit(events):
        print("  - %s" % p)
    print("valid: %s" % valid(events))
    print("")
    print("seq must be strictly increasing; time non-decreasing.")
    return 0


def selftest():
    good = [
        {"id": "e1", "seq": 1, "time": 10},
        {"id": "e2", "seq": 2, "time": 20},
        {"id": "e3", "seq": 3, "time": 20},
    ]
    assert valid(good)
    assert audit(good) == []

    # gap
    gap = [
        {"id": "e1", "seq": 1, "time": 10},
        {"id": "e2", "seq": 3, "time": 20},
    ]
    assert not valid(gap)
    assert any("seq gap" in p for p in audit(gap))

    # duplicate seq
    dupseq = [
        {"id": "e1", "seq": 1, "time": 10},
        {"id": "e2", "seq": 1, "time": 20},
    ]
    assert not valid(dupseq)
    assert any("duplicate seq" in p for p in audit(dupseq))

    # duplicate id
    dupid = [
        {"id": "e1", "seq": 1, "time": 10},
        {"id": "e1", "seq": 2, "time": 20},
    ]
    assert not valid(dupid)
    assert any("duplicate id" in p for p in audit(dupid))

    # time regression
    badtime = [
        {"id": "e1", "seq": 1, "time": 20},
        {"id": "e2", "seq": 2, "time": 10},
    ]
    assert not valid(badtime)
    assert any("time not non-decreasing" in p for p in audit(badtime))

    # seq not increasing (reorder)
    badseq = [
        {"id": "e1", "seq": 2, "time": 10},
        {"id": "e2", "seq": 1, "time": 20},
    ]
    assert not valid(badseq)
    assert any("seq not strictly increasing" in p for p in audit(badseq))

    # empty
    assert valid([])
    assert audit([]) == []

    # single
    assert valid([{"id": "e1", "seq": 1, "time": 5}])

    print("selftest PASS")
    print("  gap, duplicate seq/id")
    print("  time regression, seq order")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/order_audit_identity.py selftest && python3 - <<'PY'
p="tools/order_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/order_audit_identity.py selftest && echo OK