#!/usr/bin/env python3
"""OIDC RP-initiated logout and session management audit.

RP-initiated logout lets an RP ask the OP to end a user session. The
request must name the client, use a registered post-logout redirect URI,
carry a valid id_token_hint, and echo state. The OP ends the session, and
the RP must terminate its own session. Session state must match between
RP and OP, and a front-channel notification must end the RP session.

  session    dict with client_id, post_logout_redirect_uri, id_token_hint,
             state, session_state, stored_session_state, session_found,
             session_active, op_notified, rp_session_terminated, now
  policy     dict with issuer, client_id, registered_post_logout_redirects,
             now, max_age, require_id_token_hint, require_registered_redirect
  audit      list of problems (empty if none)
  ok         True if no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def _str(value):
    return isinstance(value, str) and bool(value.strip())


def audit(sessions, policy=None):
    problems = []
    if not isinstance(policy, dict):
        problems.append("policy: not a dict")
        policy = {}
    issuer = policy.get("issuer")
    client = policy.get("client_id")
    now = policy.get("now")
    max_age = policy.get("max_age")
    if not isinstance(issuer, str) or not issuer:
        problems.append("policy: missing issuer")
        issuer = None
    if not isinstance(client, str) or not client:
        problems.append("policy: missing client_id")
        client = None
    registered = policy.get("registered_post_logout_redirects", [])
    if registered is None:
        registered = []
    if not isinstance(registered, (list, tuple, set)):
        problems.append("policy: registered_post_logout_redirects not a list")
        registered = []
    registered = [x for x in registered if isinstance(x, str)]
    require_hint = bool(policy.get("require_id_token_hint", True))
    require_reg = bool(policy.get("require_registered_redirect", True))

    for i, sess in enumerate(sessions):
        if not isinstance(sess, dict):
            problems.append("session %d: not a dict" % i)
            continue
        cid = sess.get("client_id")
        if not _str(cid):
            problems.append("session %d: missing client_id" % i)
        elif client is not None and cid != client:
            problems.append("session %d: client_id mismatch" % i)

        redir = sess.get("post_logout_redirect_uri")
        if redir is None:
            pass
        else:
            if not isinstance(redir, str):
                problems.append(
                    "session %d: post_logout_redirect_uri not a string" % i)
            elif require_reg and redir not in registered:
                problems.append(
                    "session %d: unregistered post_logout_redirect_uri" % i)

        hint = sess.get("id_token_hint")
        if hint is None:
            if require_hint:
                problems.append("session %d: missing id_token_hint" % i)
        else:
            if not isinstance(hint, dict):
                problems.append("session %d: id_token_hint not a dict" % i)
            else:
                hiss = hint.get("iss")
                if not isinstance(hiss, str) or not hiss:
                    problems.append("session %d: missing hint iss" % i)
                elif issuer is not None and hiss != issuer:
                    problems.append("session %d: hint issuer mismatch" % i)
                haud = hint.get("aud")
                if isinstance(haud, list):
                    hauds = haud
                elif isinstance(haud, str):
                    hauds = [haud]
                else:
                    hauds = None
                if hauds is None:
                    problems.append("session %d: missing hint aud" % i)
                elif client is not None and client not in hauds:
                    problems.append("session %d: hint audience mismatch" % i)
                hsub = hint.get("sub")
                if not _str(hsub):
                    problems.append("session %d: missing hint sub" % i)
                hsid = hint.get("sid")
                if hsid is not None and not _str(hsid):
                    problems.append("session %d: bad hint sid" % i)
                hexp = hint.get("exp")
                use_now = sess.get("now", now)
                if isinstance(hexp, int):
                    if isinstance(use_now, int) and hexp < use_now:
                        problems.append("session %d: expired hint" % i)
                elif hexp is not None:
                    problems.append("session %d: bad hint exp" % i)

        st = sess.get("state")
        if st is not None:
            if not isinstance(st, str) or not st.strip():
                problems.append("session %d: bad state" % i)

        ss = sess.get("session_state")
        stored = sess.get("stored_session_state")
        if ss is not None and stored is not None:
            if ss != stored:
                problems.append("session %d: session_state mismatch" % i)

        if not sess.get("session_found", True):
            problems.append("session %d: session not found" % i)
        if sess.get("session_active", False):
            problems.append("session %d: session not terminated" % i)

        if sess.get("op_notified", False):
            if not sess.get("rp_session_terminated", False):
                problems.append(
                    "session %d: RP session not terminated after notification"
                    % i)

    return problems


def ok(sessions, policy=None):
    return audit(sessions, policy) == []


def _session(**kw):
    base = {
        "client_id": "client-1",
        "post_logout_redirect_uri": "https://rp.example/logout-callback",
        "id_token_hint": {"iss": "https://op.example", "aud": "client-1",
                          "sub": "user-1", "sid": "sid-1", "exp": 2000},
        "state": "st-1",
        "session_state": "ss-1",
        "stored_session_state": "ss-1",
        "session_found": True,
        "session_active": False,
    }
    base.update(kw)
    return base


def _policy(**kw):
    p = {
        "issuer": "https://op.example",
        "client_id": "client-1",
        "registered_post_logout_redirects": [
            "https://rp.example/logout-callback"],
        "now": 1010,
        "max_age": 300,
        "require_id_token_hint": True,
        "require_registered_redirect": True,
    }
    p.update(kw)
    return p


def run():
    sessions = [
        _session(),
        _session(client_id="client-2"),
        _session(post_logout_redirect_uri="https://evil.example/cb"),
        _session(id_token_hint=None),
        _session(id_token_hint={"iss": "https://op.example.evil",
                                "aud": "client-1", "sub": "user-1",
                                "exp": 2000}),
        _session(state=""),
        _session(session_state="ss-2"),
        _session(session_found=False),
        _session(session_active=True),
        _session(op_notified=True, rp_session_terminated=False),
    ]
    policy = _policy()
    print("policy: %s" % policy)
    print("sessions:")
    for s in sessions:
        print("  %s" % s)
    print("")
    print("problems:")
    for p in audit(sessions, policy):
        print("  - %s" % p)
    print("ok: %s" % ok(sessions, policy))
    print("")
    print("RP-initiated logout must validate client, redirect, hint, and end "
          "the session.")
    return 0


def selftest():
    policy = _policy()
    good = [_session()]
    assert audit(good, policy) == []
    assert ok(good, policy) is True
    assert any("client_id mismatch" in p
               for p in audit([_session(client_id="client-2")], policy))
    assert any("missing client_id" in p
               for p in audit([_session(client_id=None)], policy))
    assert any("unregistered post_logout_redirect_uri" in p
               for p in audit([_session(
                   post_logout_redirect_uri="https://evil.example/cb")],
                   policy))
    assert any("missing id_token_hint" in p
               for p in audit([_session(id_token_hint=None)], policy))
    assert any("hint issuer mismatch" in p
               for p in audit([_session(id_token_hint={
                   "iss": "https://op.example.evil", "aud": "client-1",
                   "sub": "user-1", "exp": 2000})], policy))
    assert any("hint audience mismatch" in p
               for p in audit([_session(id_token_hint={
                   "iss": "https://op.example", "aud": "client-2",
                   "sub": "user-1", "exp": 2000})], policy))
    assert any("missing hint sub" in p
               for p in audit([_session(id_token_hint={
                   "iss": "https://op.example", "aud": "client-1",
                   "exp": 2000})], policy))
    assert any("expired hint" in p
               for p in audit([_session(id_token_hint={
                   "iss": "https://op.example", "aud": "client-1",
                   "sub": "user-1", "exp": 100})], policy))
    assert any("bad state" in p
               for p in audit([_session(state="")], policy))
    assert any("session_state mismatch" in p
               for p in audit([_session(session_state="ss-2")], policy))
    assert any("session not found" in p
               for p in audit([_session(session_found=False)], policy))
    assert any("session not terminated" in p
               for p in audit([_session(session_active=True)], policy))
    assert any("RP session not terminated" in p
               for p in audit([_session(op_notified=True,
                                       rp_session_terminated=False)],
                              policy))
    assert any("policy: not a dict" in p for p in audit(good, None))
    assert any("policy: missing issuer" in p
               for p in audit(good, {"client_id": "client-1"}))
    assert any("policy: missing client_id" in p
               for p in audit(good, {"issuer": "https://op.example"}))
    assert any("not a dict" in p for p in audit(["bad"], policy))
    assert audit([], policy) == []
    assert ok([], policy) is True
    assert any("policy: not a dict" in p
               for p in audit([_session()], None))
    print("selftest PASS")
    print("  client, redirect, hint, state, session_state")
    print("  session, front-channel, policy, shape, empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
