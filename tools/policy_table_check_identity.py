#!/usr/bin/env python3
"""Policy table check audit: policy tables must be sane.

Identity audits take policy tables as input (allowed algorithms,
registered URIs, lifetimes, scopes, and so on). A bad table makes an
audit pass or fail for the wrong reason. This tool checks each policy
table for emptiness, wildcards, and sane ranges.

  table     dict with a kind and the policy fields
  audit     list of problems (empty if none)
  ok        True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

KINDS = ("jwt", "redirect", "time", "scope", "refresh",
         "logout", "anchor")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _str_list(value):
    if not isinstance(value, (list, tuple)):
        return None
    out = []
    for x in value:
        if not isinstance(x, str) or not x.strip():
            return None
        out.append(x.strip())
    return out


def _has_wildcard(values):
    for v in values:
        if "*" in v:
            return True
    return False


def _check_jwt(table, i, problems):
    allowed = table.get("allowed")
    a = _str_list(allowed)
    if a is None:
        problems.append("table %d: allowed not a list of strings" % i)
    else:
        if not a:
            problems.append("table %d: allowed algorithms empty" % i)
        if _has_wildcard(a):
            problems.append("table %d: wildcard in allowed algorithms" % i)
    keys = table.get("keys")
    if keys is not None:
        if not isinstance(keys, dict):
            problems.append("table %d: keys not a dict" % i)
        else:
            for k, v in keys.items():
                if not isinstance(k, str) or not k.strip():
                    problems.append("table %d: bad key id" % i)
                if not isinstance(v, str) or not v.strip():
                    problems.append("table %d: bad key algorithm" % i)
                elif a is not None and v.strip() not in a:
                    problems.append("table %d: key algorithm not allowed" % i)


def _check_redirect(table, i, problems):
    registered = table.get("registered")
    r = _str_list(registered)
    if r is None:
        problems.append("table %d: registered not a list of strings" % i)
    else:
        if not r:
            problems.append("table %d: registered URIs empty" % i)
        if _has_wildcard(r):
            problems.append("table %d: wildcard in registered URIs" % i)
    allow = table.get("allow_localhost_http")
    if allow is not None and not isinstance(allow, bool):
        problems.append("table %d: allow_localhost_http not a bool" % i)


def _check_time(table, i, problems):
    now = table.get("now")
    if now is not None and not _is_int(now):
        problems.append("table %d: now not an int" % i)
    ml = table.get("max_lifetime")
    if ml is not None:
        if not _is_int(ml) or ml <= 0:
            problems.append("table %d: max_lifetime not positive" % i)
    ms = table.get("max_skew")
    if ms is not None:
        if not _is_int(ms) or ms < 0:
            problems.append("table %d: max_skew negative" % i)


def _check_scope(table, i, problems):
    allowed = table.get("allowed_scopes")
    a = _str_list(allowed)
    if a is None:
        problems.append("table %d: allowed_scopes not a list of strings" % i)
    else:
        if not a:
            problems.append("table %d: allowed_scopes empty" % i)
        if _has_wildcard(a):
            problems.append("table %d: wildcard in allowed_scopes" % i)
    sensitive = table.get("sensitive_scopes")
    if sensitive is not None:
        s = _str_list(sensitive)
        if s is None:
            problems.append("table %d: sensitive_scopes not a list of strings"
                            % i)
        elif a is not None:
            for sc in s:
                if sc not in a:
                    problems.append("table %d: sensitive scope not allowed: %s"
                                    % (i, sc))


def _check_refresh(table, i, problems):
    for key in ("require_rotation", "require_sender_bound",
                "require_revoke_on_reuse"):
        val = table.get(key)
        if val is not None and not isinstance(val, bool):
            problems.append("table %d: %s not a bool" % (i, key))


def _check_logout(table, i, problems):
    issuer = table.get("issuer")
    if issuer is not None:
        if not isinstance(issuer, str) or not issuer.strip():
            problems.append("table %d: issuer empty" % i)
    client = table.get("client_id")
    if client is not None:
        if not isinstance(client, str) or not client.strip():
            problems.append("table %d: client_id empty" % i)
    now = table.get("now")
    if now is not None and not _is_int(now):
        problems.append("table %d: now not an int" % i)
    ma = table.get("max_age")
    if ma is not None:
        if not _is_int(ma) or ma <= 0:
            problems.append("table %d: max_age not positive" % i)


def _check_anchor(table, i, problems):
    allowed = table.get("allowed")
    a = _str_list(allowed)
    if a is None:
        problems.append("table %d: allowed not a list of strings" % i)
    else:
        if not a:
            problems.append("table %d: allowed severities empty" % i)
        if _has_wildcard(a):
            problems.append("table %d: wildcard in allowed severities" % i)
    ro = table.get("require_order")
    if ro is not None and not isinstance(ro, bool):
        problems.append("table %d: require_order not a bool" % i)


_CHECKERS = {
    "jwt": _check_jwt,
    "redirect": _check_redirect,
    "time": _check_time,
    "scope": _check_scope,
    "refresh": _check_refresh,
    "logout": _check_logout,
    "anchor": _check_anchor,
}


def audit(tables):
    problems = []
    if not isinstance(tables, (list, tuple)):
        problems.append("tables: not a list")
        return problems
    for i, table in enumerate(tables):
        if not isinstance(table, dict):
            problems.append("table %d: not a dict" % i)
            continue
        kind = table.get("kind")
        if not isinstance(kind, str) or not kind.strip():
            problems.append("table %d: missing kind" % i)
            continue
        kind = kind.strip()
        if kind not in KINDS:
            problems.append("table %d: unknown kind %s" % (i, kind))
            continue
        _CHECKERS[kind](table, i, problems)
    return problems


def ok(tables):
    return audit(tables) == []


def _table(kind, **kw):
    t = {"kind": kind}
    t.update(kw)
    return t


def _good_tables():
    return [
        _table("jwt", allowed=["RS256", "ES256"],
               keys={"k1": "RS256"}),
        _table("redirect",
               registered=["https://a.example/callback"],
               allow_localhost_http=True),
        _table("time", now=1000, max_lifetime=3600, max_skew=60),
        _table("scope", allowed_scopes=["openid", "profile", "email"],
               sensitive_scopes=["email"]),
        _table("refresh", require_rotation=True,
               require_sender_bound=False,
               require_revoke_on_reuse=True),
        _table("logout", issuer="https://op.example",
               client_id="client-1", now=1010, max_age=300),
        _table("anchor", allowed=["critical", "high", "low"],
               require_order=True),
    ]


def run():
    tables = _good_tables() + [
        _table("jwt", allowed=[], keys={"k1": "RS256"}),
        _table("jwt", allowed=["RS256", "*"]),
        _table("redirect", registered=[]),
        _table("redirect", registered=["https://a.example/*"]),
        _table("time", max_lifetime=0, max_skew=-1),
        _table("scope", allowed_scopes=[], sensitive_scopes=["email"]),
        _table("scope", allowed_scopes=["openid"], sensitive_scopes=["email"]),
        _table("refresh", require_rotation="yes"),
        _table("logout", issuer="", max_age=0),
        _table("anchor", allowed=[]),
        _table("anchor", allowed=["critical", "*"]),
    ]
    print("tables:")
    for t in tables:
        print("  %s" % t)
    print("")
    print("problems:")
    for p in audit(tables):
        print("  - %s" % p)
    print("ok: %s" % ok(tables))
    print("")
    print("policy tables must be non-empty and free of")
    print("wildcards and bad ranges.")
    return 0


def selftest():
    good = _good_tables()
    assert audit(good) == []
    assert ok(good) is True
    # empty tables list
    assert audit([]) == []
    assert ok([]) is True
    # not a list
    assert any("tables: not a list" in p for p in audit("bad"))
    # non-dict table
    assert any("not a dict" in p for p in audit([None]))
    # missing kind
    assert any("missing kind" in p for p in audit([{}]))
    # unknown kind
    assert any("unknown kind" in p for p in audit([{"kind": "foo"}]))
    # jwt empty allowed
    assert any("allowed algorithms empty" in p
               for p in audit([_table("jwt", allowed=[])]))
    # jwt wildcard
    assert any("wildcard in allowed algorithms" in p
               for p in audit([_table("jwt", allowed=["RS256", "*"])]))
    # jwt allowed not list
    assert any("allowed not a list of strings" in p
               for p in audit([_table("jwt", allowed="RS256")]))
    # jwt bad keys
    assert any("keys not a dict" in p
               for p in audit([_table("jwt", allowed=["RS256"],
                                      keys="bad")]))
    assert any("bad key id" in p
               for p in audit([_table("jwt", allowed=["RS256"],
                                      keys={"": "RS256"})]))
    assert any("bad key algorithm" in p
               for p in audit([_table("jwt", allowed=["RS256"],
                                      keys={"k1": 5})]))
    assert any("key algorithm not allowed" in p
               for p in audit([_table("jwt", allowed=["RS256"],
                                      keys={"k1": "HS256"})]))
    # redirect empty
    assert any("registered URIs empty" in p
               for p in audit([_table("redirect", registered=[])]))
    # redirect wildcard
    assert any("wildcard in registered URIs" in p
               for p in audit([_table("redirect",
                                      registered=["https://a.example/*"])]))
    # redirect registered not list
    assert any("registered not a list of strings" in p
               for p in audit([_table("redirect", registered=5)]))
    # redirect allow_localhost_http not bool
    assert any("allow_localhost_http not a bool" in p
               for p in audit([_table("redirect",
                                      registered=["https://a.example/cb"],
                                      allow_localhost_http="yes")]))
    # time max_lifetime
    assert any("max_lifetime not positive" in p
               for p in audit([_table("time", max_lifetime=0)]))
    # time max_skew
    assert any("max_skew negative" in p
               for p in audit([_table("time", max_skew=-1)]))
    # time now not int
    assert any("now not an int" in p
               for p in audit([_table("time", now="now")]))
    # scope empty
    assert any("allowed_scopes empty" in p
               for p in audit([_table("scope", allowed_scopes=[])]))
    # scope wildcard
    assert any("wildcard in allowed_scopes" in p
               for p in audit([_table("scope",
                                      allowed_scopes=["openid", "*"])]))
    # scope allowed not list
    assert any("allowed_scopes not a list of strings" in p
               for p in audit([_table("scope", allowed_scopes=5)]))
    # scope sensitive not allowed
    assert any("sensitive scope not allowed" in p
               for p in audit([_table("scope",
                                      allowed_scopes=["openid"],
                                      sensitive_scopes=["email"])]))
    # scope sensitive not list
    assert any("sensitive_scopes not a list of strings" in p
               for p in audit([_table("scope",
                                      allowed_scopes=["openid"],
                                      sensitive_scopes=5)]))
    # refresh not bool
    assert any("not a bool" in p
               for p in audit([_table("refresh", require_rotation="yes")]))
    # logout empty issuer
    assert any("issuer empty" in p
               for p in audit([_table("logout", issuer="")]))
    # logout max_age
    assert any("max_age not positive" in p
               for p in audit([_table("logout", max_age=0)]))
    # logout now not int
    assert any("now not an int" in p
               for p in audit([_table("logout", now="x")]))
    # anchor empty
    assert any("allowed severities empty" in p
               for p in audit([_table("anchor", allowed=[])]))
    # anchor wildcard
    assert any("wildcard in allowed severities" in p
               for p in audit([_table("anchor", allowed=["critical", "*"])]))
    # anchor require_order not bool
    assert any("require_order not a bool" in p
               for p in audit([_table("anchor", allowed=["critical"],
                                      require_order="yes")]))
    print("selftest PASS")
    print("  jwt, redirect, time, scope, refresh,")
    print("  logout, anchor, empty, wildcard, range, shape")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
