#!/usr/bin/env python3
"""OIDC back-channel logout audit.

A back-channel logout lets the OP tell every RP that a session ended.
Each logout token must name the issuer and audience, identify the
subject and session, carry the back-channel logout event, have no nonce,
and arrive fresh. The RP must find the session and terminate it.

  logout         dict with iss, aud, sub, sid, events, iat, optional
                 nonce, now, max_age, session_found, session_active
  policy         dict with issuer, client_id, now, max_age
  audit          list of problems (empty if none)
  ok             True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

BACKCHANNEL_EVENT = "http://schemas.openid.net/event/backchannel-logout"


def audit(logouts, policy=None):
    problems = []
    if not isinstance(policy, dict):
        problems.append("policy: not a dict")
        policy = {}
    issuer = policy.get("issuer")
    client = policy.get("client_id")
    now = policy.get("now")
    max_age = policy.get("max_age")
    if not isinstance(issuer, str) or not issuer:
        problems.append("policy: missing issuer")
        issuer = None
    if not isinstance(client, str) or not client:
        problems.append("policy: missing client_id")
        client = None
    for i, lo in enumerate(logouts):
        if not isinstance(lo, dict):
            problems.append("logout %d: not a dict" % i)
            continue
        iss = lo.get("iss")
        if not isinstance(iss, str) or not iss:
            problems.append("logout %d: missing iss" % i)
        elif issuer is not None and iss != issuer:
            problems.append("logout %d: issuer mismatch" % i)
        aud = lo.get("aud")
        if isinstance(aud, list):
            auds = aud
        elif isinstance(aud, str):
            auds = [aud]
        else:
            auds = None
        if auds is None:
            problems.append("logout %d: missing aud" % i)
        else:
            if client is not None and client not in auds:
                problems.append("logout %d: audience mismatch" % i)
        sub = lo.get("sub")
        if not isinstance(sub, str) or not sub:
            problems.append("logout %d: missing sub" % i)
        sid = lo.get("sid")
        if not isinstance(sid, str) or not sid:
            problems.append("logout %d: missing sid" % i)
        events = lo.get("events")
        if not isinstance(events, dict):
            problems.append("logout %d: missing events" % i)
        elif BACKCHANNEL_EVENT not in events:
            problems.append("logout %d: missing backchannel event" % i)
        nonce = lo.get("nonce", None)
        if nonce is not None:
            problems.append("logout %d: nonce must be absent" % i)
        iat = lo.get("iat")
        if not isinstance(iat, int):
            problems.append("logout %d: missing iat" % i)
        else:
            use_now = lo.get("now", now)
            if isinstance(use_now, int):
                age = use_now - iat
                if age < 0:
                    problems.append("logout %d: iat in future" % i)
                elif isinstance(max_age, int) and age > max_age:
                    problems.append("logout %d: stale logout" % i)
        if not lo.get("session_found", True):
            problems.append("logout %d: session not found" % i)
        if lo.get("session_active", False):
            problems.append("logout %d: session not terminated" % i)
    return problems


def ok(logouts, policy=None):
    return audit(logouts, policy) == []


def _logout(**kw):
    base = {
        "iss": "https://op.example",
        "aud": "client-1",
        "sub": "user-1",
        "sid": "sid-1",
        "events": {BACKCHANNEL_EVENT: {}},
        "iat": 1000,
        "now": 1010,
        "session_found": True,
        "session_active": False,
    }
    base.update(kw)
    return base


def _policy(**kw):
    p = {"issuer": "https://op.example", "client_id": "client-1",
         "now": 1010, "max_age": 300}
    p.update(kw)
    return p


def run():
    logouts = [
        _logout(),
        _logout(iss="https://op.example.evil"),
        _logout(aud="client-2"),
        _logout(sid=None),
        _logout(events={}),
        _logout(nonce="n1"),
        _logout(iat=100, now=1010),
        _logout(session_found=False),
        _logout(session_active=True),
    ]
    policy = _policy()
    print("policy: %s" % policy)
    print("logouts:")
    for lo in logouts:
        print("  %s" % lo)
    print("")
    print("problems:")
    for p in audit(logouts, policy):
        print("  - %s" % p)
    print("ok: %s" % ok(logouts, policy))
    print("")
    print("back-channel logout must name, find, and terminate the session.")
    return 0


def selftest():
    policy = _policy()
    good = [_logout()]
    assert audit(good, policy) == []
    assert ok(good, policy) is True
    # issuer
    assert any("issuer mismatch" in p
               for p in audit([_logout(iss="https://x")], policy))
    assert any("missing iss" in p
               for p in audit([_logout(iss=None)], policy))
    # audience
    assert any("audience mismatch" in p
               for p in audit([_logout(aud="client-2")], policy))
    assert any("missing aud" in p
               for p in audit([_logout(aud=None)], policy))
    # sub and sid
    assert any("missing sub" in p
               for p in audit([_logout(sub=None)], policy))
    assert any("missing sid" in p
               for p in audit([_logout(sid=None)], policy))
    # events
    assert any("missing events" in p
               for p in audit([_logout(events=None)], policy))
    assert any("missing backchannel event" in p
               for p in audit([_logout(events={})], policy))
    # nonce must be absent
    assert any("nonce must be absent" in p
               for p in audit([_logout(nonce="n1")], policy))
    # iat freshness
    assert any("missing iat" in p
               for p in audit([_logout(iat=None)], policy))
    assert any("iat in future" in p
               for p in audit([_logout(iat=2000, now=1010)], policy))
    assert any("stale logout" in p
               for p in audit([_logout(iat=100, now=1010)], policy))
    # session
    assert any("session not found" in p
               for p in audit([_logout(session_found=False)], policy))
    assert any("session not terminated" in p
               for p in audit([_logout(session_active=True)], policy))
    # policy
    assert any("policy: not a dict" in p for p in audit(good, None))
    assert any("policy: missing issuer" in p
               for p in audit(good, {"client_id": "client-1"}))
    assert any("policy: missing client_id" in p
               for p in audit(good, {"issuer": "https://op.example"}))
    # shape
    assert any("not a dict" in p for p in audit(["bad"], policy))
    assert audit([], policy) == []
    assert ok([], policy) is True
    print("selftest PASS")
    print("  issuer, audience, sub, sid, events, nonce, iat")
    print("  session, policy, shape, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
