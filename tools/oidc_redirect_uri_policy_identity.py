#!/usr/bin/env python3
"""OIDC redirect URI policy audit: exact match against a registered list.

An authorization server must send the user back only to an exact
registered redirect URI. A prefix, suffix, or wildcard match lets an
attacker steer the code to a different host. This tool audits a client
policy and one request URI.

  policy    dict with registered, allow_localhost_http
  uri       redirect_uri from the request
  problems  list of problems (empty if none)
  ok        True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys
from urllib.parse import urlsplit

LOOPBACK = ("localhost", "127.0.0.1", "::1")


def _parts(uri):
    return urlsplit(str(uri))


def _has_fragment(uri):
    return "#" in str(uri)


def _has_userinfo(uri):
    return "@" in _parts(uri).netloc


def _host(uri):
    return (_parts(uri).hostname or "").lower()


def _is_loopback(uri):
    return _host(uri) in LOOPBACK


def _scheme(uri):
    return (_parts(uri).scheme or "").lower()


def _scheme_problem(uri, allow_localhost_http):
    scheme = _scheme(uri)
    if scheme == "https":
        return None
    if scheme == "http":
        if allow_localhost_http and _is_loopback(uri):
            return None
        return "plain http redirect URI: %s" % uri
    return "unsupported redirect scheme: %s" % (scheme or "missing")


def _shape_problems(uri):
    problems = []
    if _has_fragment(uri):
        problems.append("redirect URI has a fragment: %s" % uri)
    if _has_userinfo(uri):
        problems.append("redirect URI has userinfo: %s" % uri)
    if not _host(uri):
        problems.append("redirect URI has no host: %s" % uri)
    return problems


def policy_problems(policy):
    problems = []
    registered = policy.get("registered") or []
    allow_http = bool(policy.get("allow_localhost_http", True))
    if not registered:
        problems.append("no registered redirect URIs")
    seen = set()
    for uri in registered:
        if not isinstance(uri, str) or not uri:
            problems.append("empty registered redirect URI")
            continue
        if "*" in uri:
            problems.append("wildcard in registered URI: %s" % uri)
        if uri in seen:
            problems.append("duplicate registered URI: %s" % uri)
        seen.add(uri)
        for p in _shape_problems(uri):
            problems.append("registered %s" % p)
        sp = _scheme_problem(uri, allow_http)
        if sp:
            problems.append("registered %s" % sp)
    return problems


def audit(policy, uri):
    problems = policy_problems(policy)
    allow_http = bool(policy.get("allow_localhost_http", True))
    registered = [u for u in (policy.get("registered") or [])
                  if isinstance(u, str)]
    if not isinstance(uri, str) or not uri:
        problems.append("empty redirect URI")
        return problems
    if "*" in uri:
        problems.append("wildcard in request URI: %s" % uri)
    for p in _shape_problems(uri):
        problems.append(p)
    sp = _scheme_problem(uri, allow_http)
    if sp:
        problems.append(sp)
    if uri not in registered:
        low = [u.lower() for u in registered]
        if uri.lower() in low:
            problems.append("registered URI differs only by case: %s" % uri)
        else:
            problems.append("unregistered redirect URI: %s" % uri)
    return problems


def ok(policy, uri):
    return audit(policy, uri) == []


def run():
    policy = {
        "registered": [
            "https://app.example/callback",
            "http://localhost:8080/cb",
        ],
        "allow_localhost_http": True,
    }
    cases = [
        "https://app.example/callback",
        "https://evil.example/callback",
        "https://app.example/callback/evil",
        "http://localhost:8080/cb",
        "http://app.example/callback",
    ]
    print("policy:", policy)
    for uri in cases:
        probs = audit(policy, uri)
        print("uri:", uri, "ok:", not probs)
        for p in probs:
            print("  - %s" % p)
    print("")
    print("a redirect URI must equal one registered value, not a prefix.")
    return 0


def selftest():
    policy = {
        "registered": [
            "https://app.example/callback",
            "http://localhost:8080/cb",
        ],
        "allow_localhost_http": True,
    }
    good = "https://app.example/callback"
    assert ok(policy, good) is True
    assert ok(policy, "http://localhost:8080/cb") is True
    assert ok(policy, "http://127.0.0.1:9/cb") is False
    # unregistered prefix or suffix
    assert any("unregistered" in p
               for p in audit(policy, good + "/evil"))
    assert any("unregistered" in p
               for p in audit(policy, "https://x.app.example/callback"))
    # case-only difference
    probs = audit(policy, "https://app.example/Callback")
    assert any("case" in p for p in probs)
    # wildcard in request and policy
    assert any("wildcard" in p
               for p in audit(policy, "https://app.example/*"))
    wild = {"registered": ["https://app.example/*"]}
    assert any("wildcard" in p for p in audit(wild, good))
    # fragment, userinfo, missing host, plain http
    assert any("fragment" in p for p in audit(policy, good + "#x"))
    assert any("userinfo" in p
               for p in audit(policy, "https://u@app.example/callback"))
    assert any("plain http" in p
               for p in audit(policy, "http://app.example/callback"))
    assert any("scheme" in p
               for p in audit(policy, "ftp://app.example/callback"))
    assert any("empty" in p for p in audit(policy, ""))
    assert any("empty" in p for p in audit(policy, None))
    # bad policy
    assert any("no registered" in p for p in audit({}, good))
    dupe = {"registered": [good, good]}
    assert any("duplicate" in p for p in audit(dupe, good))
    # allow localhost http off
    strict = {"registered": ["http://localhost:8080/cb"],
              "allow_localhost_http": False}
    assert any("plain http" in p
               for p in audit(strict, "http://localhost:8080/cb"))
    print("selftest PASS")
    print("  exact match, wildcard, fragment, userinfo, http, case")
    print("  unregistered, duplicate, empty policy and URI")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
