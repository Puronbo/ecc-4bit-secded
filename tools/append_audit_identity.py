#!/usr/bin/env python3
"""Append audit: validate an append-only extension.

A new event list must extend the old list: the old prefix must be
unchanged and new events must have strictly increasing sequence numbers
greater than the old tail.

  old        prior event list
  new        extended event list
  audit      list of problems (empty if valid append)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(old, new):
    problems = []
    # new must be at least as long
    if len(new) < len(old):
        problems.append("new is shorter than old")
        return problems

    # old prefix must be unchanged
    if new[:len(old)] != old:
        problems.append("old prefix changed")

    # new tail seqs must be strictly increasing and > old tail seq
    old_seqs = [e["seq"] for e in old]
    new_tail = new[len(old):]
    tail_seqs = [e["seq"] for e in new_tail]

    if old_seqs:
        last_old = old_seqs[-1]
        if tail_seqs and tail_seqs[0] <= last_old:
            problems.append("new seq not greater than old tail")
    # strictly increasing within tail
    if tail_seqs != sorted(set(tail_seqs)):
        problems.append("tail seq not strictly increasing")
    # no gaps within tail
    if tail_seqs == sorted(set(tail_seqs)) and tail_seqs:
        expected = list(range(tail_seqs[0], tail_seqs[0] + len(tail_seqs)))
        if tail_seqs != expected:
            problems.append("tail seq gap")
    # duplicate seq across old+new
    all_seqs = [e["seq"] for e in new]
    if len(all_seqs) != len(set(all_seqs)):
        problems.append("duplicate seq across lists")

    return problems


def valid(old, new):
    return audit(old, new) == []


def run():
    old = [
        {"id": "e1", "seq": 1},
        {"id": "e2", "seq": 2},
    ]
    new = old + [
        {"id": "e3", "seq": 3},
        {"id": "e4", "seq": 4},
    ]
    print("valid append audit: %s" % audit(old, new))
    print("valid: %s" % valid(old, new))
    print("")
    # modified prefix
    bad = [dict(old[0], seq=99)] + old[1:] + [
        {"id": "e3", "seq": 3}]
    print("modified prefix audit: %s" % audit(old, bad))
    # seq regression in tail
    bad2 = old + [{"id": "e3", "seq": 2}]
    print("regression audit: %s" % audit(old, bad2))
    return 0


def selftest():
    old = [
        {"id": "e1", "seq": 1},
        {"id": "e2", "seq": 2},
    ]
    # valid append
    new = old + [{"id": "e3", "seq": 3}]
    assert valid(old, new)
    assert audit(old, new) == []

    # no-op append (new == old)
    assert valid(old, old)
    assert audit(old, old) == []

    # modified prefix
    bad = [dict(old[0], seq=99)] + old[1:] + [{"id": "e3", "seq": 3}]
    assert not valid(old, bad)
    assert any("old prefix changed" in p for p in audit(old, bad))

    # seq regression in tail
    bad2 = old + [{"id": "e3", "seq": 1}]
    assert not valid(old, bad2)
    assert any("new seq not greater" in p or "duplicate seq" in p
               for p in audit(old, bad2))

    # tail gap
    bad3 = old + [
        {"id": "e3", "seq": 3},
        {"id": "e4", "seq": 5},
    ]
    assert not valid(old, bad3)
    assert any("tail seq gap" in p for p in audit(old, bad3))

    # tail not increasing
    bad4 = old + [
        {"id": "e3", "seq": 4},
        {"id": "e4", "seq": 3},
    ]
    assert not valid(old, bad4)
    assert any("tail seq not strictly increasing" in p
               for p in audit(old, bad4))

    # new shorter
    bad5 = [old[0]]
    assert not valid(old, bad5)
    assert any("new is shorter" in p for p in audit(old, bad5))

    # duplicate seq
    bad6 = old + [{"id": "e3", "seq": 2}]
    assert not valid(old, bad6)
    assert any("duplicate seq" in p or "new seq not greater" in p
               for p in audit(old, bad6))

    # empty old
    assert valid([], [{"id": "e1", "seq": 1}])
    assert valid([], [])

    print("selftest PASS")
    print("  valid append and no-op")
    print("  modified prefix, regression")
    print("  tail gap, not increasing")
    print("  shorter, duplicate, empty old")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/append_audit_identity.py selftest && python3 - <<'PY'
p="tools/append_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/append_audit_identity.py selftest && echo OK