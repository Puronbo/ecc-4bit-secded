#!/usr/bin/env python3
"""JWT algorithm policy audit: accepted algorithms and key binding.

A valid signature is not enough. A verifier must accept only approved
algorithms, refuse "none", and bind each key to the algorithm it is for.
This tool audits a policy and token headers.

  policy        dict with allowed, keys
  allowed       list of accepted algorithms
  keys          map key id to an algorithm or alg list
  token_header  decoded JWT header, or None
  audit         list of problems (empty if none)
  ok            True if no problems
  token key     raw alg and kid, not collapsed

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import base64
import json
import sys


def _b64url(data):
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def _b64url_encode(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def make_token(alg, kid=None):
    header = {"alg": alg, "typ": "JWT"}
    if kid is not None:
        header["kid"] = kid
    raw = json.dumps(header, sort_keys=True).encode("utf-8")
    return _b64url_encode(raw) + ".sig"


def token_header(token):
    try:
        part = str(token).split(".")[0]
        data = json.loads(_b64url(part).decode("utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return None


def key_algs(value):
    if isinstance(value, dict):
        if "algs" in value:
            return [str(a) for a in value["algs"]]
        if "alg" in value:
            return [str(value["alg"])]
        return []
    if isinstance(value, str):
        return [value]
    return [str(a) for a in value]


def policy_problems(policy):
    problems = []
    allowed = policy.get("allowed") or []
    if not allowed:
        problems.append("no allowed algorithms")
    if any(str(a).lower() == "none" for a in allowed):
        problems.append("none accepted")
    if any("*" in str(a) for a in allowed):
        problems.append("wildcard algorithm allowed")
    keys = policy.get("keys") or {}
    seen = {}
    for kid, value in keys.items():
        algs = key_algs(value)
        if not algs:
            problems.append("key %s has no algorithm" % kid)
        if len(set(algs)) > 1:
            problems.append("key %s bound to several algorithms" % kid)
        material = value.get("key") if isinstance(value, dict) else None
        if material is not None:
            for other, prev in seen.items():
                if prev[0] == material and prev[1] != algs:
                    problems.append("same key material for %s and %s"
                                    % (other, kid))
            seen[kid] = (material, algs)
    return problems


def audit(policy, tokens):
    problems = policy_problems(policy)
    allowed = [str(a) for a in (policy.get("allowed") or [])]
    keys = policy.get("keys") or {}
    for tok in tokens:
        header = token_header(tok)
        if header is None:
            problems.append("malformed token header")
            continue
        alg = header.get("alg")
        if alg is None:
            problems.append("token has no alg")
            continue
        if alg not in allowed:
            problems.append("token alg not allowed: %s" % alg)
        kid = header.get("kid")
        if kid is None:
            if keys:
                problems.append("token has no kid")
            continue
        if kid not in keys:
            problems.append("token kid has no key: %s" % kid)
            continue
        algs = key_algs(keys[kid])
        if algs and alg not in algs:
            problems.append("key %s is for %s, token uses %s"
                            % (kid, ",".join(algs), alg))
    return problems


def ok(policy, tokens):
    return audit(policy, tokens) == []


def run():
    policy = {
        "allowed": ["RS256", "ES256"],
        "keys": {"k1": "RS256", "k2": "ES256"},
    }
    tokens = [make_token("RS256", "k1"), make_token("HS256", "k2")]
    print("policy:", policy)
    print("problems:")
    for p in audit(policy, tokens):
        print("  - %s" % p)
    print("ok: %s" % ok(policy, tokens))
    print("")
    print("tokens are checked by alg and kid, not by signature alone.")
    return 0


def selftest():
    good = {"allowed": ["RS256", "ES256"],
            "keys": {"k1": "RS256", "k2": "ES256"}}
    tok_good = make_token("RS256", "k1")
    assert token_header(tok_good)["alg"] == "RS256"
    assert token_header("not-a-token") is None
    assert audit(good, [tok_good]) == []
    assert ok(good, [tok_good]) is True
    # none accepted
    bad_none = {"allowed": ["none"]}
    assert any("none" in p for p in audit(bad_none, []))
    # wildcard
    bad_wild = {"allowed": ["*"]}
    assert any("wildcard" in p for p in audit(bad_wild, []))
    # no allowed
    assert any("no allowed" in p for p in audit({}, []))
    # token alg not allowed
    probs = audit(good, [make_token("HS256", "k1")])
    assert any("not allowed" in p for p in probs)
    # key/alg mismatch
    probs = audit(good, [make_token("ES256", "k1")])
    assert any("is for RS256" in p for p in probs)
    # same key bound to several algorithms
    multi = {"allowed": ["RS256", "ES256"],
             "keys": {"k1": ["RS256", "ES256"]}}
    assert any("several" in p for p in audit(multi, []))
    # same key material across algs
    same = {"allowed": ["RS256", "ES256"],
            "keys": {"k1": {"alg": "RS256", "key": "m"},
                     "k2": {"alg": "ES256", "key": "m"}}}
    assert any("same key material" in p for p in audit(same, []))
    # missing kid and unknown kid
    assert any("no kid" in p for p in audit(good, [make_token("RS256")]))
    probs = audit(good, [make_token("RS256", "k9")])
    assert any("no key" in p for p in probs)
    # malformed and empty
    assert any("malformed" in p for p in audit(good, ["bad"]))
    assert audit(good, []) == []
    assert ok(good, []) is True
    print("selftest PASS")
    print("  policy, allowed, keys, token header")
    print("  none, wildcard, mismatch, key reuse")
    print("  malformed, unknown kid, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
