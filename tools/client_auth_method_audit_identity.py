#!/usr/bin/env python3
"""Client authentication method audit.

OAuth/OIDC clients authenticate to the token endpoint with a registered
method. A request must use exactly one method, that method must be
registered for the client, and a public client must not be treated as
authenticated. This tool audits those rules.

  client     dict describing the client and the request
  audit      list of problems (empty if valid)
  ok         True if no problems
  methods    sorted list of standard client auth methods

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys

METHODS = (
    "client_secret_basic",
    "client_secret_post",
    "client_secret_jwt",
    "private_key_jwt",
    "tls_client_auth",
    "self_signed_tls_client_auth",
    "none",
)


def audit(client):
    problems = []
    if not isinstance(client, dict):
        problems.append("client: not a dict")
        return problems
    methods_used = client.get("methods_used", [])
    if not isinstance(methods_used, list):
        problems.append("methods_used: not a list")
        methods_used = []
    allowed = client.get("allowed_methods", [])
    if not isinstance(allowed, list):
        problems.append("allowed_methods: not a list")
        allowed = []
    client_type = client.get("client_type", "confidential")
    if client_type not in ("public", "confidential"):
        problems.append("client_type: invalid")
        client_type = "confidential"

    # more than one method in a single request
    if len(methods_used) > 1:
        problems.append("multiple auth methods in one request")

    # each used method must be registered
    for m in methods_used:
        if not isinstance(m, str):
            problems.append("method: not a string")
            continue
        if m not in METHODS:
            problems.append("unknown method: %s" % m)
        if m not in allowed:
            problems.append("unregistered method: %s" % m)

    # public client must not be authenticated
    if client_type == "public":
        auth_methods = [m for m in methods_used if m != "none"]
        if auth_methods:
            problems.append("public client authenticated: %s"
                            % ", ".join(sorted(auth_methods)))
    else:
        # confidential client should use a real method
        if not methods_used or methods_used == ["none"]:
            problems.append("confidential client uses no auth")

    # none combined with another method
    if "none" in methods_used and len(methods_used) > 1:
        problems.append("none combined with another method")

    return problems


def ok(client):
    return audit(client) == []


def _client(**kw):
    base = {
        "methods_used": ["private_key_jwt"],
        "allowed_methods": ["private_key_jwt"],
        "client_type": "confidential",
    }
    base.update(kw)
    return base


def run():
    clients = [
        _client(methods_used=["private_key_jwt"],
                allowed_methods=["private_key_jwt"]),
        _client(methods_used=["client_secret_basic", "client_secret_post"],
                allowed_methods=["client_secret_basic", "client_secret_post"]),
        _client(methods_used=["none"], client_type="public",
                allowed_methods=["none"]),
        _client(methods_used=["client_secret_basic"],
                allowed_methods=[], client_type="confidential"),
    ]
    for c in clients:
        print("client:", c)
        print("  problems:", audit(c))
        print("  ok:", ok(c))
    print("")
    print("one method per request, registered, public not authenticated.")
    return 0


def selftest():
    good = _client(methods_used=["private_key_jwt"],
                   allowed_methods=["private_key_jwt"])
    assert audit(good) == []
    assert ok(good) is True

    # multiple methods
    bad = _client(methods_used=["client_secret_basic",
                                 "client_secret_post"],
                  allowed_methods=["client_secret_basic",
                                   "client_secret_post"])
    assert not ok(bad)
    assert any("multiple auth methods" in p for p in audit(bad))

    # unregistered method
    bad2 = _client(methods_used=["tls_client_auth"],
                   allowed_methods=["private_key_jwt"])
    assert any("unregistered method" in p for p in audit(bad2))

    # unknown method
    bad3 = _client(methods_used=["foo"],
                   allowed_methods=["foo"])
    assert any("unknown method" in p for p in audit(bad3))

    # public client authenticated
    bad4 = _client(methods_used=["client_secret_basic"],
                   allowed_methods=["client_secret_basic"],
                   client_type="public")
    assert any("public client authenticated" in p for p in audit(bad4))

    # confidential client no auth
    bad5 = _client(methods_used=["none"], allowed_methods=["none"],
                   client_type="confidential")
    assert any("confidential client uses no auth" in p
               for p in audit(bad5))

    # none combined
    bad6 = _client(methods_used=["none", "client_secret_basic"],
                   allowed_methods=["none", "client_secret_basic"])
    assert any("none combined" in p for p in audit(bad6))

    # not a dict
    assert any("not a dict" in p for p in audit("bad"))
    # methods_used not a list
    assert any("methods_used: not a list" in p
               for p in audit(_client(methods_used="x")))
    # allowed_methods not a list
    assert any("allowed_methods: not a list" in p
               for p in audit(_client(allowed_methods="x")))
    # invalid client_type
    assert any("client_type: invalid" in p
               for p in audit(_client(client_type="robot")))
    # empty methods confidential -> no auth
    assert any("confidential client uses no auth" in p
               for p in audit(_client(methods_used=[], allowed_methods=[])))
    # public with none passes
    pub = _client(methods_used=["none"], allowed_methods=["none"],
                  client_type="public")
    assert ok(pub)
    print("selftest PASS")
    print("  one method, registered, public/confidential")
    print("  none handling, type checks")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
