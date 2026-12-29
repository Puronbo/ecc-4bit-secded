#!/usr/bin/env python3
"""Anchor problem severity audit.

An outside anchor names problems (a dropped parent link, a dangling
parent, an edited header, and so on). Each named problem also carries
a severity, so the problems can be triaged. This tool checks that every
named problem has a valid id, kind, and severity, that ids are unique,
and that the list is in triage order (most severe first).

  problems   list of dicts: id, kind, severity
  policy     dict with allowed severities and options
  audit      list of problems (empty if none)
  ok         True if no problems
  triage     problems sorted by severity, most severe first

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

SEVERITIES = ("critical", "high", "medium", "low")


def severity_rank(severity):
    if severity in SEVERITIES:
        return SEVERITIES.index(severity)
    return len(SEVERITIES)


def audit(problems, policy=None):
    out = []
    if not isinstance(policy, dict):
        out.append("policy: not a dict")
        policy = {}
    allowed = policy.get("allowed", list(SEVERITIES))
    if not isinstance(allowed, (list, tuple)):
        out.append("policy: allowed not a list")
        allowed = list(SEVERITIES)
    allowed = [str(x) for x in allowed]
    require_order = bool(policy.get("require_order", True))
    if not isinstance(problems, list):
        out.append("problems: not a list")
        return out
    seen = set()
    for i, p in enumerate(problems):
        if not isinstance(p, dict):
            out.append("problem %d: not a dict" % i)
            continue
        pid = p.get("id")
        if not isinstance(pid, str) or not pid.strip():
            out.append("problem %d: missing id" % i)
            pid = None
        elif pid in seen:
            out.append("problem %d: duplicate id %s" % (i, pid))
        else:
            seen.add(pid)
        kind = p.get("kind")
        if not isinstance(kind, str) or not kind.strip():
            out.append("problem %d: missing kind" % i)
        sev = p.get("severity")
        if not isinstance(sev, str) or sev not in allowed:
            out.append("problem %d: invalid severity" % i)
    if require_order and len(problems) > 1:
        ranks = []
        for p in problems:
            if isinstance(p, dict):
                ranks.append(severity_rank(p.get("severity")))
            else:
                ranks.append(len(SEVERITIES))
        if ranks != sorted(ranks):
            out.append("triage order: not most severe first")
    return out


def ok(problems, policy=None):
    return audit(problems, policy) == []


def triage(problems):
    if not isinstance(problems, list):
        return []
    return sorted(
        [p for p in problems if isinstance(p, dict)],
        key=lambda p: severity_rank(p.get("severity")))


def _problem(**kw):
    base = {"id": "p1", "kind": "dropped parent", "severity": "high"}
    base.update(kw)
    return base


def _policy(**kw):
    p = {"allowed": list(SEVERITIES), "require_order": True}
    p.update(kw)
    return p


def run():
    problems = [
        _problem(id="a", kind="dropped parent", severity="critical"),
        _problem(id="b", kind="dangling parent", severity="high"),
        _problem(id="c", kind="edited header", severity="medium"),
        _problem(id="d", kind="count mismatch", severity="low"),
    ]
    policy = _policy()
    print("policy:", policy)
    print("problems:")
    for p in problems:
        print("  %s" % p)
    print("")
    print("problems:")
    for p in audit(problems, policy):
        print("  - %s" % p)
    print("ok: %s" % ok(problems, policy))
    print("")
    print("triaged:")
    for p in triage(problems):
        print("  %s" % p.get("id"))
    print("")
    print("anchor problems carry id, kind, and severity.")
    return 0


def selftest():
    policy = _policy()
    good = [
        _problem(id="a", severity="critical"),
        _problem(id="b", severity="low"),
    ]
    assert audit(good, policy) == []
    assert ok(good, policy) is True
    # invalid severity
    assert any("invalid severity" in p
               for p in audit([_problem(severity="urgent")], policy))
    # missing id
    assert any("missing id" in p
               for p in audit([_problem(id=None)], policy))
    # missing kind
    assert any("missing kind" in p
               for p in audit([_problem(kind=None)], policy))
    # duplicate id
    assert any("duplicate id" in p
               for p in audit([_problem(id="x"), _problem(id="x")],
                              policy))
    # triage order
    bad_order = [_problem(id="a", severity="low"),
                 _problem(id="b", severity="critical")]
    assert any("triage order" in p
               for p in audit(bad_order, policy))
    # no order required
    no_order = _policy(require_order=False)
    assert audit(bad_order, no_order) == []
    # policy not a dict
    assert any("policy: not a dict" in p
               for p in audit(good, None))
    # allowed list
    p2 = _policy(allowed=["high"])
    assert any("invalid severity" in p
               for p in audit([_problem(severity="low")], p2))
    # not a list
    assert any("problems: not a list" in p
               for p in audit("bad", policy))
    # not a dict item
    assert any("not a dict" in p
               for p in audit(["bad"], policy))
    # triage sort
    t = triage([_problem(id="a", severity="low"),
                _problem(id="b", severity="critical")])
    assert [x["id"] for x in t] == ["b", "a"]
    # severity rank unknown
    assert severity_rank("nope") == len(SEVERITIES)
    # empty passes
    assert audit([], policy) == []
    assert ok([], policy) is True
    print("selftest PASS")
    print("  id, kind, severity, unique, triage order")
    print("  policy, allowed, empty, triage sort")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
