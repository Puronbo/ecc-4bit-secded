#!/usr/bin/env python3
"""Fixture corpus for the identity audits.

A fixed set of named fixtures, one good and one bad case for every
identity audit. The corpus locks the audit set: each fixture states the
expected outcome, and a changed audit that flips one of them fails here.

  fixture    callable -> (name, ok, detail)
  run        execute all fixtures, print results
  selftest   run the built-in fixtures

Exit 0 on success. No file is written.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import dpop_proof_policy_identity as dpop
import id_token_binding_identity as idtoken
import identity_token_time_policy_identity as times
import issuer_subject_namespace_audit_identity as issuer
import jwt_algorithm_policy_identity as jwt
import oidc_backchannel_logout_identity as logout
import oidc_rp_initiated_logout_identity as rplogout
import oidc_audience_restriction_identity as audience
import oidc_nonce_policy_identity as oidc
import oidc_scope_consent_policy_identity as scope
import tls_channel_binding_identity as tls
import anchor_problem_severity_identity as anchor
import oidc_pkce_policy_identity as pkce
import oidc_redirect_uri_policy_identity as redirect
import oidc_state_policy_identity as state
import refresh_token_rotation_reuse_identity as refresh


def _jwt_header():
    return jwt.make_token("RS256", "k1")


def _jwt_policy():
    return {"allowed": ["RS256"], "keys": {"k1": "RS256"}}


def fixture_issuer_good():
    recs = [{"iss": "https://a.example", "sub": "1"}]
    return ("issuer good", issuer.ok(recs) is True,
            "clean record passes")


def fixture_issuer_bad():
    recs = [{"email": "x@e.com"}]
    return ("issuer bad", issuer.ok(recs) is False,
            "missing iss/sub flagged")


def fixture_jwt_good():
    return ("jwt good", jwt.ok(_jwt_policy(), [_jwt_header()]) is True,
            "RS256 token passes")


def fixture_jwt_bad():
    bad = jwt.make_token("HS256", "k1")
    return ("jwt bad", jwt.ok(_jwt_policy(), [bad]) is False,
            "HS256 token flagged")


def fixture_nonce_good():
    flows = [{"nonce": "n1", "stored": True, "used": False,
              "validated": True}]
    return ("nonce good", oidc.ok(flows) is True, "clean flow passes")


def fixture_nonce_bad():
    flows = [{"nonce": "n1", "stored": True, "used": True,
              "validated": True}]
    return ("nonce bad", oidc.ok(flows) is False, "reused nonce flagged")


def fixture_dpop_good():
    proof = {"jti": "p1", "htm": "POST",
             "htu": "https://a.example/api", "iat": 990}
    req = {"method": "POST", "url": "https://a.example/api",
           "now": 1000, "max_age": 300}
    return ("dpop good", dpop.ok(proof, req, set()) is True,
            "clean proof passes")


def fixture_dpop_bad():
    proof = {"jti": "p1", "htm": "GET",
             "htu": "https://a.example/api", "iat": 990}
    req = {"method": "POST", "url": "https://a.example/api",
           "now": 1000, "max_age": 300}
    return ("dpop bad", dpop.ok(proof, req, set()) is False,
            "method mismatch flagged")


def fixture_time_good():
    claims = {"iat": 900, "exp": 1900}
    pol = {"now": 1000, "max_lifetime": 3600, "max_skew": 60}
    return ("time good", times.ok(claims, pol) is True,
            "clean claims pass")


def fixture_time_bad():
    claims = {"iat": 900, "exp": 5000}
    pol = {"now": 1000, "max_lifetime": 3600, "max_skew": 60}
    return ("time bad", times.ok(claims, pol) is False,
            "over-long lifetime flagged")


def fixture_redirect_good():
    pol = {"registered": ["https://a.example/callback"],
           "allow_localhost_http": True}
    return ("redirect good",
            redirect.ok(pol, "https://a.example/callback") is True,
            "registered URI passes")


def fixture_redirect_bad():
    pol = {"registered": ["https://a.example/callback"],
           "allow_localhost_http": True}
    return ("redirect bad",
            redirect.ok(pol, "https://a.example/callback/evil") is False,
            "unregistered prefix flagged")


def fixture_state_good():
    flows = [{
        "state": "s-0123456789abcdef",
        "stored": True, "used": False, "validated": True,
        "redirect_uri": "https://a.example/callback",
        "bound_redirect_uri": "https://a.example/callback",
    }]
    return ("state good", state.ok(flows) is True, "clean state passes")


def fixture_state_bad():
    flows = [{
        "state": "short",
        "stored": True, "used": False, "validated": False,
        "redirect_uri": "https://a.example/callback",
        "bound_redirect_uri": "https://a.example/callback",
    }]
    return ("state bad", state.ok(flows) is False,
            "short unvalidated state flagged")


def fixture_pkce_good():
    v = "v" * 43
    flow = {
        "code_challenge": pkce.s256(v),
        "code_challenge_method": "S256",
        "code_verifier": v,
        "stored": True, "used": False, "validated": True,
    }
    return ("pkce good", pkce.ok([flow]) is True, "clean PKCE passes")


def fixture_pkce_bad():
    v = "v" * 43
    flow = {
        "code_challenge": pkce.s256(v),
        "code_challenge_method": "plain",
        "code_verifier": v,
        "stored": True, "used": False, "validated": True,
    }
    return ("pkce bad", pkce.ok([flow]) is False, "plain method flagged")


def fixture_idtoken_good():
    toks = [{"iss": "https://a.example", "sub": "1", "aud": "client-1",
             "nonce": "n1"}]
    pol = {"issuer": "https://a.example", "client_id": "client-1",
           "nonce": "n1"}
    return ("id-token good", idtoken.ok(toks, pol) is True,
            "clean token passes")


def fixture_idtoken_bad():
    toks = [{"iss": "https://a.example.evil", "sub": "1",
             "aud": "client-2", "nonce": "n2"}]
    pol = {"issuer": "https://a.example", "client_id": "client-1",
           "nonce": "n1"}
    return ("id-token bad", idtoken.ok(toks, pol) is False,
            "bad issuer/aud/nonce flagged")


def fixture_refresh_good():
    evs = [{"token": "t1", "family": "f1", "successor": "t2",
            "at": 1, "expires_at": 10}]
    pol = {"require_rotation": True, "require_sender_bound": False,
           "require_revoke_on_reuse": True}
    return ("refresh good", refresh.ok(evs, pol) is True,
            "clean rotation passes")


def fixture_refresh_bad():
    evs = [{"token": "t1", "family": "f1", "successor": "t2"},
           {"token": "t1", "family": "f1", "successor": "t3"}]
    pol = {"require_rotation": True, "require_sender_bound": False,
           "require_revoke_on_reuse": True}
    return ("refresh bad", refresh.ok(evs, pol) is False,
            "reused token flagged")


def fixture_logout_good():
    lo = {
        "iss": "https://op.example", "aud": "client-1",
        "sub": "user-1", "sid": "sid-1",
        "events": {logout.BACKCHANNEL_EVENT: {}},
        "iat": 1000, "now": 1010,
        "session_found": True, "session_active": False,
    }
    pol = {"issuer": "https://op.example", "client_id": "client-1",
           "now": 1010, "max_age": 300}
    return ("logout good", logout.ok([lo], pol) is True,
            "clean logout passes")


def fixture_logout_bad():
    lo = {
        "iss": "https://op.example", "aud": "client-1",
        "sub": "user-1", "sid": "sid-1",
        "events": {},
        "iat": 1000, "now": 1010,
        "session_found": True, "session_active": True,
    }
    pol = {"issuer": "https://op.example", "client_id": "client-1",
           "now": 1010, "max_age": 300}
    return ("logout bad", logout.ok([lo], pol) is False,
            "missing event and active session flagged")


def fixture_anchor_good():
    probs = [anchor._problem(id="a", severity="critical"),
             anchor._problem(id="b", severity="low")]
    pol = anchor._policy()
    return ("anchor severity good", anchor.ok(probs, pol) is True,
            "clean problems pass")


def fixture_anchor_bad():
    probs = [anchor._problem(id="a", severity="urgent")]
    pol = anchor._policy()
    return ("anchor severity bad", anchor.ok(probs, pol) is False,
            "invalid severity flagged")


def fixture_scope_good():
    grants = [scope._grant()]
    pol = scope._policy()
    return ("scope consent good", scope.ok(grants, pol) is True,
            "clean grant passes")


def fixture_scope_bad():
    grants = [scope._grant(granted=["openid", "profile", "email"])]
    pol = scope._policy()
    return ("scope consent bad", scope.ok(grants, pol) is False,
            "granted scope not consented flagged")


def fixture_tls_good():
    bindings = [tls._binding()]
    pol = tls._policy()
    return ("tls channel binding good", tls.ok(bindings, pol) is True,
            "clean binding passes")


def fixture_tls_bad():
    bindings = [tls._binding(presented={"jkt": "other"})]
    pol = tls._policy()
    return ("tls channel binding bad", tls.ok(bindings, pol) is False,
            "presented mismatch flagged")


def fixture_rplogout_good():
    sess = [rplogout._session()]
    pol = rplogout._policy()
    return ("rp-initiated-logout good", rplogout.ok(sess, pol) is True,
            "clean logout passes")


def fixture_rplogout_bad():
    sess = [rplogout._session(client_id="client-2")]
    pol = rplogout._policy()
    return ("rp-initiated-logout bad", rplogout.ok(sess, pol) is False,
            "client mismatch flagged")


def fixture_audience_good():
    toks = [audience._token()]
    pol = audience._policy()
    return ("audience restriction good", audience.ok(toks, pol) is True,
            "clean token passes")


def fixture_audience_bad():
    toks = [audience._token(aud="*")]
    pol = audience._policy()
    return ("audience restriction bad", audience.ok(toks, pol) is False,
            "wildcard audience flagged")


def default_fixtures():
    return [
        fixture_issuer_good, fixture_issuer_bad,
        fixture_jwt_good, fixture_jwt_bad,
        fixture_nonce_good, fixture_nonce_bad,
        fixture_dpop_good, fixture_dpop_bad,
        fixture_time_good, fixture_time_bad,
        fixture_redirect_good, fixture_redirect_bad,
        fixture_state_good, fixture_state_bad,
        fixture_pkce_good, fixture_pkce_bad,
        fixture_idtoken_good, fixture_idtoken_bad,
        fixture_refresh_good, fixture_refresh_bad,
        fixture_logout_good, fixture_logout_bad,
        fixture_anchor_good, fixture_anchor_bad,
        fixture_scope_good, fixture_scope_bad,
        fixture_tls_good, fixture_tls_bad,
        fixture_rplogout_good, fixture_rplogout_bad,
        fixture_audience_good, fixture_audience_bad,
    ]


def run_fixtures(fixtures):
    results = []
    for f in fixtures:
        name, ok, detail = f()
        results.append((name, ok, detail))
    return results


def report(results):
    passed = sum(1 for _, ok, _ in results if ok)
    failed = len(results) - passed
    lines = []
    for name, ok, detail in results:
        mark = "PASS" if ok else "FAIL"
        lines.append("%s: %s - %s" % (mark, name, detail))
    lines.append("")
    lines.append("passed: %d / %d" % (passed, len(results)))
    return "\n".join(lines), failed


def run():
    results = run_fixtures(default_fixtures())
    text, failed = report(results)
    print(text)
    print("")
    print("fixture corpus complete.")
    return 0 if failed == 0 else 1


def selftest():
    results = run_fixtures(default_fixtures())
    assert len(results) == 32
    text, failed = report(results)
    assert failed == 0, text
    assert "passed: 32 / 32" in text
    # a flipped expectation fails
    def badfix():
        return ("x", False, "d")
    r2 = run_fixtures([badfix])
    _, f2 = report(r2)
    assert f2 == 1
    print("selftest PASS")
    print("  32 fixtures, all pass")
    print("  good and bad cases per identity audit")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
