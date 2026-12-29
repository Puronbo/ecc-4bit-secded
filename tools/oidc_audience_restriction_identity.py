#!/usr/bin/env python3
"""OIDC audience restriction for resource servers audit.

An access token must name its audience, and a resource server must reject
tokens not issued for it. A wildcard audience, a missing audience, or a
token accepted by the wrong server lets a leaked token be replayed
against another API.

  token      dict with aud, iss, exp, resource, now, optional scope
  policy     dict with allowed_audiences, resource_servers, now, max_age,
             require_audience
  audit      list of problems (empty if none)
  ok         True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def _str(value):
    return isinstance(value, str) and bool(value.strip())


def _auds(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple, set)):
        out = []
        for x in value:
            if not isinstance(x, str) or not x.strip():
                return None
            out.append(x.strip())
        return out
    return None


def audit(tokens, policy=None):
    problems = []
    if not isinstance(policy, dict):
        problems.append("policy: not a dict")
        policy = {}
    allowed = policy.get("allowed_audiences")
    if allowed is None:
        allowed = None
    else:
        a = _auds(allowed)
        if a is None:
            problems.append("policy: allowed_audiences not a list of strings")
            allowed = None
        else:
            allowed = a
    servers = policy.get("resource_servers", [])
    if servers is None:
        servers = []
    if not isinstance(servers, (list, tuple, set)):
        problems.append("policy: resource_servers not a list")
        servers = []
    servers = [x for x in servers if isinstance(x, str)]
    now = policy.get("now")
    max_age = policy.get("max_age")
    require_aud = bool(policy.get("require_audience", True))

    for i, tok in enumerate(tokens):
        if not isinstance(tok, dict):
            problems.append("token %d: not a dict" % i)
            continue
        aud = tok.get("aud")
        auds = _auds(aud)
        if auds is None:
            problems.append("token %d: missing aud" % i)
            auds = []
        elif not auds:
            problems.append("token %d: empty aud" % i)
        else:
            if "*" in auds:
                problems.append("token %d: wildcard audience" % i)
            if allowed is not None:
                for a in auds:
                    if a not in allowed:
                        problems.append(
                            "token %d: audience not allowed: %s" % (i, a))
        if require_aud and not auds:
            problems.append("token %d: audience required" % i)

        resource = tok.get("resource")
        if resource is not None:
            if not _str(resource):
                problems.append("token %d: bad resource" % i)
            else:
                if resource not in auds:
                    problems.append(
                        "token %d: resource not in audience" % i)
                if servers and resource not in servers:
                    problems.append(
                        "token %d: unknown resource server" % i)

        # cross-audience: aud must not contain a foreign server
        if servers and auds:
            foreign = [a for a in auds if a in servers and a != resource]
            for a in foreign:
                problems.append(
                    "token %d: audience for another server: %s" % (i, a))

        iss = tok.get("iss")
        if not _str(iss):
            problems.append("token %d: missing iss" % i)

        exp = tok.get("exp")
        use_now = tok.get("now", now)
        if isinstance(exp, int):
            if isinstance(use_now, int) and exp < use_now:
                problems.append("token %d: expired token" % i)
        elif exp is not None:
            problems.append("token %d: bad exp" % i)
        else:
            problems.append("token %d: missing exp" % i)

    return problems


def ok(tokens, policy=None):
    return audit(tokens, policy) == []


def _token(**kw):
    base = {
        "aud": "https://api.example",
        "iss": "https://op.example",
        "exp": 2000,
        "resource": "https://api.example",
    }
    base.update(kw)
    return base


def _policy(**kw):
    p = {
        "allowed_audiences": ["https://api.example", "https://api2.example"],
        "resource_servers": ["https://api.example", "https://api2.example"],
        "now": 1010,
        "max_age": 300,
        "require_audience": True,
    }
    p.update(kw)
    return p


def run():
    tokens = [
        _token(),
        _token(aud="*"),
        _token(aud=None),
        _token(resource="https://api2.example"),
        _token(aud=["https://api.example", "https://api2.example"],
               resource="https://api.example"),
        _token(exp=100),
        _token(iss=None),
    ]
    policy = _policy()
    print("policy: %s" % policy)
    print("tokens:")
    for t in tokens:
        print("  %s" % t)
    print("")
    print("problems:")
    for p in audit(tokens, policy):
        print("  - %s" % p)
    print("ok: %s" % ok(tokens, policy))
    print("")
    print("access tokens must be audience-restricted to their server.")
    return 0


def selftest():
    policy = _policy()
    good = [_token()]
    assert audit(good, policy) == []
    assert ok(good, policy) is True
    assert any("wildcard audience" in p
               for p in audit([_token(aud="*")], policy))
    assert any("missing aud" in p
               for p in audit([_token(aud=None)], policy))
    assert any("audience not allowed" in p
               for p in audit([_token(aud="https://evil.example")], policy))
    assert any("resource not in audience" in p
               for p in audit([_token(resource="https://api2.example")],
                              policy))
    assert any("unknown resource server" in p
               for p in audit([_token(resource="https://unknown.example")],
                              policy))
    assert any("audience for another server" in p
               for p in audit([_token(
                   aud=["https://api.example", "https://api2.example"],
                   resource="https://api.example")], policy))
    assert any("expired token" in p
               for p in audit([_token(exp=100)], policy))
    assert any("missing iss" in p
               for p in audit([_token(iss=None)], policy))
    assert any("missing exp" in p
               for p in audit([_token(exp=None)], policy))
    assert any("policy: not a dict" in p for p in audit(good, None))
    assert any("allowed_audiences not a list" in p
               for p in audit(good, {"allowed_audiences": 5}))
    assert any("resource_servers not a list" in p
               for p in audit(good, {"resource_servers": 5}))
    assert any("not a dict" in p for p in audit(["bad"], policy))
    assert audit([], policy) == []
    assert ok([], policy) is True
    assert any("policy: not a dict" in p
               for p in audit([_token()], None))
    print("selftest PASS")
    print("  audience, wildcard, resource, cross-audience")
    print("  expiry, issuer, policy, shape, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
