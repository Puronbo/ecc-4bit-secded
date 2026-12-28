#!/usr/bin/env python3
"""Takedown map: who can make an identity vanish.

Not every party can remove an identity. This tool maps actors to the
actions they may take: suppress (hide from lookup), revoke (invalidate),
erase (delete). A court order may be required for erase.

  actor      subject, issuer, registry, court, attacker
  action     suppress, revoke, erase
  can        True if the actor may take the action
  vanish     an identity vanishes only if erase is allowed
  requires   erase requires a court order in this model

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


ACTORS = ("subject", "issuer", "registry", "court", "attacker")
ACTIONS = ("suppress", "revoke", "erase")

# actor -> set of allowed actions
PERMISSIONS = {
    "subject": {"suppress"},
    "issuer": {"revoke"},
    "registry": {"suppress", "revoke"},
    "court": {"suppress", "revoke", "erase"},
    "attacker": set(),
}

ERASE_REQUIRES_COURT = True


def can(actor, action):
    return action in PERMISSIONS.get(actor, set())


def may_vanish(actor):
    return can(actor, "erase")


def actions_for(actor):
    return sorted(PERMISSIONS.get(actor, set()))


def actors_for(action):
    return sorted(a for a in ACTORS if can(a, action))


def run():
    print("actors: %d, actions: %d" % (len(ACTORS), len(ACTIONS)))
    print("")
    for actor in ACTORS:
        print("  %-10s %s" % (actor, ", ".join(actions_for(actor)) or "none"))
    print("")
    print("can erase:  %s" % ", ".join(actors_for("erase")))
    print("can revoke: %s" % ", ".join(actors_for("revoke")))
    print("can suppress: %s" % ", ".join(actors_for("suppress")))
    print("")
    print("attacker may vanish an identity: %s" % may_vanish("attacker"))
    print("erase requires court order: %s" % ERASE_REQUIRES_COURT)
    print("")
    print("suppression is not revocation; erasure needs authority.")
    return 0


def selftest():
    assert set(ACTORS) == {"subject", "issuer", "registry", "court",
                           "attacker"}
    assert set(ACTIONS) == {"suppress", "revoke", "erase"}

    # attacker has no powers
    for a in ACTIONS:
        assert not can("attacker", a)
    assert not may_vanish("attacker")

    # court can do all
    for a in ACTIONS:
        assert can("court", a)
    assert may_vanish("court")

    # issuer can revoke only
    assert can("issuer", "revoke")
    assert not can("issuer", "suppress")
    assert not can("issuer", "erase")

    # registry can suppress and revoke
    assert can("registry", "suppress")
    assert can("registry", "revoke")
    assert not can("registry", "erase")

    # subject can suppress only
    assert can("subject", "suppress")
    assert not can("subject", "revoke")
    assert not can("subject", "erase")

    # actors_for
    assert "court" in actors_for("erase")
    assert "attacker" not in actors_for("erase")
    assert len(actors_for("suppress")) == 3

    # actions_for
    assert actions_for("attacker") == []

    # unknown
    assert not can("nobody", "erase")
    assert not may_vanish("nobody")

    print("selftest PASS")
    print("  permissions per actor")
    print("  attacker has no powers")
    print("  court can erase; erasure needs authority")
    print("  actors_for and actions_for")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/takedown_map_identity.py selftest && python3 - <<'PY'
p="tools/takedown_map_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/takedown_map_identity.py selftest && echo OK