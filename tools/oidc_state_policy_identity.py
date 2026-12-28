#!/usr/bin/env python3
"""OIDC state policy audit: login state bound to one session and URI.

An authorization request carries a state value. The client must store it
with the session, check it when the response returns, use it once, and
bind it to the redirect URI it sent. This tool audits authorization
response records.

  flow      dict with state, stored, used, validated,
            redirect_uri, bound_redirect_uri
  audit     list of problems (empty if none)
  ok        True if no problems
  state key raw state string, never collapsed

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

MIN_STATE_LEN = 16


def state_of(flow):
    value = flow.get("state") if isinstance(flow, dict) else None
    if value is None:
        return None
    text = str(value)
    return text if text else None


def audit(flows):
    problems = []
    seen = {}
    for i, flow in enumerate(flows):
        if not isinstance(flow, dict):
            problems.append("flow %d: not a dict" % i)
            continue
        state = state_of(flow)
        if state is None:
            problems.append("flow %d: missing state" % i)
            continue
        if len(state) < MIN_STATE_LEN:
            problems.append("flow %d: state too short" % i)
        if not flow.get("stored"):
            problems.append("flow %d: state not stored" % i)
        if flow.get("used"):
            problems.append("flow %d: state already used" % i)
        if not flow.get("validated"):
            problems.append("flow %d: state not validated" % i)
        bound = flow.get("bound_redirect_uri")
        sent = flow.get("redirect_uri")
        if not isinstance(bound, str) or not bound:
            problems.append("flow %d: state not bound to redirect URI" % i)
        elif bound != sent:
            problems.append("flow %d: redirect URI differs from bound URI"
                            % i)
        if state in seen:
            problems.append("flow %d: state reused from flow %d"
                            % (i, seen[state]))
        else:
            seen[state] = i
    return problems


def ok(flows):
    return audit(flows) == []


def _good():
    return {
        "state": "s-0123456789abcdef",
        "stored": True,
        "used": False,
        "validated": True,
        "redirect_uri": "https://app.example/callback",
        "bound_redirect_uri": "https://app.example/callback",
    }


def run():
    flows = [
        _good(),
        dict(_good(), state="s-1111111111111111", validated=False),
        dict(_good(), state="short"),
        dict(_good(), redirect_uri="https://evil.example/callback"),
        dict(_good(), used=True),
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
    print("state must be fresh, long enough, stored, one-time, and bound.")
    return 0


def selftest():
    good = _good()
    assert state_of(good) == "s-0123456789abcdef"
    assert state_of({"state": ""}) is None
    assert audit([good]) == []
    assert ok([good]) is True
    assert any("missing state" in p for p in audit([{"state": None}]))
    assert any("too short" in p
               for p in audit([dict(good, state="abc")]))
    assert any("not stored" in p
               for p in audit([dict(good, stored=False)]))
    assert any("already used" in p
               for p in audit([dict(good, used=True)]))
    assert any("not validated" in p
               for p in audit([dict(good, validated=False)]))
    assert any("not bound" in p
               for p in audit([dict(good, bound_redirect_uri="")]))
    assert any("differs from bound" in p for p in audit(
        [dict(good, redirect_uri="https://evil.example/callback")]))
    probs = audit([good, dict(good)])
    assert any("reused" in p for p in probs)
    assert audit([]) == []
    assert ok([]) is True
    assert any("not a dict" in p for p in audit([None]))
    print("selftest PASS")
    print("  state, short, stored, used, validated")
    print("  bound URI, mismatch, reused, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
