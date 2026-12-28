#!/usr/bin/env python3
"""Coercion scope: attacks that a signature cannot see.

A signature cannot tell if the signer was coerced, if the scene was staged,
or if a photo was recaptured. This tool lists those attacks and marks them
as out of scope for signature checks.

  attack     a named attack class
  scope      in (signature can detect) or out (signature cannot detect)
  check      what a check would need to catch it
  honest     state the assurance level plainly

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


ATTACKS = [
    {"name": "stolen signing key", "scope": "in",
     "check": "key custody and revocation"},
    {"name": "replayed signing request", "scope": "in",
     "check": "freshness nonce and timestamp binding"},
    {"name": "backdated timestamp", "scope": "in",
     "check": "timestamp inside signed bytes"},
    {"name": "coerced signer", "scope": "out",
     "check": "duress signal not in scope"},
    {"name": "staged scene", "scope": "out",
     "check": "payload truthfulness not in scope"},
    {"name": "photo of a photo", "scope": "out",
     "check": "recapture detection not in scope"},
    {"name": "sub-sensor tampering", "scope": "out",
     "check": "hardware enclave evidence not in scope"},
    {"name": "compromised signing service", "scope": "out",
     "check": "service attestation not in scope"},
]


def in_scope(attacks):
    return [a for a in attacks if a["scope"] == "in"]


def out_of_scope(attacks):
    return [a for a in attacks if a["scope"] == "out"]


def by_name(attacks, name):
    for a in attacks:
        if a["name"] == name:
            return a
    return None


def valid(a):
    return (a["scope"] in ("in", "out")
            and bool(a["name"]) and bool(a["check"]))


def run():
    print("attacks: %d" % len(ATTACKS))
    print("in scope:  %d" % len(in_scope(ATTACKS)))
    print("out of scope: %d" % len(out_of_scope(ATTACKS)))
    print("")
    print("in scope (signature can detect):")
    for a in in_scope(ATTACKS):
        print("  %-28s %s" % (a["name"], a["check"]))
    print("")
    print("out of scope (signature cannot detect):")
    for a in out_of_scope(ATTACKS):
        print("  %-28s %s" % (a["name"], a["check"]))
    print("")
    print("a signature proves origin and integrity, not truth or consent.")
    print("state the assurance level plainly in the user interface.")
    return 0


def selftest():
    assert all(valid(a) for a in ATTACKS)
    assert len(ATTACKS) == 8
    assert len(in_scope(ATTACKS)) == 3
    assert len(out_of_scope(ATTACKS)) == 5

    a = by_name(ATTACKS, "coerced signer")
    assert a is not None and a["scope"] == "out"
    assert by_name(ATTACKS, "no such") is None

    # Every in-scope attack has a check that mentions a real control.
    for a in in_scope(ATTACKS):
        assert "key" in a["check"] or "nonce" in a["check"] \
            or "timestamp" in a["check"]

    print("selftest PASS")
    print("  %d attacks, %d in scope, %d out of scope"
          % (len(ATTACKS), len(in_scope(ATTACKS)),
             len(out_of_scope(ATTACKS))))
    print("  by name lookup")
    print("  in-scope checks reference controls")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/coercion_scope_identity.py selftest && python3 - <<'PY'
p="tools/coercion_scope_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/coercion_scope_identity.py selftest && echo OK