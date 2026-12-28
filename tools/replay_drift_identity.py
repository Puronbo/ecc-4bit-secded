#!/usr/bin/env python3
"""Replay drift: UID matching vs identity-tuple matching.

Reordered, duplicated or rewritten rows can make UID matching and
identity-tuple matching disagree. This tool compares the two methods on a
fixture and reports drift.

  row        id, uid, value, time
  by_uid     match rows by occurrence uid
  by_tuple   match rows by (value, time)
  drift      rows where the two methods disagree
  counts     matched, missing, extra

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


EXPECTED = [
    {"id": "e1", "uid": "u1", "value": "a", "time": 1},
    {"id": "e2", "uid": "u2", "value": "b", "time": 2},
    {"id": "e3", "uid": "u3", "value": "c", "time": 3},
]

ACTUAL = [
    {"id": "a1", "uid": "u1", "value": "a", "time": 1},
    {"id": "a2", "uid": "u2", "value": "b", "time": 9},   # rewritten time
    {"id": "a3", "uid": "u9", "value": "c", "time": 3},   # new uid
    {"id": "a4", "uid": None, "value": "d", "time": 4},   # unbound
]


def by_uid(expected, actual):
    exp = {r["uid"]: r for r in expected if r.get("uid")}
    act = {r["uid"]: r for r in actual if r.get("uid")}
    matched = [u for u in exp if u in act]
    missing = [u for u in exp if u not in act]
    extra = [u for u in act if u not in exp]
    return {"matched": matched, "missing": missing, "extra": extra}


def by_tuple(expected, actual):
    exp = {(r["value"], r["time"]) for r in expected}
    act = {(r["value"], r["time"]) for r in actual}
    matched = exp & act
    missing = exp - act
    extra = act - exp
    return {"matched": matched, "missing": missing, "extra": extra}


def drift_count(expected, actual):
    # rows (by expected index) where uid-presence and tuple-presence differ
    count = 0
    for e in expected:
        in_uid = e["uid"] in {r["uid"] for r in actual if r.get("uid")}
        in_tuple = (e["value"], e["time"]) in \
            {(r["value"], r["time"]) for r in actual}
        if in_uid != in_tuple:
            count += 1
    return count


def run():
    u = by_uid(EXPECTED, ACTUAL)
    t = by_tuple(EXPECTED, ACTUAL)
    print("by uid:    matched %d, missing %d, extra %d"
          % (len(u["matched"]), len(u["missing"]), len(u["extra"])))
    print("by tuple:  matched %d, missing %d, extra %d"
          % (len(t["matched"]), len(t["missing"]), len(t["extra"])))
    print("drift rows: %d" % drift_count(EXPECTED, ACTUAL))
    print("")
    print("uid matching and tuple matching can disagree after rewrite.")
    return 0


def selftest():
    exp = [
        {"id": "e1", "uid": "u1", "value": "a", "time": 1},
        {"id": "e2", "uid": "u2", "value": "b", "time": 2},
    ]
    act = [
        {"id": "a1", "uid": "u1", "value": "a", "time": 1},
        {"id": "a2", "uid": "u2", "value": "b", "time": 2},
    ]
    u = by_uid(exp, act)
    t = by_tuple(exp, act)
    assert len(u["matched"]) == 2
    assert len(t["matched"]) == 2
    assert drift_count(exp, act) == 0

    # rewritten time causes drift
    act2 = [
        {"id": "a1", "uid": "u1", "value": "a", "time": 1},
        {"id": "a2", "uid": "u2", "value": "b", "time": 9},
    ]
    assert drift_count(exp, act2) == 1

    # empty
    assert by_uid([], [])["matched"] == []
    assert by_tuple([], [])["matched"] == set()
    assert drift_count([], []) == 0

    # extra uid
    act3 = [
        {"id": "a1", "uid": "u1", "value": "a", "time": 1},
        {"id": "a2", "uid": "u2", "value": "b", "time": 2},
        {"id": "a3", "uid": "u9", "value": "z", "time": 9},
    ]
    u3 = by_uid(exp, act3)
    assert "u9" in u3["extra"]

    print("selftest PASS")
    print("  by_uid and by_tuple counts")
    print("  drift detection")
    print("  empty and extra")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/replay_drift_identity.py selftest && python3 - <<'PY'
p="tools/replay_drift_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/replay_drift_identity.py selftest && echo OK