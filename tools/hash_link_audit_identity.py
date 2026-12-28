#!/usr/bin/env python3
"""Hash link audit: hash-chained events.

Events form a hash chain: each event's prev_hash must equal the prior
event's hash, and each hash must match. This tool audits gaps, duplicates,
forks and tampering.

  event      id, prev_hash, hash, payload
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

    # genesis check
    if events[0].get("prev_hash") not in (None, "", "genesis"):
        problems.append("bad genesis prev_hash")

    seen_ids = set()
    prev_hashes = {}  # prev_hash -> count (fork detection)
    prev = events[0].get("prev_hash")
    for i, e in enumerate(events):
        if e["id"] in seen_ids:
            problems.append("duplicate id: %s" % e["id"])
        seen_ids.add(e["id"])

        expected = compute_hash(e["payload"], e.get("prev_hash"))
        if e.get("hash") != expected:
            problems.append("hash mismatch: %s" % e["id"])

        if i > 0 and e.get("prev_hash") != events[i - 1].get("hash"):
            problems.append("broken link: %s" % e["id"])

        # fork: two events share the same prev_hash
        ph = e.get("prev_hash")
        prev_hashes[ph] = prev_hashes.get(ph, 0) + 1

    for ph, count in prev_hashes.items():
        if count > 1 and ph is not None:
            problems.append("fork at prev_hash: %s" % ph[:8])

    return problems


def valid(events):
    return audit(events) == []


def run():
    # build a valid chain
    e1 = {"id": "e1", "prev_hash": None,
          "payload": "first", "hash": None}
    e1["hash"] = compute_hash(e1["payload"], e1["prev_hash"])
    e2 = {"id": "e2", "prev_hash": e1["hash"],
          "payload": "second", "hash": None}
    e2["hash"] = compute_hash(e2["payload"], e2["prev_hash"])
    chain = [e1, e2]
    print("valid chain audit: %s" % audit(chain))
    print("valid: %s" % valid(chain))
    print("")
    # tampered
    bad = [dict(e1), dict(e2)]
    bad[1]["payload"] = "tampered"
    print("tampered audit: %s" % audit(bad))
    print("")
    print("each hash must link to the prior event.")
    return 0


def selftest():
    def make_chain(payloads):
        events = []
        prev = None
        for i, p in enumerate(payloads):
            e = {"id": "e%d" % (i + 1), "prev_hash": prev,
                 "payload": p, "hash": None}
            e["hash"] = compute_hash(p, prev)
            events.append(e)
            prev = e["hash"]
        return events

    chain = make_chain(["a", "b", "c"])
    assert valid(chain)
    assert audit(chain) == []

    # tampered hash
    bad = make_chain(["a", "b", "c"])
    bad[1]["hash"] = "0" * 64
    assert not valid(bad)
    assert any("hash mismatch" in p for p in audit(bad))

    # broken link
    bad2 = make_chain(["a", "b", "c"])
    bad2[2]["prev_hash"] = "0" * 64
    bad2[2]["hash"] = compute_hash("c", "0" * 64)
    assert not valid(bad2)
    assert any("broken link" in p for p in audit(bad2))

    # duplicate id
    bad3 = make_chain(["a", "b"])
    bad3[1]["id"] = bad3[0]["id"]
    bad3[1]["hash"] = compute_hash("b", bad3[0]["hash"])
    assert not valid(bad3)
    assert any("duplicate id" in p for p in audit(bad3))

    # empty
    assert valid([])
    assert audit([]) == []

    # single event
    single = make_chain(["x"])
    assert valid(single)

    print("selftest PASS")
    print("  valid chain")
    print("  tampered, broken link")
    print("  duplicate id, empty, single")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/hash_link_audit_identity.py selftest && python3 - <<'PY'
p="tools/hash_link_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/hash_link_audit_identity.py selftest && echo OK