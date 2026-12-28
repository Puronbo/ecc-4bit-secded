#!/usr/bin/env python3
"""Identity-token time-claim audit: expiry and clock rules.

A token must carry an expiry, a sane issued-at time, and a lifetime
inside policy. Clock skew must stay bounded. This tool audits time
claims against a verifier policy and flags missing, badly ordered,
too long, expired, future, and too-wide skew cases.

  claims      dict with exp, iat, and optional nbf
  policy      dict with now, max_lifetime, max_skew
  audit       list of problems (empty if none)
  ok          True if no problems
  claims key  raw (iat, exp), never collapsed

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def lifetime_problems(claims, policy):
    problems = []
    now = policy.get("now", 0)
    max_life = policy.get("max_lifetime", 3600)
    skew = policy.get("max_skew", 60)
    exp = claims.get("exp")
    iat = claims.get("iat")
    nbf = claims.get("nbf")
    if exp is None:
        problems.append("missing exp")
    if iat is None:
        problems.append("missing iat")
    if exp is not None and iat is not None:
        if exp <= iat:
            problems.append("exp not after iat")
        elif exp - iat > max_life:
            problems.append("lifetime too long: %s" % (exp - iat))
    if exp is not None and now - exp > skew:
        problems.append("expired token")
    if iat is not None and iat - now > skew:
        problems.append("issued in the future")
    if nbf is not None and nbf - now > skew:
        problems.append("not valid yet")
    policy_skew = policy.get("clock_skew")
    if policy_skew is not None and policy_skew > skew:
        problems.append("clock skew too wide: %s" % policy_skew)
    return problems


def ok(claims, policy):
    return lifetime_problems(claims, policy) == []


def claims_key(claims):
    return (claims.get("iat"), claims.get("exp"))


def run():
    policy = {"now": 1000, "max_lifetime": 3600, "max_skew": 60}
    claims = {"iat": 900, "exp": 1900}
    print("policy:", policy)
    print("claims:", claims)
    print("problems:")
    for p in lifetime_problems(claims, policy):
        print("  - %s" % p)
    print("ok: %s" % ok(claims, policy))
    print("")
    print("expiry, issue time, lifetime, and skew follow the policy.")
    return 0


def selftest():
    policy = {"now": 1000, "max_lifetime": 3600, "max_skew": 60}
    good = {"iat": 900, "exp": 1900}
    assert lifetime_problems(good, policy) == []
    assert ok(good, policy) is True
    assert claims_key(good) == (900, 1900)
    assert any("missing exp" in p
               for p in lifetime_problems({"iat": 900}, policy))
    assert any("missing iat" in p
               for p in lifetime_problems({"exp": 1900}, policy))
    assert any("not after iat" in p
               for p in lifetime_problems({"iat": 900, "exp": 900},
                                          policy))
    assert any("too long" in p
               for p in lifetime_problems({"iat": 900, "exp": 5000},
                                          policy))
    assert any("expired" in p
               for p in lifetime_problems({"iat": 100, "exp": 500},
                                          policy))
    assert any("future" in p
               for p in lifetime_problems({"iat": 2000, "exp": 2500},
                                          policy))
    assert any("not valid yet" in p
               for p in lifetime_problems(
                   {"iat": 900, "exp": 1900, "nbf": 2000}, policy))
    wide = dict(policy, clock_skew=600)
    assert any("skew too wide" in p
               for p in lifetime_problems(good, wide))
    print("selftest PASS")
    print("  exp, iat, order, lifetime, expiry")
    print("  future, nbf, skew, ok")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
