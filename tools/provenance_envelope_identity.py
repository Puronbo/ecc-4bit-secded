#!/usr/bin/env python3
"""Provenance envelope: who asserted a claim and when.

A stored fact with no chain of custody is weak. This tool wraps a claim in
an envelope with attestor, key id, signature, action time, captured time,
written time, and a delegation chain.

  envelope   wraps a claim with attestor, key, sig, times, delegation
  valid      envelope is valid if attestor, key and sig present
  chain      a list of credential references
  fresh      action time <= captured time <= written time

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


TIMES = ("action", "captured", "written")


def make_envelope(claim, attestor, key_id, sig, action, captured,
                  written, delegation=None):
    env = {
        "claim": claim,
        "attestor": attestor,
        "key_id": key_id,
        "sig": sig,
        "action_time": action,
        "captured_time": captured,
        "written_time": written,
    }
    if delegation is not None:
        env["delegation"] = delegation
    return env


def valid(env):
    return (isinstance(env, dict)
            and "attestor" in env and "key_id" in env and "sig" in env
            and "claim" in env)


def has_delegation(env):
    return "delegation" in env and isinstance(env["delegation"], list)


def time_order(env):
    return (env["action_time"] <= env["captured_time"]
            <= env["written_time"])


def delegation_len(env):
    return len(env.get("delegation", []))


def run():
    claim = {"id": "a", "value": "v"}
    env = make_envelope(claim, "alice", "k1", "sig1",
                        10, 11, 12, ["cred-1", "cred-2"])
    print("envelope: attestor=%s key=%s" % (env["attestor"], env["key_id"]))
    print("valid: %s" % valid(env))
    print("has delegation: %s (len %d)"
          % (has_delegation(env), delegation_len(env)))
    print("time order ok: %s" % time_order(env))
    print("")
    bad = {"claim": claim}
    print("missing attestor/key/sig -> valid %s" % valid(bad))
    print("")
    print("a claim should carry who asserted it, under which key, and when.")
    return 0


def selftest():
    claim = {"id": "x"}
    env = make_envelope(claim, "alice", "k1", "sig", 1, 2, 3,
                        ["c1"])
    assert valid(env)
    assert has_delegation(env)
    assert delegation_len(env) == 1
    assert time_order(env)

    # missing fields
    assert not valid({"claim": claim})
    assert not valid({"attestor": "a", "key_id": "k", "sig": "s"})

    # no delegation
    env2 = make_envelope(claim, "bob", "k2", "sig2", 5, 5, 5)
    assert valid(env2)
    assert not has_delegation(env2)
    assert delegation_len(env2) == 0

    # bad time order
    env3 = make_envelope(claim, "c", "k3", "s", 5, 4, 6)
    assert not time_order(env3)

    print("selftest PASS")
    print("  envelope with attestor, key, sig, times")
    print("  valid requires attestor/key/sig/claim")
    print("  delegation and time order")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/provenance_envelope_identity.py selftest && python3 - <<'PY'
p="tools/provenance_envelope_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/provenance_envelope_identity.py selftest && echo OK