#!/usr/bin/env python3
"""OIDC nonce policy audit: login transaction nonces.

A nonce must be created for one login transaction, stored with the
session, checked when the response returns, and never reused. This tool
audits login flow records and flags missing, unstored, reused, constant,
and unvalidated nonces.

  flow          dict with nonce, stored, used, validated
  nonce         nonce string or None
  audit         list of problems (empty if none)
  ok            True if no problems
  nonce key     raw nonce string, never collapsed

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def nonce_of(flow):
    value = flow.get("nonce") if isinstance(flow, dict) else None
    if value is None:
        return None
    text = str(value)
    return text if text else None


def audit(flows):
    problems = []
    seen = {}
    for i, flow in enumerate(flows):
        nonce = nonce_of(flow)
        if nonce is None:
            problems.append("flow %d: missing nonce" % i)
            continue
        if not flow.get("stored"):
            problems.append("flow %d: nonce not stored" % i)
        if flow.get("used"):
            problems.append("flow %d: nonce already used" % i)
        if not flow.get("validated"):
            problems.append("flow %d: nonce not validated" % i)
        if nonce in seen:
            problems.append("flow %d: nonce reused from flow %d"
                            % (i, seen[nonce]))
        else:
            seen[nonce] = i
    return problems


def ok(flows):
    return audit(flows) == []


def run():
    flows = [
        {"nonce": "n1", "stored": True, "used": False, "validated": True},
        {"nonce": "n2", "stored": True, "used": False, "validated": False},
        {"nonce": "n2", "stored": True, "used": True, "validated": True},
        {"nonce": "", "stored": False, "used": False, "validated": False},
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
    print("each login needs a fresh, stored, validated, one-time nonce.")
    return 0


def selftest():
    good = {"nonce": "n1", "stored": True, "used": False,
            "validated": True}
    assert nonce_of(good) == "n1"
    assert nonce_of({"nonce": ""}) is None
    assert audit([good]) == []
    assert ok([good]) is True
    assert any("missing" in p for p in audit([{"nonce": None}]))
    assert any("not stored" in p
               for p in audit([{"nonce": "x", "stored": False}]))
    assert any("already used" in p
               for p in audit([{"nonce": "x", "stored": True,
                                "used": True}]))
    assert any("not validated" in p
               for p in audit([{"nonce": "x", "stored": True,
                                "validated": False}]))
    probs = audit([good, dict(good)])
    assert any("reused" in p for p in probs)
    assert audit([]) == []
    assert ok([]) is True
    print("selftest PASS")
    print("  nonce, missing, stored, used, validated")
    print("  reused, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
