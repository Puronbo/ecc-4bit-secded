#!/usr/bin/env python3
"""Issuer-subject namespace audit: federated identity keying.

A federated identity is keyed by the (issuer, subject) pair, not by email
alone. Email can change or be reused. This tool audits a list of records
and flags keying mistakes: missing issuer/subject, sub collisions across
issuers, and email reuse across distinct identities.

  record       dict with iss, sub, email (optional)
  record_key   (iss, sub) key, or None if missing
  collisions   groups of records sharing a sub across issuers
  email_reuse  emails mapped to more than one (iss, sub)
  audit        list of problems (empty if none)
  ok           True if no problems
  identity_key (iss, sub) raw key, not collapsed

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def _get(rec, key):
    if isinstance(rec, dict):
        return rec.get(key)
    return getattr(rec, key, None)


def record_key(rec):
    iss = _get(rec, "iss")
    sub = _get(rec, "sub")
    if iss is None or sub is None:
        return None
    return (str(iss), str(sub))


def email_of(rec):
    return _get(rec, "email")


def sub_collisions(records):
    by_sub = {}
    for rec in records:
        sub = _get(rec, "sub")
        iss = _get(rec, "iss")
        if sub is None:
            continue
        by_sub.setdefault(str(sub), set()).add(
            None if iss is None else str(iss))
    out = {}
    for sub, issuers in by_sub.items():
        if len(issuers) > 1:
            out[sub] = sorted(issuers, key=lambda x: (x is None, x))
    return out


def email_reuse(records):
    by_email = {}
    for rec in records:
        em = email_of(rec)
        if em is None:
            continue
        key = record_key(rec)
        by_email.setdefault(str(em), set()).add(key)
    out = {}
    for em, keys in by_email.items():
        # None key means unkeyed record; count distinct non-None keys
        real = {k for k in keys if k is not None}
        if len(real) > 1 or (len(keys) > 1 and None in keys):
            out[em] = sorted(real, key=lambda x: (str(x),))
    return out


def email_only_records(records):
    out = []
    for rec in records:
        if record_key(rec) is None and email_of(rec) is not None:
            out.append(rec)
    return out


def audit(records):
    problems = []
    for rec in records:
        key = record_key(rec)
        if key is None:
            em = email_of(rec)
            if em is not None:
                problems.append("email-only key: %s" % em)
            else:
                problems.append("missing iss/sub: %s" % rec)
    for sub, issuers in sub_collisions(records).items():
        problems.append("sub collision without iss: %s (%s)"
                        % (sub, ", ".join(
                            "none" if i is None else i
                            for i in issuers)))
    for em, keys in email_reuse(records).items():
        problems.append("email reused across identities: %s" % em)
    return problems


def ok(records):
    return audit(records) == []


def identity_key(rec):
    # Identity stays the raw (iss, sub) pair, never email alone.
    return record_key(rec)


def run():
    records = [
        {"iss": "https://a.example", "sub": "123", "email": "x@e.com"},
        {"iss": "https://b.example", "sub": "123", "email": "x@e.com"},
        {"iss": "https://a.example", "sub": "456", "email": "y@e.com"},
        {"email": "z@e.com"},
    ]
    print("records:")
    for r in records:
        print("  %s" % r)
    print("")
    print("sub collisions:")
    for sub, issuers in sub_collisions(records).items():
        print("  %s -> %s" % (sub, issuers))
    print("")
    print("email reuse:")
    for em, keys in email_reuse(records).items():
        print("  %s -> %s" % (em, keys))
    print("")
    print("problems:")
    for p in audit(records):
        print("  - %s" % p)
    print("ok: %s" % ok(records))
    print("")
    print("identity key is (iss, sub), never email alone.")
    return 0


def selftest():
    r1 = {"iss": "a", "sub": "1", "email": "x@e.com"}
    r2 = {"iss": "b", "sub": "1", "email": "x@e.com"}
    r3 = {"iss": "a", "sub": "2", "email": "y@e.com"}
    assert record_key(r1) == ("a", "1")
    assert record_key({"email": "z@e.com"}) is None
    # sub collision
    coll = sub_collisions([r1, r2, r3])
    assert "1" in coll
    assert sub_collisions([r1, r3]) == {}
    # email reuse
    reuse = email_reuse([r1, r2, r3])
    assert "x@e.com" in reuse
    assert "y@e.com" not in reuse
    # email-only
    assert len(email_only_records([{"email": "z@e.com"}])) == 1
    assert email_only_records([r1]) == []
    # audit
    probs = audit([r1, r2])
    assert any("sub collision" in p for p in probs)
    probs2 = audit([r1, {"email": "z@e.com"}])
    assert any("email-only" in p for p in probs2)
    probs3 = audit([r1, r2])
    assert any("email reused" in p for p in probs3)
    assert audit([r1, r3]) == []
    assert ok([r1, r3]) is True
    assert ok([r1, r2]) is False
    # identity key not collapsed to email
    assert identity_key(r1) == ("a", "1")
    assert identity_key(r1) != identity_key(r2)
    # empty
    assert audit([]) == []
    assert ok([]) is True
    assert sub_collisions([]) == {}
    assert email_reuse([]) == {}
    assert email_only_records([]) == []

    print("selftest PASS")
    print("  record_key, collisions, email reuse")
    print("  email-only, audit, ok")
    print("  identity key, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
