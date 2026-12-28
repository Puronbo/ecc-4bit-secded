#!/usr/bin/env python3
"""ID token binding audit: issuer, audience, azp, nonce, raw (iss, sub).

An ID token is valid only for the client and login flow that asked for it.
This tool audits token claim sets against a client policy and flags a
missing or non-exact issuer, an audience that does not hold the client
id, a missing or wrong azp with several audiences, a nonce that is not
echoed, and a missing issuer or subject. Identity stays the raw
(iss, sub) pair, never an email.

  token         dict with iss, sub, aud, optional azp and nonce
  policy        dict with issuer, client_id, optional nonce
  identity_key  raw (iss, sub) pair, or None if missing
  audit         list of problems (empty if none)
  ok            True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def identity_key(token):
    if not isinstance(token, dict):
        return None
    iss = token.get("iss")
    sub = token.get("sub")
    if not isinstance(iss, str) or not iss:
        return None
    if not isinstance(sub, str) or not sub:
        return None
    return (iss, sub)


def _aud_list(aud):
    if isinstance(aud, str):
        return [aud]
    if isinstance(aud, list):
        return aud
    return None


def audit(tokens, policy):
    problems = []
    if not isinstance(policy, dict):
        problems.append("policy: not a dict")
        policy = {}
    issuer = policy.get("issuer")
    client = policy.get("client_id")
    if not isinstance(issuer, str) or not issuer:
        problems.append("policy: missing issuer")
        issuer = None
    if not isinstance(client, str) or not client:
        problems.append("policy: missing client_id")
        client = None
    expected_nonce = policy.get("nonce")
    for i, token in enumerate(tokens):
        if not isinstance(token, dict):
            problems.append("token %d: not a dict" % i)
            continue
        iss = token.get("iss")
        if not isinstance(iss, str) or not iss:
            problems.append("token %d: missing iss" % i)
        elif issuer is not None and iss != issuer:
            problems.append("token %d: issuer mismatch" % i)
        sub = token.get("sub")
        if not isinstance(sub, str) or not sub:
            problems.append("token %d: missing sub" % i)
        aud = token.get("aud")
        if aud is None:
            problems.append("token %d: missing aud" % i)
        else:
            auds = _aud_list(aud)
            if auds is None:
                problems.append("token %d: aud not a string or list" % i)
            else:
                if all(not isinstance(a, str) or not a for a in auds):
                    problems.append("token %d: missing aud" % i)
                elif client is not None and client not in auds:
                    problems.append("token %d: audience mismatch" % i)
                azp = token.get("azp")
                if len(auds) > 1 and azp is None:
                    problems.append(
                        "token %d: azp required for several audiences" % i)
                if azp is not None and client is not None and azp != client:
                    problems.append("token %d: azp mismatch" % i)
        if expected_nonce is not None:
            nonce = token.get("nonce")
            if not isinstance(nonce, str) or not nonce:
                problems.append("token %d: missing nonce echo" % i)
            elif nonce != expected_nonce:
                problems.append("token %d: nonce mismatch" % i)
    return problems


def ok(tokens, policy):
    return audit(tokens, policy) == []


def _good():
    return {
        "iss": "https://a.example",
        "sub": "1",
        "aud": "client-1",
        "nonce": "n1",
    }


def _policy():
    return {"issuer": "https://a.example", "client_id": "client-1",
            "nonce": "n1"}


def run():
    policy = _policy()
    tokens = [
        _good(),
        dict(_good(), iss="https://a.example.evil"),
        dict(_good(), aud="client-2"),
        dict(_good(), aud=["client-1", "client-2"]),
        dict(_good(), aud=["client-1", "client-2"], azp="client-1"),
        dict(_good(), azp="client-2"),
        dict(_good(), nonce="n2"),
        dict(_good(), sub=""),
    ]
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
    print("issuer, audience, azp, and nonce must match the client policy.")
    return 0


def selftest():
    policy = _policy()
    good = _good()
    assert audit([good], policy) == []
    assert ok([good], policy) is True
    assert identity_key(good) == ("https://a.example", "1")
    assert identity_key({"sub": "1"}) is None
    assert identity_key({"iss": "https://a.example"}) is None
    assert identity_key({"email": "x@e.com"}) is None
    assert identity_key("not a dict") is None
    # exact issuer: no prefix, suffix, or case folding
    for bad_iss in ("https://a.example.evil", "https://a.example/",
                    "https://A.example", ""):
        probs = audit([dict(good, iss=bad_iss)], policy)
        assert probs, bad_iss
        assert audit([dict(good, iss=bad_iss)], policy) != []
    assert any("missing iss" in p
               for p in audit([dict(good, iss=None)], policy))
    assert any("issuer mismatch" in p
               for p in audit([dict(good, iss="https://b.example")], policy))
    # raw (iss, sub) pair: never collapsed to email or to sub alone
    a = dict(good, email="x@e.com")
    b = dict(good, iss="https://b.example", sub="1", email="x@e.com")
    assert identity_key(a) == ("https://a.example", "1")
    assert identity_key(a) != identity_key(b)
    assert identity_key(a) == identity_key(dict(a, email="y@e.com"))
    assert any("missing sub" in p
               for p in audit([dict(good, sub=None)], policy))
    # audience rules
    assert any("missing aud" in p
               for p in audit([dict(good, aud=None)], policy))
    assert any("not a string or list" in p
               for p in audit([dict(good, aud=7)], policy))
    assert any("missing aud" in p
               for p in audit([dict(good, aud=[])], policy))
    assert any("audience mismatch" in p
               for p in audit([dict(good, aud="client-2")], policy))
    assert any("audience mismatch" in p
               for p in audit([dict(good, aud=["client-2", "client-3"])],
                              policy))
    assert audit([dict(good, aud=["client-1"])], policy) == []
    # azp rules
    assert any("azp required" in p
               for p in audit([dict(good, aud=["client-1", "client-2"])],
                              policy))
    assert any("azp mismatch" in p
               for p in audit([dict(good, azp="client-2")], policy))
    assert audit([dict(good, aud=["client-1", "client-2"],
                       azp="client-1")], policy) == []
    # nonce echo
    assert any("missing nonce echo" in p
               for p in audit([dict(good, nonce=None)], policy))
    assert any("nonce mismatch" in p
               for p in audit([dict(good, nonce="n2")], policy))
    assert audit([dict(good, nonce=None)],
                 {"issuer": "https://a.example",
                  "client_id": "client-1"}) == []
    # policy and shape
    assert any("policy: not a dict" in p for p in audit([good], None))
    assert any("policy: missing issuer" in p
               for p in audit([good], {"client_id": "client-1"}))
    assert any("policy: missing client_id" in p
               for p in audit([good], {"issuer": "https://a.example"}))
    assert any("not a dict" in p for p in audit(["bad"], policy))
    assert audit([], policy) == []
    assert ok([], policy) is True
    print("selftest PASS")
    print("  issuer exact, audience, azp, nonce echo")
    print("  raw pair, policy, shape, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
