#!/usr/bin/env python3
"""Evidence sub-record: proof beside a claim.

A record that stores only a value and a score has no proof. This tool adds
an evidence object with type, source id, and check details.

  evidence   an evidence object: type (required), id, check_details
  check      a check entry: check_id and time
  valid      evidence is valid if type is present
  attach     attach evidence to a claim
  has        a claim has evidence if the field exists

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


EVIDENCE_TYPES = ("document", "biometric", "database", "vouch")


def make_evidence(etype, eid=None, checks=None):
    if etype not in EVIDENCE_TYPES:
        return None
    ev = {"type": etype}
    if eid is not None:
        ev["id"] = eid
    if checks is not None:
        ev["check_details"] = checks
    return ev


def make_check(check_id, time):
    return {"check_id": check_id, "time": time}


def valid(ev):
    return isinstance(ev, dict) and "type" in ev and ev["type"] in EVIDENCE_TYPES


def attach(claim, ev):
    if not valid(ev):
        return False
    claim["evidence"] = ev
    return True


def has_evidence(claim):
    return "evidence" in claim and valid(claim["evidence"])


def run():
    c1 = {"id": "a", "value": "v"}
    ev = make_evidence("document", "doc-1",
                        [make_check("sig", 10), make_check("hash", 11)])
    print("evidence: %s" % ev)
    print("valid: %s" % valid(ev))
    print("attach: %s" % attach(c1, ev))
    print("claim now has evidence: %s" % has_evidence(c1))
    print("")
    bad = make_evidence("nope")
    print("invalid type returns None: %s" % (bad is None))
    c2 = {"id": "b", "value": "w"}
    print("claim without evidence: %s" % has_evidence(c2))
    print("")
    print("a claim should carry type, source id and check details.")
    return 0


def selftest():
    ev = make_evidence("document", "d1", [make_check("sig", 1)])
    assert valid(ev)
    assert ev["type"] == "document"
    assert len(ev["check_details"]) == 1
    assert ev["check_details"][0]["check_id"] == "sig"

    assert make_evidence("nope") is None
    assert not valid({"foo": "bar"})
    assert not valid(None)

    c = {"id": "x"}
    assert attach(c, ev)
    assert has_evidence(c)
    assert c["evidence"] is ev

    # attach refuses invalid evidence
    c2 = {"id": "y"}
    assert not attach(c2, {"no": "type"})
    assert not has_evidence(c2)

    # evidence types
    for t in EVIDENCE_TYPES:
        assert make_evidence(t) is not None

    print("selftest PASS")
    print("  make_evidence with type, id, checks")
    print("  valid and invalid types")
    print("  attach and has_evidence")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/evidence_subrecord_identity.py selftest && python3 - <<'PY'
p="tools/evidence_subrecord_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/evidence_subrecord_identity.py selftest && echo OK