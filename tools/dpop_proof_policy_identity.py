#!/usr/bin/env python3
"""DPoP proof policy audit: proof claims and replay defense.

A DPoP proof binds a request to a client key. The verifier must check
the proof intent: unique id, method, URL, time, and optional server
nonce. This tool audits a proof record against a request and flags
missing claims, mismatches, stale or future proofs, replays, and a
missing required nonce.

  proof       dict with jti, htm, htu, iat, nonce
  request     dict with method, url, now, max_age, require_nonce
  seen        set of already seen jti values
  audit       list of problems (empty if none)
  ok          True if no problems
  proof key   raw jti, never collapsed

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def proof_problems(proof, request, seen=None):
    seen = seen or set()
    problems = []
    jti = proof.get("jti")
    htm = proof.get("htm")
    htu = proof.get("htu")
    iat = proof.get("iat")
    if not jti:
        problems.append("missing jti")
    elif jti in seen:
        problems.append("replayed jti: %s" % jti)
    if not htm:
        problems.append("missing htm")
    elif htm != request.get("method"):
        problems.append("htm mismatch: %s" % htm)
    if not htu:
        problems.append("missing htu")
    elif htu != request.get("url"):
        problems.append("htu mismatch: %s" % htu)
    now = request.get("now")
    max_age = request.get("max_age", 300)
    if iat is None:
        problems.append("missing iat")
    elif now is not None:
        age = now - iat
        if age > max_age:
            problems.append("stale proof: age %s" % age)
        elif age < -max_age:
            problems.append("future proof: age %s" % age)
    if request.get("require_nonce") and not proof.get("nonce"):
        problems.append("missing nonce")
    return problems


def ok(proof, request, seen=None):
    return proof_problems(proof, request, seen) == []


def run():
    request = {"method": "POST", "url": "https://a.example/api",
               "now": 1000, "max_age": 300, "require_nonce": False}
    proof = {"jti": "p1", "htm": "POST", "htu": "https://a.example/api",
             "iat": 990}
    print("request:", request)
    print("proof:", proof)
    print("problems:")
    for p in proof_problems(proof, request):
        print("  - %s" % p)
    print("ok: %s" % ok(proof, request))
    print("")
    print("a proof must match the request method and URL and be fresh.")
    return 0


def selftest():
    request = {"method": "POST", "url": "https://a.example/api",
               "now": 1000, "max_age": 300, "require_nonce": False}
    good = {"jti": "p1", "htm": "POST", "htu": "https://a.example/api",
            "iat": 990}
    assert proof_problems(good, request) == []
    assert ok(good, request) is True
    assert any("missing jti" in p
               for p in proof_problems({}, request))
    assert any("missing htm" in p
               for p in proof_problems({"jti": "x"}, request))
    assert any("missing htu" in p
               for p in proof_problems({"jti": "x", "htm": "POST"},
                                       request))
    assert any("missing iat" in p
               for p in proof_problems({"jti": "x", "htm": "POST",
                                        "htu": "https://a.example/api"},
                                       request))
    bad = dict(good, htm="GET")
    assert any("htm mismatch" in p for p in proof_problems(bad, request))
    bad = dict(good, htu="https://b.example/api")
    assert any("htu mismatch" in p for p in proof_problems(bad, request))
    assert any("stale" in p
               for p in proof_problems(dict(good, iat=500), request))
    assert any("future" in p
               for p in proof_problems(dict(good, iat=2000), request))
    probs = proof_problems(good, request, seen={"p1"})
    assert any("replayed" in p for p in probs)
    req2 = dict(request, require_nonce=True)
    assert any("missing nonce" in p
               for p in proof_problems(good, req2))
    assert proof_problems(dict(good, nonce="s1"), req2) == []
    print("selftest PASS")
    print("  jti, htm, htu, iat, nonce")
    print("  mismatch, stale, future, replay, ok")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
