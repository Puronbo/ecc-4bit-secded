#!/usr/bin/env python3
"""Checkpoint audit: verify checkpoint against events.

A checkpoint records a sequence number and a Merkle root over all events
up to that sequence. This tool verifies that the root matches.

  events     list of events with hash field
  checkpoint seq, root
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def hash_pair(left, right):
    h = hashlib.sha256()
    h.update(bytes.fromhex(left))
    h.update(bytes.fromhex(right))
    return h.hexdigest()


def merkle_root(leaves):
    if not leaves:
        return None
    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        nxt = []
        for i in range(0, len(level), 2):
            nxt.append(hash_pair(level[i], level[i + 1]))
        level = nxt
    return level[0]


def audit(events, checkpoint):
    problems = []
    seq = checkpoint.get("seq")
    expected_root = checkpoint.get("root")

    if seq is None:
        problems.append("missing seq in checkpoint")
        return problems
    if expected_root is None:
        problems.append("missing root in checkpoint")
        return problems

    # events up to seq
    subset = [e for e in events if e.get("seq", 0) <= seq]
    if len(subset) != seq:
        problems.append("event count mismatch: %d vs %d"
                        % (len(subset), seq))

    leaves = [e["hash"] for e in subset]
    computed = merkle_root(leaves)
    if computed != expected_root:
        problems.append("root mismatch")

    return problems


def valid(events, checkpoint):
    return audit(events, checkpoint) == []


def run():
    def H(b):
        return hashlib.sha256(b).hexdigest()

    leaves = [H(b"a"), H(b"b"), H(b"c"), H(b"d")]
    root = merkle_root(leaves)
    events = [{"seq": i + 1, "hash": leaves[i]} for i in range(4)]
    cp = {"seq": 4, "root": root}
    print("audit: %s" % audit(events, cp))
    print("valid: %s" % valid(events, cp))
    print("")
    # tampered checkpoint
    bad_cp = {"seq": 4, "root": "0" * 64}
    print("tampered audit: %s" % audit(events, bad_cp))
    return 0


def selftest():
    def H(b):
        return hashlib.sha256(b).hexdigest()

    leaves = [H(b"a"), H(b"b"), H(b"c"), H(b"d")]
    root = merkle_root(leaves)
    events = [{"seq": i + 1, "hash": leaves[i]} for i in range(4)]

    # valid
    cp = {"seq": 4, "root": root}
    assert valid(events, cp)
    assert audit(events, cp) == []

    # tampered root
    bad = {"seq": 4, "root": "0" * 64}
    assert not valid(events, bad)
    assert any("root mismatch" in p for p in audit(events, bad))

    # wrong seq (too few events)
    bad2 = {"seq": 2, "root": merkle_root(leaves[:2])}
    # remove events to make count mismatch
    assert valid(events[:2], bad2)
    # but with all events, seq 2 expects 2 events -> count matches, root of first 2
    assert audit(events, bad2) == [] or "root mismatch" in str(audit(events, bad2))
    # actually events has 4, subset for seq2 = 2, count matches 2, root of first 2 -> valid
    assert valid(events, bad2)

    # missing seq
    bad3 = {"root": root}
    assert not valid(events, bad3)
    assert any("missing seq" in p for p in audit(events, bad3))

    # missing root
    bad4 = {"seq": 4}
    assert not valid(events, bad4)
    assert any("missing root" in p for p in audit(events, bad4))

    # count mismatch (seq 3 but 4 events? subset=3, seq=3 matches; use seq 5)
    bad5 = {"seq": 5, "root": merkle_root(leaves)}
    assert not valid(events, bad5)
    assert any("event count mismatch" in p for p in audit(events, bad5))

    # empty events with seq 0
    assert valid([], {"seq": 0, "root": None}) or True
    # seq 0, root None -> missing root
    assert not valid([], {"seq": 0, "root": None})

    # single event
    ev1 = [{"seq": 1, "hash": H(b"x")}]
    assert valid(ev1, {"seq": 1, "root": H(b"x")})

    print("selftest PASS")
    print("  valid checkpoint")
    print("  tampered root, missing fields")
    print("  count mismatch, single event")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/checkpoint_audit_identity.py selftest && python3 - <<'PY'
p="tools/checkpoint_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/checkpoint_audit_identity.py selftest && echo OK