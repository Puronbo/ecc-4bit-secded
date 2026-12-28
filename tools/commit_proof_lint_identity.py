#!/usr/bin/env python3
"""Commit-proof lint: check a proof object for required fields.

A proof object must carry a version, a digest, a descriptor and a
binding. This tool lints a proof and reports missing or malformed fields.

  proof      a dict with version, digest, descriptor, binding
  lint       returns a list of error strings (empty if valid)
  valid      True if lint returns no errors
  digest_ok  True if digest is a 64-char hex string

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import re
import sys


REQUIRED = ("version", "digest", "descriptor", "binding")
KNOWN_VERSIONS = ("1", "2")
DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


def digest_ok(digest):
    return isinstance(digest, str) and bool(DIGEST_RE.match(digest))


def lint(proof):
    errors = []
    if not isinstance(proof, dict):
        return ["proof is not a dict"]
    for field in REQUIRED:
        if field not in proof:
            errors.append("missing field: %s" % field)
    if "version" in proof and proof["version"] not in KNOWN_VERSIONS:
        errors.append("unknown version: %s" % proof["version"])
    if "digest" in proof and not digest_ok(proof["digest"]):
        errors.append("bad digest: %s" % proof["digest"])
    if "descriptor" in proof and not isinstance(proof["descriptor"], str):
        errors.append("descriptor must be a string")
    if "binding" in proof and not isinstance(proof["binding"], str):
        errors.append("binding must be a string")
    return errors


def valid(proof):
    return lint(proof) == []


def run():
    good = {"version": "1", "digest": "a" * 64,
            "descriptor": "d", "binding": "b"}
    bad = {"version": "9", "digest": "short",
           "descriptor": 5}
    print("good proof errors: %s" % lint(good))
    print("bad proof errors:")
    for e in lint(bad):
        print("  - %s" % e)
    print("valid(good): %s" % valid(good))
    print("valid(bad):  %s" % valid(bad))
    print("")
    print("a proof needs version, digest, descriptor and binding.")
    return 0


def selftest():
    good = {"version": "1", "digest": "a" * 64,
            "descriptor": "d", "binding": "b"}
    assert valid(good)
    assert lint(good) == []

    # missing field
    for field in REQUIRED:
        p = dict(good)
        del p[field]
        assert not valid(p)
        assert any(field in e for e in lint(p))

    # bad version
    p = dict(good, version="9")
    assert not valid(p)

    # bad digest
    p = dict(good, digest="zzz")
    assert not valid(p)
    assert not digest_ok("zzz")
    assert digest_ok("a" * 64)

    # not a dict
    assert not valid("nope")
    assert lint("nope") == ["proof is not a dict"]

    # version 2 ok
    p = dict(good, version="2")
    assert valid(p)

    print("selftest PASS")
    print("  required fields")
    print("  version and digest checks")
    print("  not-a-dict handling")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/commit_proof_lint_identity.py selftest && python3 - <<'PY'
p="tools/commit_proof_lint_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/commit_proof_lint_identity.py selftest && echo OK