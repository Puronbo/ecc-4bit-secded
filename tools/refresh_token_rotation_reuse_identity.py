#!/usr/bin/env python3
"""Refresh token rotation and reuse audit.

A refresh token must rotate: each use issues a new token, the old one is
revoked, and a reused token revokes its whole family. This tool audits a
list of refresh token events in time order and flags a reused token, a
token that does not rotate, a successor that is reused or equal to its
parent, an expired token, a token not bound to its sender, a family that
does not match the chain, and a family used after a reuse.

  event          dict with token, family, successor, optional at,
                 expires_at, sender_bound
  policy         dict with require_rotation, require_sender_bound,
                 require_revoke_on_reuse
  audit          list of problems (empty if none)
  ok             True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def audit(events, policy=None):
    problems = []
    if not isinstance(policy, dict):
        problems.append("policy: not a dict")
        policy = {}
    require_rotation = bool(policy.get("require_rotation", True))
    require_sender_bound = bool(policy.get("require_sender_bound", False))
    require_revoke = bool(policy.get("require_revoke_on_reuse", True))
    seen_tokens = set()
    used_successors = set()
    family_of_token = {}
    revoked_families = set()
    for i, ev in enumerate(events):
        if not isinstance(ev, dict):
            problems.append("event %d: not a dict" % i)
            continue
        token = ev.get("token")
        family = ev.get("family")
        if not isinstance(token, str) or not token:
            problems.append("event %d: missing token" % i)
            token = None
        if not isinstance(family, str) or not family:
            problems.append("event %d: missing family" % i)
            family = None
        if token is not None and token in family_of_token:
            if family is not None and family_of_token[token] != family:
                problems.append("event %d: family mismatch" % i)
        reused = False
        if token is not None:
            if token in seen_tokens:
                problems.append("event %d: token reused" % i)
                reused = True
                if require_revoke and family is not None:
                    revoked_families.add(family)
            else:
                seen_tokens.add(token)
        if (family is not None and family in revoked_families
                and not reused):
            problems.append("event %d: family used after reuse" % i)
        at = ev.get("at")
        expires_at = ev.get("expires_at")
        if (isinstance(at, int) and isinstance(expires_at, int)
                and at > expires_at):
            problems.append("event %d: expired token" % i)
        if require_sender_bound:
            if not ev.get("sender_bound"):
                problems.append("event %d: sender not bound" % i)
        successor = ev.get("successor", None)
        if "successor" not in ev:
            successor = None
        if require_rotation:
            if not isinstance(successor, str) or not successor:
                problems.append("event %d: no rotation" % i)
        if isinstance(successor, str) and successor:
            if successor == token:
                problems.append("event %d: successor equals token" % i)
            if successor in used_successors:
                problems.append("event %d: duplicate successor" % i)
            else:
                used_successors.add(successor)
            if family is not None:
                family_of_token.setdefault(successor, family)
    return problems


def ok(events, policy=None):
    return audit(events, policy) == []


def _event(token, family, successor="t2", **kw):
    e = {"token": token, "family": family, "successor": successor}
    e.update(kw)
    return e


def _policy(**kw):
    p = {"require_rotation": True, "require_sender_bound": False,
         "require_revoke_on_reuse": True}
    p.update(kw)
    return p


def run():
    events = [
        _event("t1", "f1", "t2", at=1, expires_at=10,
               sender_bound=True),
        _event("t2", "f1", "t3", at=2, expires_at=10,
               sender_bound=True),
        _event("t1", "f1", "t4", at=3, expires_at=10),
        _event("t3", "f2", "t4", at=4, expires_at=10),
    ]
    policy = _policy(require_sender_bound=True)
    print("events:")
    for e in events:
        print("  %s" % e)
    print("policy: %s" % policy)
    print("")
    print("problems:")
    for p in audit(events, policy):
        print("  - %s" % p)
    print("ok: %s" % ok(events, policy))
    print("")
    print("a refresh token must rotate, expire safely, and revoke its")
    print("family on reuse.")
    return 0


def selftest():
    good = [_event("t1", "f1", "t2", at=1, expires_at=10)]
    policy = _policy()
    assert audit(good, policy) == []
    assert ok(good, policy) is True
    # reuse
    reused = [_event("t1", "f1", "t2"), _event("t1", "f1", "t3")]
    assert any("token reused" in p for p in audit(reused, policy))
    # no rotation
    norot = [_event("t1", "f1", None)]
    assert any("no rotation" in p for p in audit(norot, policy))
    assert audit([_event("t1", "f1", "")], policy) and any(
        "no rotation" in p for p in audit([_event("t1", "f1", "")],
                                          policy))
    # successor equals token
    selfsucc = [_event("t1", "f1", "t1")]
    assert any("successor equals token" in p
               for p in audit(selfsucc, policy))
    # duplicate successor
    dup = [_event("t1", "f1", "t2"), _event("t3", "f1", "t2")]
    assert any("duplicate successor" in p for p in audit(dup, policy))
    # expired
    expired = [_event("t1", "f1", "t2", at=5, expires_at=3)]
    assert any("expired token" in p for p in audit(expired, policy))
    # sender not bound
    sp = _policy(require_sender_bound=True)
    unbound = [_event("t1", "f1", "t2", sender_bound=False)]
    assert any("sender not bound" in p for p in audit(unbound, sp))
    bound = [_event("t1", "f1", "t2", sender_bound=True)]
    assert audit(bound, sp) == []
    # family mismatch
    mismatch = [_event("t1", "f1", "t2"), _event("t2", "f2", "t3")]
    assert any("family mismatch" in p for p in audit(mismatch, policy))
    # family used after reuse
    after = [_event("t1", "f1", "t2"), _event("t1", "f1", "t3"),
             _event("t3", "f1", "t4")]
    probs = audit(after, policy)
    assert any("token reused" in p for p in probs)
    assert any("family used after reuse" in p for p in probs)
    # revoke disabled: no family-used-after-reuse
    nop = _policy(require_revoke_on_reuse=False)
    probs2 = audit(after, nop)
    assert any("token reused" in p for p in probs2)
    assert not any("family used after reuse" in p for p in probs2)
    # rotation disabled
    nrp = _policy(require_rotation=False)
    assert audit([_event("t1", "f1", None)], nrp) == []
    # policy and shape
    assert any("policy: not a dict" in p for p in audit(good, None))
    assert any("not a dict" in p for p in audit(["bad"], policy))
    assert any("missing token" in p
               for p in audit([{"family": "f1", "successor": "t2"}],
                              policy))
    assert any("missing family" in p
               for p in audit([{"token": "t1", "successor": "t2"}],
                              policy))
    assert audit([], policy) == []
    assert ok([], policy) is True
    print("selftest PASS")
    print("  reuse, rotation, successor, expiry, sender, family")
    print("  policy, shape, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
