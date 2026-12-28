#!/usr/bin/env python3
"""Tamper audit: detect altered or removed events.

Recompute each event's hash from its payload and previous hash. Flag
mismatches, missing sequence numbers and appended garbage.

  event      id, seq, prev_hash, hash, payload
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import sys


def compute_hash(payload, prev_hash):
    h = hashlib.sha256()
    h.update((prev_hash or "").encode("ascii"))
    h.update(b"|")
    h.update(payload.encode("ascii"))
    return h.hexdigest()


def audit(events):
    problems = []
    if not events:
        return problems

    # first prev must be None/genesis
    if events[0].get("prev_hash") not in (None, "", "genesis"):
        problems.append("bad genesis")

    seen_seq = set()
    for i, e in enumerate(events):
        eid = e["id"]
        seq = e["seq"]
        if seq in seen_seq:
            problems.append("duplicate seq: %s" % eid)
        seen_seq.add(seq)

        expected = compute_hash(e["payload"], e.get("prev_hash"))
        if e.get("hash") != expected:
            problems.append("tampered hash: %s" % eid)

        if i > 0 and e.get("prev_hash") != events[i - 1].get("hash"):
            problems.append("removed/inserted event: %s" % eid)

    # seq continuity
    seqs = sorted(seen_seq)
    if seqs:
        expected = list(range(seqs[0], seqs[0] + len(seqs)))
        if seqs != expected:
            problems.append("seq gap or extra")

    return problems


def valid(events):
    return audit(events) == []


def run():
    def make(payloads):
        events = []
        prev = None
        for i, p in enumerate(payloads):
            e = {"id": "e%d" % (i + 1), "seq": i + 1,
                 "prev_hash": prev, "payload": p, "hash": None}
            e["hash"] = compute_hash(p, prev)
            events.append(e)
            prev = e["hash"]
        return events

    chain = make(["a", "b", "c"])
    print("clean audit: %s" % audit(chain))
    print("valid: %s" % valid(chain))
    print("")
    # tamper payload
    bad = make(["a", "b", "c"])
    bad[1]["payload"] = "X"
    print("tampered audit: %s" % audit(bad))
    # remove middle
    bad2 = [chain[0], chain[2]]
    bad2[1]["seq"] = 2
    bad2[1]["prev_hash"] = chain[0]["hash"]
    bad2[1]["hash"] = compute_hash("c", chain[0]["hash"])
    print("removed audit: %s" % audit(bad2))
    return 0


def selftest():
    def make(payloads):
        events = []
        prev = None
        for i, p in enumerate(payloads):
            e = {"id": "e%d" % (i + 1), "seq": i + 1,
                 "prev_hash": prev, "payload": p, "hash": None}
            e["hash"] = compute_hash(p, prev)
            events.append(e)
            prev = e["hash"]
        return events

    chain = make(["a", "b", "c"])
    assert valid(chain)
    assert audit(chain) == []

    # tampered hash
    bad = make(["a", "b", "c"])
    bad[1]["hash"] = "0" * 64
    assert not valid(bad)
    assert any("tampered hash" in p for p in audit(bad))

    # tampered payload (hash no longer matches)
    bad2 = make(["a", "b", "c"])
    bad2[1]["payload"] = "X"
    assert not valid(bad2)
    assert any("tampered hash" in p for p in audit(bad2))

    # removed event (seq gap)
    bad3 = [chain[0], chain[2]]
    bad3[1]["seq"] = 2
    bad3[1]["prev_hash"] = chain[0]["hash"]
    bad3[1]["hash"] = compute_hash("c", chain[0]["hash"])
    assert not valid(bad3)
    assert any("seq gap or extra" in p or "removed/inserted" in p
               for p in audit(bad3))

    # duplicate seq
    bad4 = make(["a", "b"])
    bad4[1]["seq"] = 1
    bad4[1]["hash"] = compute_hash("b", bad4[0]["hash"])
    assert not valid(bad4)
    assert any("duplicate seq" in p for p in audit(bad4))

    # bad genesis
    bad5 = make(["a"])
    bad5[0]["prev_hash"] = "x"
    bad5[0]["hash"] = compute_hash("a", "x")
    assert not valid(bad5)
    assert any("bad genesis" in p for p in audit(bad5))

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  tampered hash/payload")
    print("  removed event, duplicate seq")
    print("  bad genesis, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/tamper_audit_identity.py selftest && python3 - <<'PY'
p="tools/tamper_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/tamper_audit_identity.py selftest && echo OK