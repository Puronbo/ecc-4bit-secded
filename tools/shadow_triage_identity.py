#!/usr/bin/env python3
"""Shadow triage: UID vs content disagreement.

A shadow run compares UID-based and content-based decisions. This tool
groups mismatches and reports gate metrics.

  decision   id, uid_result, content_result, evidence
  mismatch   uid_result != content_result
  groups     mismatches grouped by (uid_result, content_result)
  metrics    total, mismatches, agreement rate

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def is_mismatch(d):
    return d["uid_result"] != d["content_result"]


def mismatches(decisions):
    return [d for d in decisions if is_mismatch(d)]


def groups(decisions):
    result = {}
    for d in mismatches(decisions):
        key = (d["uid_result"], d["content_result"])
        result.setdefault(key, []).append(d["id"])
    return result


def metrics(decisions):
    total = len(decisions)
    mm = len(mismatches(decisions))
    agree = total - mm
    rate = (agree / total) if total else 1.0
    return {"total": total, "mismatches": mm,
            "agreement_rate": rate}


def run():
    decisions = [
        {"id": "d1", "uid_result": "allow", "content_result": "allow",
         "evidence": "ok"},
        {"id": "d2", "uid_result": "allow", "content_result": "deny",
         "evidence": "uid newer"},
        {"id": "d3", "uid_result": "deny", "content_result": "allow",
         "evidence": "content stale"},
        {"id": "d4", "uid_result": "deny", "content_result": "deny",
         "evidence": "both deny"},
    ]
    m = metrics(decisions)
    print("total: %d, mismatches: %d, agreement: %.0f%%"
          % (m["total"], m["mismatches"], m["agreement_rate"] * 100))
    print("groups:")
    for key, ids in groups(decisions).items():
        print("  %s -> %s: %s" % (key[0], key[1], ids))
    print("")
    print("gate: agreement must reach threshold before cutover.")
    return 0


def selftest():
    decisions = [
        {"id": "a", "uid_result": "allow", "content_result": "allow",
         "evidence": "ok"},
        {"id": "b", "uid_result": "allow", "content_result": "deny",
         "evidence": "x"},
    ]
    assert len(mismatches(decisions)) == 1
    assert is_mismatch(decisions[1])
    assert not is_mismatch(decisions[0])

    g = groups(decisions)
    assert ("allow", "deny") in g
    assert g[("allow", "deny")] == ["b"]

    m = metrics(decisions)
    assert m["total"] == 2
    assert m["mismatches"] == 1
    assert m["agreement_rate"] == 0.5

    # all agree
    allagree = [
        {"id": "x", "uid_result": "allow", "content_result": "allow",
         "evidence": "ok"},
    ]
    assert metrics(allagree)["mismatches"] == 0
    assert metrics(allagree)["agreement_rate"] == 1.0

    # empty
    assert metrics([])["total"] == 0
    assert metrics([])["agreement_rate"] == 1.0
    assert mismatches([]) == []
    assert groups([]) == {}

    print("selftest PASS")
    print("  mismatch detection")
    print("  grouping")
    print("  metrics and empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/shadow_triage_identity.py selftest && python3 - <<'PY'
p="tools/shadow_triage_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/shadow_triage_identity.py selftest && echo OK