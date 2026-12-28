#!/usr/bin/env python3
"""JSONL chain: parse and audit a JSONL ledger.

Each line is a JSON event. This tool parses them, then audits ordering,
hash links, duplicate ids and tampering.

  parse      list of events from JSONL text
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import json
import sys


def parse(text):
    events = []
    for i, line in enumerate(text.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            events.append({"_parse_error": i, "_raw": line})
    return events


def compute_hash(payload, prev_hash):
    h = hashlib.sha256()
    h.update((prev_hash or "").encode("ascii"))
    h.update(b"|")
    h.update(payload.encode("ascii"))
    return h.hexdigest()


def audit_events(events):
    problems = []
    if not events:
        return problems

    # parse errors
    for e in events:
        if "_parse_error" in e:
            problems.append("parse error on line %d" % e["_parse_error"])
    # if any parse error, stop further checks
    if any("_parse_error" in e for e in events):
        return problems

    seen_ids = set()
    for i, e in enumerate(events):
        eid = e.get("id")
        if eid in seen_ids:
            problems.append("duplicate id: %s" % eid)
        seen_ids.add(eid)

        expected = compute_hash(e.get("payload", ""), e.get("prev_hash"))
        if e.get("hash") != expected:
            problems.append("hash mismatch: %s" % eid)

        if i > 0 and e.get("prev_hash") != events[i - 1].get("hash"):
            problems.append("broken link: %s" % eid)

    return problems


def audit_text(text):
    events = parse(text)
    return audit_events(events)


def valid_text(text):
    return audit_text(text) == []


def run():
    import json as _json
    e1 = {"id": "e1", "prev_hash": None, "payload": "first", "hash": None}
    e1["hash"] = compute_hash(e1["payload"], e1["prev_hash"])
    e2 = {"id": "e2", "prev_hash": e1["hash"], "payload": "second", "hash": None}
    e2["hash"] = compute_hash(e2["payload"], e2["prev_hash"])
    text = "\n".join(_json.dumps(e) for e in (e1, e2))
    print("text audit: %s" % audit_text(text))
    print("valid: %s" % valid_text(text))
    print("")
    # malformed
    bad_text = text + "\n{bad json"
    print("bad text audit: %s" % audit_text(bad_text))
    return 0


def selftest():
    import json as _json

    def make(payloads):
        events = []
        prev = None
        for i, p in enumerate(payloads):
            e = {"id": "e%d" % (i + 1), "prev_hash": prev,
                 "payload": p, "hash": None}
            e["hash"] = compute_hash(p, prev)
            events.append(e)
            prev = e["hash"]
        return events

    events = make(["a", "b"])
    text = "\n".join(_json.dumps(e) for e in events)
    assert audit_text(text) == []
    assert valid_text(text)

    # parse error
    bad = text + "\n{not json"
    probs = audit_text(bad)
    assert any("parse error" in p for p in probs)

    # hash mismatch
    events2 = make(["a", "b"])
    events2[1]["hash"] = "0" * 64
    text2 = "\n".join(_json.dumps(e) for e in events2)
    probs2 = audit_text(text2)
    assert any("hash mismatch" in p for p in probs2)

    # broken link
    events3 = make(["a", "b"])
    events3[1]["prev_hash"] = "0" * 64
    events3[1]["hash"] = compute_hash("b", "0" * 64)
    text3 = "\n".join(_json.dumps(e) for e in events3)
    probs3 = audit_text(text3)
    assert any("broken link" in p for p in probs3)

    # duplicate id
    events4 = make(["a", "b"])
    events4[1]["id"] = events4[0]["id"]
    events4[1]["hash"] = compute_hash("b", events4[0]["hash"])
    text4 = "\n".join(_json.dumps(e) for e in events4)
    probs4 = audit_text(text4)
    assert any("duplicate id" in p for p in probs4)

    # empty text
    assert audit_text("") == []
    assert valid_text("")

    # blank lines ignored
    assert audit_text("\n\n") == []

    print("selftest PASS")
    print("  parse, hash, link")
    print("  duplicate id, empty")
    print("  parse error")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/jsonl_chain_identity.py selftest && python3 - <<'PY'
p="tools/jsonl_chain_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/jsonl_chain_identity.py selftest && echo OK