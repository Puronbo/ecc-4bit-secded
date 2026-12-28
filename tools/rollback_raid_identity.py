#!/usr/bin/env python3
"""Rollback raid: try to backdate a repaired state.

A repaired state must not be rewritten in place. This tool models a
state log with timestamps and hashes. An in-place edit breaks the chain.
A compensation entry keeps the chain valid.

  state      an entry: value, time, prev_hash, hash
  append     add a new state
  backdate   rewrite an old entry in place (breaks the chain)
  compensate append a compensating entry (keeps the chain)
  chain_ok   True if every entry links to the previous one

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def h(value, time, prev):
    data = "%s|%d|%s" % (value, time, prev)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def make_entry(value, time, prev):
    return {"value": value, "time": time, "prev_hash": prev,
            "hash": h(value, time, prev)}


def append(log, value, time):
    prev = log[-1]["hash"] if log else "0" * 64
    e = make_entry(value, time, prev)
    log.append(e)
    return e


def backdate(log, idx, new_value, new_time):
    # Rewrite an entry in place. Breaks links for later entries.
    log[idx]["value"] = new_value
    log[idx]["time"] = new_time
    log[idx]["hash"] = h(new_value, new_time, log[idx]["prev_hash"])


def compensate(log, value, time):
    # Append a compensating entry instead of editing.
    return append(log, "compensate:" + value, time)


def chain_ok(log):
    if not log:
        return True
    if log[0]["prev_hash"] != "0" * 64:
        return False
    for i in range(1, len(log)):
        if log[i]["prev_hash"] != log[i - 1]["hash"]:
            return False
    # recompute hashes
    for i, e in enumerate(log):
        prev = log[i - 1]["hash"] if i > 0 else "0" * 64
        if e["hash"] != h(e["value"], e["time"], prev):
            return False
    return True


def run():
    log = []
    append(log, "v1", 10)
    append(log, "v2", 20)
    append(log, "v3", 30)
    print("entries: %d, chain ok: %s" % (len(log), chain_ok(log)))
    print("")
    # backdate attempt
    backdate(log, 1, "vX", 15)
    print("after backdate of entry 1: chain ok = %s" % chain_ok(log))
    print("")
    # compensation keeps chain
    log2 = []
    append(log2, "v1", 10)
    append(log2, "v2", 20)
    compensate(log2, "v2", 25)
    print("after compensation: entries %d, chain ok = %s"
          % (len(log2), chain_ok(log2)))
    print("")
    print("repair should be a new entry, not an in-place edit.")
    return 0


def selftest():
    log = []
    append(log, "a", 1)
    append(log, "b", 2)
    append(log, "c", 3)
    assert chain_ok(log)
    assert len(log) == 3

    # backdate breaks chain
    backdate(log, 1, "x", 1)
    assert not chain_ok(log)

    # compensation keeps chain
    log2 = []
    append(log2, "a", 1)
    append(log2, "b", 2)
    compensate(log2, "b", 3)
    assert chain_ok(log2)
    assert len(log2) == 3
    assert log2[2]["value"].startswith("compensate:")

    # empty log
    assert chain_ok([])

    # append returns entry
    e = append([], "z", 5)
    assert e["value"] == "z"

    print("selftest PASS")
    print("  append builds chain")
    print("  backdate breaks chain")
    print("  compensate keeps chain")
    print("  empty log valid")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/rollback_raid_identity.py selftest && python3 - <<'PY'
p="tools/rollback_raid_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/rollback_raid_identity.py selftest && echo OK