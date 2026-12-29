#!/usr/bin/env python3
"""OIDC scope and consent policy audit.

An authorization request asks for scopes. The user consents to some of
them, and the issued token must carry only consented scopes. Consent must
be recorded, sensitive scopes need explicit consent, and a change in
scopes needs fresh consent. This tool audits grant records.

  grant     dict with requested, consented, granted scopes, consent
            flags, and optional prior grant
  policy    dict with allowed scopes, sensitive scopes, and options
  audit     list of problems (empty if none)
  ok        True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def _scopes(value):
    if not isinstance(value, (list, tuple, set)):
        return None
    out = []
    for x in value:
        if not isinstance(x, str) or not x.strip():
            return None
        out.append(x.strip())
    return out


def _norm(scopes):
    return sorted(set(scopes)) if scopes is not None else None


def audit(grants, policy=None):
    problems = []
    if not isinstance(policy, dict):
        problems.append("policy: not a dict")
        policy = {}
    allowed = policy.get("allowed_scopes")
    if allowed is None:
        allowed = None
    else:
        a = _scopes(allowed)
        if a is None:
            problems.append("policy: allowed_scopes not a list of strings")
            allowed = None
        else:
            allowed = a
    sensitive = policy.get("sensitive_scopes", [])
    s = _scopes(sensitive) if sensitive is not None else []
    if sensitive is not None and s is None:
        problems.append("policy: sensitive_scopes not a list of strings")
        s = []
    sensitive = s
    require_recorded = bool(policy.get("require_consent_recorded", True))
    require_reconsent = bool(policy.get("require_reconsent_on_change", True))
    explicit_all = bool(policy.get("require_explicit_for_sensitive", True))

    seen_granted = {}
    for i, grant in enumerate(grants):
        if not isinstance(grant, dict):
            problems.append("grant %d: not a dict" % i)
            continue
        req = _scopes(grant.get("requested"))
        if req is None:
            problems.append("grant %d: requested not a list of strings" % i)
            req = []
        cons = _scopes(grant.get("consented"))
        if cons is None:
            problems.append("grant %d: consented not a list of strings" % i)
            cons = []
        gran = _scopes(grant.get("granted"))
        if gran is None:
            problems.append("grant %d: granted not a list of strings" % i)
            gran = []

        req_set = set(req)
        cons_set = set(cons)
        gran_set = set(gran)

        # requested scopes must be allowed
        if allowed is not None:
            for sc in req_set:
                if sc not in allowed:
                    problems.append("grant %d: requested scope not allowed: %s"
                                    % (i, sc))
        # consented must be subset of requested
        for sc in cons_set:
            if sc not in req_set:
                problems.append("grant %d: consented scope not requested: %s"
                                % (i, sc))
        # granted must be subset of consented (no escalation)
        for sc in gran_set:
            if sc not in cons_set:
                problems.append("grant %d: granted scope not consented: %s"
                                % (i, sc))

        # consent recorded
        if require_recorded and not grant.get("consent_recorded"):
            problems.append("grant %d: consent not recorded" % i)

        # sensitive scopes need explicit consent
        if explicit_all:
            explicit = grant.get("explicit_consent", False)
            explicit_set = set()
            if isinstance(explicit, (list, tuple, set)):
                es = _scopes(explicit)
                if es is not None:
                    explicit_set = set(es)
            elif explicit is True:
                explicit_set = set(sensitive)
            for sc in sensitive:
                if sc in cons_set and sc not in explicit_set:
                    problems.append("grant %d: sensitive scope %s lacks "
                                    "explicit consent" % (i, sc))

        # re-consent on scope change
        prior = grant.get("prior_granted", None)
        if prior is not None:
            p = _scopes(prior)
            if p is None:
                problems.append("grant %d: prior_granted not a list of strings"
                                % i)
                p = []
            prior_set = set(p)
            changed = (gran_set != prior_set) or (req_set != prior_set)
            if require_reconsent and changed and not grant.get("reconsented"):
                problems.append("grant %d: scope change requires re-consent"
                                % i)

        # duplicate scope entries
        if len(req) != len(req_set):
            problems.append("grant %d: duplicate requested scope" % i)
        if len(cons) != len(cons_set):
            problems.append("grant %d: duplicate consented scope" % i)
        if len(gran) != len(gran_set):
            problems.append("grant %d: duplicate granted scope" % i)

    return problems


def ok(grants, policy=None):
    return audit(grants, policy) == []


def _grant(**kw):
    base = {
        "requested": ["openid", "profile"],
        "consented": ["openid", "profile"],
        "granted": ["openid", "profile"],
        "consent_recorded": True,
        "explicit_consent": False,
    }
    base.update(kw)
    return base


def _policy(**kw):
    p = {
        "allowed_scopes": ["openid", "profile", "email", "offline_access"],
        "sensitive_scopes": ["email"],
        "require_consent_recorded": True,
        "require_reconsent_on_change": True,
        "require_explicit_for_sensitive": True,
    }
    p.update(kw)
    return p


def run():
    grants = [
        _grant(),
        _grant(requested=["openid", "profile", "email"],
               consented=["openid", "profile", "email"],
               granted=["openid", "profile", "email"],
               explicit_consent=["email"]),
        _grant(granted=["openid", "profile", "email"]),
        _grant(consent_recorded=False),
        _grant(requested=["openid", "admin"],
               consented=["openid", "admin"],
               granted=["openid", "admin"]),
        _grant(requested=["openid", "profile", "email"],
               consented=["openid", "profile"],
               granted=["openid", "profile", "email"]),
        _grant(prior_granted=["openid", "profile"],
               granted=["openid", "profile", "email"],
               consented=["openid", "profile", "email"],
               reconsented=False),
    ]
    policy = _policy()
    print("policy:", policy)
    print("grants:")
    for g in grants:
        print("  %s" % g)
    print("")
    print("problems:")
    for p in audit(grants, policy):
        print("  - %s" % p)
    print("ok: %s" % ok(grants, policy))
    print("")
    print("scopes must be allowed, consented, and granted only with consent.")
    return 0


def selftest():
    policy = _policy()
    good = [_grant()]
    assert audit(good, policy) == []
    assert ok(good, policy) is True
    # missing requested list
    assert any("requested not a list" in p
               for p in audit([_grant(requested=None)], policy))
    # unknown scope
    assert any("requested scope not allowed" in p
               for p in audit([_grant(requested=["openid", "admin"],
                                      consented=["openid", "admin"],
                                      granted=["openid", "admin"])],
                              policy))
    # consented not requested
    assert any("consented scope not requested" in p
               for p in audit([_grant(consented=["openid", "email"])],
                              policy))
    # granted not consented (escalation)
    assert any("granted scope not consented" in p
               for p in audit([_grant(granted=["openid", "profile", "email"])],
                              policy))
    # consent not recorded
    assert any("consent not recorded" in p
               for p in audit([_grant(consent_recorded=False)], policy))
    # sensitive lacks explicit consent
    assert any("sensitive scope email lacks explicit consent" in p
               for p in audit([_grant(requested=["openid", "email"],
                                      consented=["openid", "email"],
                                      granted=["openid", "email"])],
                              policy))
    # explicit consent passes
    assert audit([_grant(requested=["openid", "email"],
                         consented=["openid", "email"],
                         granted=["openid", "email"],
                         explicit_consent=["email"])], policy) == []
    # re-consent required
    assert any("scope change requires re-consent" in p
               for p in audit([_grant(requested=["openid", "profile", "email"],
                                      prior_granted=["openid", "profile"],
                                      granted=["openid", "profile", "email"],
                                      consented=["openid", "profile", "email"],
                                      reconsented=False)], policy))
    # re-consented passes
    assert audit([_grant(requested=["openid", "profile", "email"],
                         prior_granted=["openid", "profile"],
                         granted=["openid", "profile", "email"],
                         consented=["openid", "profile", "email"],
                         reconsented=True,
                         explicit_consent=["email"])], policy) == []
    # duplicate scope
    assert any("duplicate requested scope" in p
               for p in audit([_grant(requested=["openid", "openid"])],
                              policy))
    # policy not a dict
    assert any("policy: not a dict" in p for p in audit(good, None))
    # policy bad allowed list
    assert any("allowed_scopes not a list" in p
               for p in audit(good, {"allowed_scopes": "bad"}))
    # policy bad sensitive list
    assert any("sensitive_scopes not a list" in p
               for p in audit(good, {"sensitive_scopes": 5}))
    # shape
    assert any("not a dict" in p for p in audit([None], policy))
    # empty
    assert audit([], policy) == []
    assert ok([], policy) is True
    # no policy (not a dict)
    assert any("policy: not a dict" in p
               for p in audit([_grant()], None))
    print("selftest PASS")
    print("  allowed, consented, granted, recorded")
    print("  sensitive, re-consent, duplicate, policy, shape, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
