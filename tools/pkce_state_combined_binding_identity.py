#!/usr/bin/env python3
"""PKCE and state combined binding audit.

PKCE and the state parameter protect different parts of the OAuth flow.
RFC 9700 requires the PKCE challenge to be transaction-specific and bound
to the client and user agent, and requires state to be protected against
tampering. This tool audits that both are present, correct, and bound to
the same transaction.

  txn        dict describing one authorization transaction
  audit      list of problems (empty if valid)
  ok         True if no problems
  challenge  compute the S256 code_challenge for a verifier

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import base64
import hashlib
import sys


def s256_challenge(verifier):
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def audit(txn):
    problems = []
    if not isinstance(txn, dict):
        problems.append("txn: not a dict")
        return problems

    verifier = txn.get("code_verifier")
    challenge = txn.get("code_challenge")
    method = txn.get("code_challenge_method")
    state = txn.get("state")

    # PKCE method must be S256
    if method != "S256":
        problems.append("pkce method: not S256")

    # verifier and challenge present
    if not isinstance(verifier, str) or not verifier:
        problems.append("code_verifier: missing")
    if not isinstance(challenge, str) or not challenge:
        problems.append("code_challenge: missing")

    # challenge must match verifier
    if (isinstance(verifier, str) and verifier
            and isinstance(challenge, str) and challenge
            and method == "S256"):
        if s256_challenge(verifier) != challenge:
            problems.append("pkce challenge: mismatch")

    # state present and non-trivial
    if not isinstance(state, str) or len(state) < 16:
        problems.append("state: missing or too short")

    # session binding
    if not txn.get("verifier_in_session"):
        problems.append("verifier not bound to session")
    if not txn.get("state_in_session"):
        problems.append("state not bound to session")

    # callback validation
    if not txn.get("state_validated"):
        problems.append("state not validated at callback")
    if not txn.get("state_consumed"):
        problems.append("state not consumed (single-use)")

    # downgrade protection
    if not txn.get("downgrade_protected"):
        problems.append("pkce downgrade not protected")

    # combined binding: both bound to same transaction
    if not txn.get("bound_together"):
        problems.append("pkce and state not bound together")

    return problems


def ok(txn):
    return audit(txn) == []


def _txn(**kw):
    base = {
        "code_verifier": "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk",
        "code_challenge": "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
        "code_challenge_method": "S256",
        "state": "abcdefghijklmnopqrstuvwx",
        "verifier_in_session": True,
        "state_in_session": True,
        "state_validated": True,
        "state_consumed": True,
        "downgrade_protected": True,
        "bound_together": True,
    }
    base.update(kw)
    return base


def run():
    txns = [
        _txn(),
        _txn(code_challenge_method="plain"),
        _txn(state="short"),
        _txn(state_validated=False),
        _txn(bound_together=False),
    ]
    for t in txns:
        print("txn:", {k: t[k] for k in ("code_challenge_method", "state")})
        print("  problems:", audit(t))
        print("  ok:", ok(t))
    print("")
    print("pkce S256, state validated and consumed, bound together.")
    return 0


def selftest():
    good = _txn()
    assert audit(good) == []
    assert ok(good) is True

    # plain method
    bad = _txn(code_challenge_method="plain")
    assert any("not S256" in p for p in audit(bad))

    # challenge mismatch
    bad2 = _txn(code_challenge="wrong")
    assert any("mismatch" in p for p in audit(bad2))

    # missing verifier
    bad3 = _txn(code_verifier="")
    assert any("code_verifier: missing" in p for p in audit(bad3))

    # missing challenge
    bad4 = _txn(code_challenge="")
    assert any("code_challenge: missing" in p for p in audit(bad4))

    # state too short
    bad5 = _txn(state="short")
    assert any("state: missing or too short" in p for p in audit(bad5))

    # verifier not bound
    bad6 = _txn(verifier_in_session=False)
    assert any("verifier not bound" in p for p in audit(bad6))

    # state not bound
    bad7 = _txn(state_in_session=False)
    assert any("state not bound" in p for p in audit(bad7))

    # state not validated
    bad8 = _txn(state_validated=False)
    assert any("state not validated" in p for p in audit(bad8))

    # state not consumed
    bad9 = _txn(state_consumed=False)
    assert any("state not consumed" in p for p in audit(bad9))

    # downgrade not protected
    bad10 = _txn(downgrade_protected=False)
    assert any("downgrade not protected" in p for p in audit(bad10))

    # not bound together
    bad11 = _txn(bound_together=False)
    assert any("not bound together" in p for p in audit(bad11))

    # not a dict
    assert any("not a dict" in p for p in audit("bad"))

    # s256_challenge correctness
    v = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert s256_challenge(v) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"

    print("selftest PASS")
    print("  S256, challenge match, state binding")
    print("  callback validation, downgrade, combined")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
