#!/usr/bin/env python3
"""Ledger replay: apply entries and check final state.

A ledger can be replayed to rebuild state. This tool applies add/remove
entries in order and checks the final state digest.

  entry      seq, op (add/remove), key, value
  replay     apply entries in seq order, return state dict
  digest     sha256 of canonical sorted state
  verify     replayed digest == expected digest

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import json
import sys


def replay(entries):
    state = {}
    ordered = sorted(entries, key=lambda e: e["seq"])
    for e in ordered:
        if e["op"] == "add":
            state[e["key"]] = e["value"]
        elif e["op"] == "remove":
            state.pop(e["key"], None)
    return state


def state_digest(state):
    text = json.dumps(state, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def verify(entries, expected):
    return state_digest(replay(entries)) == expected


def run():
    entries = [
        {"seq": 1, "op": "add", "key": "a", "value": 1},
        {"seq": 2, "op": "add", "key": "b", "value": 2},
        {"seq": 3, "op": "remove", "key": "a", "value": None},
    ]
    st = replay(entries)
    print("replayed state: %s" % st)
    print("digest: %s" % state_digest(st))
    print("verify: %s" % verify(entries, state_digest(st)))
    print("")
    print("replay applies entries in seq order.")
    return 0


def selftest():
    entries = [
        {"seq": 1, "op": "add", "key": "a", "value": 1},
        {"seq": 2, "op": "add", "key": "b", "value": 2},
        {"seq": 3, "op": "remove", "key": "a", "value": None},
    ]
    st = replay(entries)
    assert st == {"b": 2}
    assert state_digest(st) == state_digest({"b": 2})

    # verify with expected
    d = state_digest({"b": 2})
    assert verify(entries, d)
    assert not verify(entries, "0" * 64)

    # out of order input still sorted
    entries2 = [
        {"seq": 2, "op": "add", "key": "x", "value": 9},
        {"seq": 1, "op": "add", "key": "y", "value": 8},
    ]
    assert replay(entries2) == {"x": 9, "y": 8}

    # remove missing key is no-op
    entries3 = [{"seq": 1, "op": "remove", "key": "nope", "value": None}]
    assert replay(entries3) == {}

    # empty
    assert replay([]) == {}
    assert state_digest({}) == state_digest({})

    # overwrite
    entries4 = [
        {"seq": 1, "op": "add", "key": "a", "value": 1},
        {"seq": 2, "op": "add", "key": "a", "value": 2},
    ]
    assert replay(entries4) == {"a": 2}

    print("selftest PASS")
    print("  add/remove in seq order")
    print("  digest and verify")
    print("  out-of-order input")
    print("  empty and overwrite")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/ledger_replay_identity.py selftest && python3 - <<'PY'
p="tools/ledger_replay_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/ledger_replay_identity.py selftest && echo OK