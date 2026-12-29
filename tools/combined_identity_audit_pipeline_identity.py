#!/usr/bin/env python3
"""Combined identity audit pipeline: run several audits on one record.

One identity record can fail in several ways at once. This tool runs
the issuer-subject, JWT algorithm, OIDC nonce, DPoP proof, token time,
OIDC redirect URI, OIDC state, PKCE, ID token binding, refresh token
rotation, back-channel logout, anchor problem severity, OIDC scope and
consent, and TLS channel binding audits on one sample record and returns
each result together.

  sample        dict with policy, tokens, flows, proof, request,
                seen, claims, time_policy, records,
                redirect_policy, redirect_uri, state_flows,
                pkce_flows, id_tokens, id_token_policy
  audit         list of (tool name, problems) pairs
  ok            True if every audit has no problems
  failed        tools with at least one problem

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import dpop_proof_policy_identity as dpop
import identity_token_time_policy_identity as times
import issuer_subject_namespace_audit_identity as issuer
import jwt_algorithm_policy_identity as jwt
import oidc_nonce_policy_identity as oidc
import oidc_pkce_policy_identity as pkce
import oidc_redirect_uri_policy_identity as redirect
import oidc_state_policy_identity as state
import id_token_binding_identity as idtoken
import refresh_token_rotation_reuse_identity as refresh
import oidc_backchannel_logout_identity as logout
import oidc_rp_initiated_logout_identity as rplogout
import oidc_audience_restriction_identity as audience
import anchor_problem_severity_identity as anchor
import oidc_scope_consent_policy_identity as scope
import tls_channel_binding_identity as tls


def audit(sample):
    out = []
    out.append(("issuer-subject", issuer.audit(sample.get("records", []))))
    out.append(("jwt", jwt.audit(sample.get("policy", {}),
                                 sample.get("tokens", []))))
    out.append(("oidc-nonce", oidc.audit(sample.get("flows", []))))
    out.append(("dpop", dpop.proof_problems(sample.get("proof", {}),
                                           sample.get("request", {}),
                                           sample.get("seen", set()))))
    out.append(("token-time", times.lifetime_problems(
        sample.get("claims", {}), sample.get("time_policy", {}))))
    out.append(("oidc-redirect", redirect.audit(
        sample.get("redirect_policy", {}),
        sample.get("redirect_uri", ""))))
    out.append(("oidc-state", state.audit(sample.get("state_flows", []))))
    out.append(("pkce", pkce.audit(sample.get("pkce_flows", []))))
    out.append(("id-token", idtoken.audit(sample.get("id_tokens", []),
                                           sample.get("id_token_policy",
                                                      {}))))
    out.append(("refresh", refresh.audit(
        sample.get("refresh_tokens", []),
        sample.get("refresh_policy", {}))))
    out.append(("backchannel-logout", logout.audit(
        sample.get("logouts", []),
        sample.get("logout_policy", {}))))
    out.append(("rp-initiated-logout", rplogout.audit(
        sample.get("rp_logouts", []),
        sample.get("rp_logout_policy", {}))))
    out.append(("anchor-severity", anchor.audit(
        sample.get("anchor_problems", []),
        sample.get("anchor_policy", {}))))
    out.append(("scope-consent", scope.audit(
        sample.get("scope_grants", []),
        sample.get("scope_policy", {}))))
    out.append(("tls-channel-binding", tls.audit(
        sample.get("tls_bindings", []),
        sample.get("tls_policy", {}))))
    out.append(("audience-restriction", audience.audit(
        sample.get("audience_tokens", []),
        sample.get("audience_policy", {}))))
    return out


def ok(sample):
    return all(probs == [] for _, probs in audit(sample))


def failed(sample):
    return [name for name, probs in audit(sample) if probs]


def sample_record():
    header = jwt.make_token("RS256", "k1")
    return {
        "records": [{"iss": "https://a.example", "sub": "1",
                     "email": "x@e.com"}],
        "policy": {"allowed": ["RS256"],
                   "keys": {"k1": "RS256"}},
        "tokens": [header],
        "flows": [{"nonce": "n1", "stored": True, "used": False,
                   "validated": True}],
        "proof": {"jti": "p1", "htm": "POST",
                  "htu": "https://a.example/api", "iat": 990},
        "request": {"method": "POST",
                    "url": "https://a.example/api",
                    "now": 1000, "max_age": 300},
        "seen": set(),
        "claims": {"iat": 900, "exp": 1900},
        "time_policy": {"now": 1000, "max_lifetime": 3600,
                        "max_skew": 60},
        "redirect_policy": {
            "registered": ["https://a.example/callback"],
            "allow_localhost_http": True,
        },
        "redirect_uri": "https://a.example/callback",
        "state_flows": [{
            "state": "s-0123456789abcdef",
            "stored": True,
            "used": False,
            "validated": True,
            "redirect_uri": "https://a.example/callback",
            "bound_redirect_uri": "https://a.example/callback",
        }],
        "pkce_flows": [{
            "code_challenge": pkce.s256("v" * 43),
            "code_challenge_method": "S256",
            "code_verifier": "v" * 43,
            "stored": True,
            "used": False,
            "validated": True,
        }],
        "id_token_policy": {
            "issuer": "https://a.example",
            "client_id": "client-1",
            "nonce": "n1",
        },
        "id_tokens": [{
            "iss": "https://a.example",
            "sub": "1",
            "aud": "client-1",
            "nonce": "n1",
        }],
        "refresh_policy": {
            "require_rotation": True,
            "require_sender_bound": False,
            "require_revoke_on_reuse": True,
        },
        "refresh_tokens": [{
            "token": "r1",
            "family": "f1",
            "successor": "r2",
            "at": 1,
            "expires_at": 10,
        }],
        "logout_policy": {
            "issuer": "https://op.example",
            "client_id": "client-1",
            "now": 1010,
            "max_age": 300,
        },
        "logouts": [{
            "iss": "https://op.example",
            "aud": "client-1",
            "sub": "user-1",
            "sid": "sid-1",
            "events": {logout.BACKCHANNEL_EVENT: {}},
            "iat": 1000,
            "now": 1010,
            "session_found": True,
            "session_active": False,
        }],
        "rp_logout_policy": rplogout._policy(),
        "rp_logouts": [rplogout._session()],
        "audience_policy": audience._policy(),
        "audience_tokens": [audience._token()],
        "anchor_policy": {
            "allowed": list(anchor.SEVERITIES),
            "require_order": True,
        },
        "anchor_problems": [
            anchor._problem(id="a", kind="dropped parent",
                            severity="critical"),
            anchor._problem(id="b", kind="dangling parent",
                            severity="low"),
        ],
        "scope_policy": scope._policy(),
        "scope_grants": [scope._grant()],
        "tls_policy": tls._policy(),
        "tls_bindings": [tls._binding()],
    }


def run():
    sample = sample_record()
    print("audits:")
    for name, probs in audit(sample):
        print("  %s: %s" % (name, "ok" if not probs else probs))
    print("ok: %s" % ok(sample))
    print("failed: %s" % failed(sample))
    print("")
    print("one record is checked by all audits together.")
    return 0


def selftest():
    good = sample_record()
    assert ok(good) is True
    assert failed(good) == []
    # one bad issuer record and bad JWT token
    bad = sample_record()
    bad["records"] = [{"email": "z@e.com"}]
    bad["tokens"] = [jwt.make_token("HS256", "k1")]
    assert ok(bad) is False
    names = failed(bad)
    assert "issuer-subject" in names and "jwt" in names
    # bad nonce, proof, and time
    bad2 = sample_record()
    bad2["flows"] = [{"nonce": "n1", "stored": True, "used": True,
                      "validated": True}]
    bad2["proof"] = {"jti": "p1", "htm": "GET",
                     "htu": "https://a.example/api", "iat": 990}
    bad2["claims"] = {"iat": 900, "exp": 5000}
    names2 = failed(bad2)
    assert "oidc-nonce" in names2
    assert "dpop" in names2
    assert "token-time" in names2
    # bad redirect URI: unregistered prefix
    bad3 = sample_record()
    bad3["redirect_uri"] = "https://a.example/callback/evil"
    names3 = failed(bad3)
    assert "oidc-redirect" in names3
    assert len(names3) == 1
    # bad state: short and unvalidated
    bad4 = sample_record()
    bad4["state_flows"] = [dict(bad4["state_flows"][0], state="short",
                                validated=False)]
    names4 = failed(bad4)
    assert "oidc-state" in names4
    assert len(names4) == 1
    # bad ID token: issuer suffix, wrong audience, nonce not echoed
    bad5 = sample_record()
    tok = dict(bad5["id_tokens"][0])
    bad5["id_tokens"] = [dict(tok, iss="https://a.example.evil",
                              aud="client-2", nonce="n2")]
    names5 = failed(bad5)
    assert names5 == ["id-token"]
    # bad PKCE: plain method
    bad6 = sample_record()
    bad6["pkce_flows"] = [dict(bad6["pkce_flows"][0],
                              code_challenge_method="plain")]
    names6 = failed(bad6)
    assert names6 == ["pkce"]
    # bad refresh: reused token
    bad7 = sample_record()
    bad7["refresh_tokens"] = [
        {"token": "r1", "family": "f1", "successor": "r2"},
        {"token": "r1", "family": "f1", "successor": "r3"},
    ]
    names7 = failed(bad7)
    assert names7 == ["refresh"]
    # bad back-channel logout: issuer mismatch
    bad8 = sample_record()
    bad8["logouts"] = [logout._logout(
        iss="https://op.example.evil")]
    names8 = failed(bad8)
    assert names8 == ["backchannel-logout"]
    # bad anchor severity: invalid severity
    bad9 = sample_record()
    bad9["anchor_problems"] = [
        anchor._problem(severity="urgent")]
    names9 = failed(bad9)
    assert names9 == ["anchor-severity"]
    # bad scope-consent: granted scope not consented
    bad10 = sample_record()
    bad10["scope_grants"] = [
        scope._grant(granted=["openid", "profile", "email"])]
    names10 = failed(bad10)
    assert names10 == ["scope-consent"]
    # bad tls-channel-binding: presented thumbprint mismatch
    bad11 = sample_record()
    bad11["tls_bindings"] = [
        tls._binding(presented={"jkt": "other"})]
    names11 = failed(bad11)
    assert names11 == ["tls-channel-binding"]
    # bad rp-initiated-logout: client mismatch
    bad12 = sample_record()
    bad12["rp_logouts"] = [rplogout._session(client_id="client-2")]
    names12 = failed(bad12)
    assert names12 == ["rp-initiated-logout"]
    # bad audience-restriction: wildcard audience
    bad13 = sample_record()
    bad13["audience_tokens"] = [audience._token(aud="*")]
    names13 = failed(bad13)
    assert names13 == ["audience-restriction"]
    out = audit(good)
    assert [name for name, _ in out] == [
        "issuer-subject", "jwt", "oidc-nonce", "dpop", "token-time",
        "oidc-redirect", "oidc-state", "pkce", "id-token", "refresh",
        "backchannel-logout", "rp-initiated-logout", "anchor-severity",
        "scope-consent", "tls-channel-binding", "audience-restriction"]
    print("selftest PASS")
    print("  issuer-subject, jwt, oidc-nonce, dpop, token-time,")
    print("  oidc-redirect, oidc-state, pkce, id-token, refresh,")
    print("  backchannel-logout, anchor-severity, scope-consent,")
    print("  tls-channel-binding")
    print("  all ok, single failure, multi failure")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
