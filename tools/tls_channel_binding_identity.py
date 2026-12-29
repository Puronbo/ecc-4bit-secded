#!/usr/bin/env python3
"""TLS channel binding audit: token bound to a key or certificate.

A token can carry a cnf (confirmation) claim that binds it to a key
(jkt, a JWK thumbprint) or a certificate (x5t#S256). The verifier must
check that the presented key or certificate matches and that the channel
is TLS. This tool audits binding records.

  binding   dict with token_cnf, presented, channel, binding_type
  policy    dict with require_tls and allowed binding types
  audit     list of problems (empty if none)
  ok        True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

CNF_KEYS = ("jkt", "x5t#S256", "x5t")
TLS_CHANNELS = ("https", "tls", "mtls")


def _cnf_thumbprint(cnf):
    if not isinstance(cnf, dict):
        return None
    for key in CNF_KEYS:
        val = cnf.get(key)
        if isinstance(val, str) and val.strip():
            return key, val.strip()
    return None


def audit(bindings, policy=None):
    problems = []
    if not isinstance(policy, dict):
        problems.append("policy: not a dict")
        policy = {}
    require_tls = bool(policy.get("require_tls", True))
    allowed = policy.get("allowed_types")
    if allowed is None:
        allowed = ["dpop", "mtls", "tls"]
    if not isinstance(allowed, (list, tuple)):
        problems.append("policy: allowed_types not a list")
        allowed = ["dpop", "mtls", "tls"]
    allowed = [str(x).strip() for x in allowed if str(x).strip()]
    allowed_set = set(allowed)

    for i, binding in enumerate(bindings):
        if not isinstance(binding, dict):
            problems.append("binding %d: not a dict" % i)
            continue
        cnf = binding.get("token_cnf")
        if not isinstance(cnf, dict) or not cnf:
            problems.append("binding %d: missing token cnf" % i)
            cnf_info = None
        else:
            cnf_info = _cnf_thumbprint(cnf)
            if cnf_info is None:
                problems.append("binding %d: cnf has no thumbprint" % i)

        presented = binding.get("presented")
        if not isinstance(presented, dict):
            problems.append("binding %d: presented not a dict" % i)
            pres_info = None
        else:
            pres_info = _cnf_thumbprint(presented)

        # match
        if cnf_info is not None and pres_info is not None:
            if cnf_info != pres_info:
                problems.append(
                    "binding %d: presented thumbprint mismatch" % i)
        elif cnf_info is not None and pres_info is None:
            problems.append("binding %d: missing presented thumbprint" % i)

        channel = binding.get("channel")
        if require_tls:
            if not isinstance(channel, str) or channel.strip().lower() \
                    not in TLS_CHANNELS:
                problems.append("binding %d: channel not TLS" % i)

        btype = binding.get("binding_type")
        if btype is not None:
            if not isinstance(btype, str) or not btype.strip():
                problems.append("binding %d: bad binding type" % i)
            else:
                btype = btype.strip()
                if btype not in allowed_set:
                    problems.append("binding %d: binding type not allowed" % i)
                # consistency: dpop -> jkt, mtls -> x5t#S256
                if cnf_info is not None:
                    key = cnf_info[0]
                    if btype == "dpop" and key != "jkt":
                        problems.append("binding %d: dpop needs jkt" % i)
                    if btype == "mtls" and key not in ("x5t#S256", "x5t"):
                        problems.append(
                            "binding %d: mtls needs cert thumbprint" % i)

    return problems


def ok(bindings, policy=None):
    return audit(bindings, policy) == []


def _binding(**kw):
    base = {
        "token_cnf": {"jkt": "thumb-1"},
        "presented": {"jkt": "thumb-1"},
        "channel": "https",
        "binding_type": "dpop",
    }
    base.update(kw)
    return base


def _policy(**kw):
    p = {"require_tls": True, "allowed_types": ["dpop", "mtls", "tls"]}
    p.update(kw)
    return p


def run():
    bindings = [
        _binding(),
        _binding(token_cnf={"x5t#S256": "cert-1"},
                presented={"x5t#S256": "cert-1"},
                binding_type="mtls"),
        _binding(presented={"jkt": "other"}),
        _binding(channel="http"),
        _binding(token_cnf={}),
        _binding(binding_type="foo"),
    ]
    policy = _policy()
    print("policy:", policy)
    print("bindings:")
    for b in bindings:
        print("  %s" % b)
    print("")
    print("problems:")
    for p in audit(bindings, policy):
        print("  - %s" % p)
    print("ok: %s" % ok(bindings, policy))
    print("")
    print("tokens must be bound to a matching key or cert over TLS.")
    return 0


def selftest():
    policy = _policy()
    good = [_binding()]
    assert audit(good, policy) == []
    assert ok(good, policy) is True
    # missing cnf
    assert any("missing token cnf" in p
               for p in audit([_binding(token_cnf=None)], policy))
    # cnf no thumbprint
    assert any("cnf has no thumbprint" in p
               for p in audit([_binding(token_cnf={"foo": "bar"})], policy))
    # presented not dict
    assert any("presented not a dict" in p
               for p in audit([_binding(presented=None)], policy))
    # presented mismatch
    assert any("presented thumbprint mismatch" in p
               for p in audit([_binding(presented={"jkt": "other"})],
                              policy))
    # missing presented thumbprint
    assert any("missing presented thumbprint" in p
               for p in audit([_binding(presented={})], policy))
    # channel not TLS
    assert any("channel not TLS" in p
               for p in audit([_binding(channel="http")], policy))
    # binding type not allowed
    assert any("binding type not allowed" in p
               for p in audit([_binding(binding_type="foo")], policy))
    # bad binding type shape
    assert any("bad binding type" in p
               for p in audit([_binding(binding_type="")], policy))
    # dpop needs jkt
    assert any("dpop needs jkt" in p
               for p in audit([_binding(token_cnf={"x5t#S256": "c"},
                                       presented={"x5t#S256": "c"},
                                       binding_type="dpop")], policy))
    # mtls needs cert
    assert any("mtls needs cert thumbprint" in p
               for p in audit([_binding(token_cnf={"jkt": "t"},
                                       presented={"jkt": "t"},
                                       binding_type="mtls")], policy))
    # mtls good
    assert audit([_binding(token_cnf={"x5t#S256": "c"},
                           presented={"x5t#S256": "c"},
                           binding_type="mtls")], policy) == []
    # policy not dict
    assert any("policy: not a dict" in p
               for p in audit(good, None))
    # policy bad allowed_types
    assert any("allowed_types not a list" in p
               for p in audit(good, {"allowed_types": 5}))
    # shape
    assert any("not a dict" in p for p in audit([None], policy))
    # empty list
    assert audit([], policy) == []
    assert ok([], policy) is True
    # no policy defaults (policy None -> problem)
    assert any("policy: not a dict" in p for p in audit(good, None))
    print("selftest PASS")
    print("  cnf, presented, match, channel")
    print("  binding type, dpop, mtls, policy, shape, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
