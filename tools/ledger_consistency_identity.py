#!/usr/bin/env python3
"""Ledger consistency: store, session, conversation, lineage.

A ledger record must carry a store id, belong to a valid session and
conversation, and link to an existing parent in its lineage. This tool
audits all of that.

  record     id, store_id, session_id, conversation_id, parent_id
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(records):
    problems = []
    ids = {r["id"] for r in records}

    # duplicate ids
    seen = set()
    for r in records:
        if r["id"] in seen:
            problems.append("duplicate id: %s" % r["id"])
        seen.add(r["id"])

    for r in records:
        if not r.get("store_id"):
            problems.append("missing store_id: %s" % r["id"])
        if not r.get("session_id"):
            problems.append("missing session_id: %s" % r["id"])
        if not r.get("conversation_id"):
            problems.append("missing conversation_id: %s" % r["id"])
        parent = r.get("parent_id")
        if parent is not None and parent not in ids:
            problems.append("broken lineage: %s -> %s"
                            % (r["id"], parent))
        if parent == r["id"]:
            problems.append("self lineage: %s" % r["id"])

    # session ownership: every session must map to a conversation.
    # Here we check that records sharing a session share a conversation.
    sessions = {}
    for r in records:
        sid = r.get("session_id")
        cid = r.get("conversation_id")
        if sid is None or cid is None:
            continue
        if sid in sessions and sessions[sid] != cid:
            problems.append("session conversation mismatch: %s" % sid)
        sessions[sid] = cid

    return problems


def valid(records):
    return audit(records) == []


def run():
    records = [
        {"id": "r1", "store_id": "s1", "session_id": "sess1",
         "conversation_id": "c1", "parent_id": None},
        {"id": "r2", "store_id": "s1", "session_id": "sess1",
         "conversation_id": "c1", "parent_id": "r1"},
        {"id": "r3", "store_id": "", "session_id": "sess1",
         "conversation_id": "c1", "parent_id": "missing"},  # bad store + lineage
        {"id": "r4", "store_id": "s1", "session_id": "sess2",
         "conversation_id": "c2", "parent_id": "r4"},       # self lineage
    ]
    print("problems:")
    for p in audit(records):
        print("  - %s" % p)
    print("valid: %s" % valid(records))
    print("")
    print("store, session, conversation and lineage must be consistent.")
    return 0


def selftest():
    good = [
        {"id": "r1", "store_id": "s1", "session_id": "sess1",
         "conversation_id": "c1", "parent_id": None},
        {"id": "r2", "store_id": "s1", "session_id": "sess1",
         "conversation_id": "c1", "parent_id": "r1"},
    ]
    assert valid(good)
    assert audit(good) == []

    # missing store_id
    bad = [{"id": "r1", "store_id": "", "session_id": "s",
            "conversation_id": "c", "parent_id": None}]
    assert not valid(bad)
    assert any("missing store_id" in p for p in audit(bad))

    # broken lineage
    bad2 = [{"id": "r1", "store_id": "s", "session_id": "sess",
             "conversation_id": "c", "parent_id": "nope"}]
    assert not valid(bad2)
    assert any("broken lineage" in p for p in audit(bad2))

    # self lineage
    bad3 = [{"id": "r1", "store_id": "s", "session_id": "sess",
             "conversation_id": "c", "parent_id": "r1"}]
    assert not valid(bad3)
    assert any("self lineage" in p for p in audit(bad3))

    # session conversation mismatch
    bad4 = [
        {"id": "r1", "store_id": "s", "session_id": "sess",
         "conversation_id": "c1", "parent_id": None},
        {"id": "r2", "store_id": "s", "session_id": "sess",
         "conversation_id": "c2", "parent_id": None},
    ]
    assert not valid(bad4)
    assert any("session conversation mismatch" in p for p in audit(bad4))

    # duplicate id
    bad5 = [
        {"id": "r1", "store_id": "s", "session_id": "sess",
         "conversation_id": "c", "parent_id": None},
        {"id": "r1", "store_id": "s", "session_id": "sess",
         "conversation_id": "c", "parent_id": None},
    ]
    assert not valid(bad5)
    assert any("duplicate id" in p for p in audit(bad5))

    # missing session/conversation
    bad6 = [{"id": "r1", "store_id": "s", "session_id": None,
             "conversation_id": None, "parent_id": None}]
    assert not valid(bad6)
    assert any("missing session_id" in p for p in audit(bad6))
    assert any("missing conversation_id" in p for p in audit(bad6))

    # empty
    assert valid([])
    assert audit([]) == []

    print("selftest PASS")
    print("  store, lineage, self lineage")
    print("  session mismatch, duplicate")
    print("  missing session/conversation, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/ledger_consistency_identity.py selftest && python3 - <<'PY'
p="tools/ledger_consistency_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/ledger_consistency_identity.py selftest && echo OK