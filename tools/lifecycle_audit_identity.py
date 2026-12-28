#!/usr/bin/env python3
"""Lifecycle audit: status changes with reason and actor.

A mutable status field hides history. This tool records each status
transition with a reason code, an actor, and a hash chain over entries.

  entry      one transition: status, reason, actor, seq, prev_hash, hash
  append     add a transition and link to the previous entry
  chain_ok   True if every entry links to the previous one
  gap        True if a sequence number is missing

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def entry_hash(status, reason, actor, seq, prev):
    data = "%s|%s|%s|%d|%s" % (status, reason, actor, seq, prev)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def make_entry(status, reason, actor, seq, prev):
    return {
        "status": status,
        "reason": reason,
        "actor": actor,
        "seq": seq,
        "prev_hash": prev,
        "hash": entry_hash(status, reason, actor, seq, prev),
    }


def append(log, status, reason, actor):
    if not log:
        prev = "0" * 64
        seq = 1
    else:
        prev = log[-1]["hash"]
        seq = log[-1]["seq"] + 1
    e = make_entry(status, reason, actor, seq, prev)
    log.append(e)
    return e


def chain_ok(log):
    if not log:
        return True
    if log[0]["prev_hash"] != "0" * 64:
        return False
    for i in range(1, len(log)):
        if log[i]["prev_hash"] != log[i - 1]["hash"]:
            return False
        if log[i]["seq"] != log[i - 1]["seq"] + 1:
            return False
    return True


def has_gap(log):
    seqs = [e["seq"] for e in log]
    if not seqs:
        return False
    return seqs != list(range(seqs[0], seqs[0] + len(seqs)))


def run():
    log = []
    append(log, "issued", "creation", "admin")
    append(log, "suspended", "fraud", "reviewer")
    append(log, "revoked", "confirmed", "admin")
    print("entries: %d" % len(log))
    print("chain ok: %s" % chain_ok(log))
    print("has gap: %s" % has_gap(log))
    print("")
    for e in log:
        print("  seq %d %-10s %-10s by %s"
              % (e["seq"], e["status"], e["reason"], e["actor"]))
    print("")
    # tamper
    log[1]["status"] = "active"
    print("after tamper, chain ok: %s" % chain_ok(log))
    return 0


def selftest():
    log = []
    e1 = append(log, "issued", "creation", "admin")
    e2 = append(log, "suspended", "fraud", "reviewer")
    assert len(log) == 2
    assert chain_ok(log)
    assert not has_gap(log)
    assert e2["prev_hash"] == e1["hash"]
    assert e2["seq"] == 2

    # tamper breaks chain
    log[1]["status"] = "active"
    assert not chain_ok(log)

    # gap detection
    log2 = []
    append(log2, "a", "r", "x")
    append(log2, "b", "r", "x")
    # remove middle by rebuilding with skip
    log3 = [log2[0], make_entry("c", "r", "x", 3, log2[0]["hash"])]
    assert has_gap(log3)

    # empty log
    assert chain_ok([])
    assert not has_gap([])

    print("selftest PASS")
    print("  append links entries")
    print("  chain_ok detects tamper")
    print("  gap detection")
    print("  empty log")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/lifecycle_audit_identity.py selftest && python3 - <<'PY'
p="tools/lifecycle_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/lifecycle_audit_identity.py selftest && echo OK