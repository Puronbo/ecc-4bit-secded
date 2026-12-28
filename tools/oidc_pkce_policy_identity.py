#!/usr/bin/env python3
"""OIDC PKCE policy audit: one challenge per authorization code.

PKCE ties an authorization code to the client that asked for it. The
client makes a verifier, sends the SHA-256 challenge, stores the
challenge with the flow, and sends the verifier when it redeems the
code. This tool audits those flows and flags a missing challenge, a
plain or unknown method, a bad shape, an unstored or unvalidated
challenge, a reused challenge, and a verifier that does not match.

  flow          dict with code_challenge, code_challenge_method,
                code_verifier, stored, used, validated
  challenge_of  raw challenge string or None
  s256          base64url SHA-256 of a verifier
  audit         list of problems (empty if none)
  ok            True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import base64
import hashlib
import sys

MIN_LEN = 43
MAX_LEN = 128
UNRESERVED = set(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def challenge_of(flow):
    value = flow.get("code_challenge") if isinstance(flow, dict) else None
    if value is None:
        return None
    text = str(value)
    return text if text else None


def s256(verifier):
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _shape_ok(text):
    return (MIN_LEN <= len(text) <= MAX_LEN
            and all(c in UNRESERVED for c in text))


def audit(flows):
    problems = []
    seen = {}
    for i, flow in enumerate(flows):
        if not isinstance(flow, dict):
            problems.append("flow %d: not a dict" % i)
            continue
        challenge = challenge_of(flow)
        if challenge is None:
            problems.append("flow %d: missing code_challenge" % i)
            continue
        method = flow.get("code_challenge_method")
        if not isinstance(method, str) or not method:
            problems.append("flow %d: missing method" % i)
        elif method == "plain":
            problems.append("flow %d: plain method refused" % i)
        elif method != "S256":
            problems.append("flow %d: unknown method %s" % (i, method))
        if not _shape_ok(challenge):
            problems.append("flow %d: challenge shape" % i)
        if not flow.get("stored"):
            problems.append("flow %d: challenge not stored" % i)
        if flow.get("used"):
            problems.append("flow %d: code already redeemed" % i)
        if not flow.get("validated"):
            problems.append("flow %d: challenge not validated" % i)
        verifier = flow.get("code_verifier")
        if not isinstance(verifier, str) or not verifier:
            problems.append("flow %d: missing code_verifier" % i)
        else:
            if not _shape_ok(verifier):
                problems.append("flow %d: verifier shape" % i)
            if method == "S256" and s256(verifier) != challenge:
                problems.append(
                    "flow %d: verifier does not match challenge" % i)
        if challenge in seen:
            problems.append("flow %d: challenge reused from flow %d"
                            % (i, seen[challenge]))
        else:
            seen[challenge] = i
    return problems


def ok(flows):
    return audit(flows) == []


def _verifier():
    return "v" * 43


def _flow(verifier=None):
    if verifier is None:
        verifier = _verifier()
    return {
        "code_challenge": s256(verifier),
        "code_challenge_method": "S256",
        "code_verifier": verifier,
        "stored": True,
        "used": False,
        "validated": True,
    }


def run():
    other = "w" * 50
    flows = [
        _flow(),
        dict(_flow(), code_challenge_method="plain",
             code_verifier="short"),
        dict(_flow(), code_verifier=other),
        dict(_flow(other), stored=False, validated=False),
        dict(_flow(), code_challenge="x" * 43),
        dict(_flow(), used=True),
        _flow(),
    ]
    print("flows:")
    for f in flows:
        print("  %s" % f)
    print("")
    print("problems:")
    for p in audit(flows):
        print("  - %s" % p)
    print("ok: %s" % ok(flows))
    print("")
    print("PKCE needs a stored S256 challenge that the verifier matches.")
    return 0


def selftest():
    # RFC 7636 Appendix B test vector
    vector = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert s256(vector) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
    assert len(s256(vector)) == 43
    good = _flow()
    assert challenge_of(good) == good["code_challenge"]
    assert challenge_of({"code_challenge": ""}) is None
    assert challenge_of({"x": 1}) is None
    assert challenge_of("not a dict") is None
    assert audit([good]) == []
    assert ok([good]) is True
    # challenge and method
    assert any("missing code_challenge" in p
               for p in audit([dict(good, code_challenge=None)]))
    assert any("challenge shape" in p
               for p in audit([dict(good, code_challenge="short")]))
    assert any("missing method" in p
               for p in audit([dict(good, code_challenge_method=None)]))
    assert any("plain method refused" in p
               for p in audit([dict(good,
                                    code_challenge_method="plain")]))
    assert any("unknown method" in p
               for p in audit([dict(good,
                                    code_challenge_method="S512")]))
    # verifier
    assert any("missing code_verifier" in p
               for p in audit([dict(good, code_verifier=None)]))
    assert any("verifier shape" in p
               for p in audit([dict(good, code_verifier="short")]))
    assert any("does not match" in p
               for p in audit([dict(good, code_verifier="w" * 43)]))
    assert audit([dict(good, code_challenge_method="plain",
                       code_verifier="short")]), "plain still refused"
    # storage and one-time use
    assert any("not stored" in p
               for p in audit([dict(good, stored=False)]))
    assert any("already redeemed" in p
               for p in audit([dict(good, used=True)]))
    assert any("not validated" in p
               for p in audit([dict(good, validated=False)]))
    # reuse of one challenge
    probs = audit([good, dict(good)])
    assert any("challenge reused" in p for p in probs)
    # other shape
    assert any("not a dict" in p for p in audit(["bad"]))
    assert audit([]) == []
    assert ok([]) is True
    print("selftest PASS")
    print("  RFC 7636 vector, challenge, method, verifier")
    print("  storage, reuse, shape, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
