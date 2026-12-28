#!/usr/bin/env python3
"""DID lint: check a DID document for required fields.

A DID document must carry an id and verification methods. This tool lints
a document and reports missing or malformed fields.

  doc        a dict with id and verificationMethod
  lint       returns list of errors (empty if valid)
  valid      True if lint returns no errors
  is_did     True if id starts with "did:"

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


REQUIRED = ("id", "verificationMethod")


def is_did(value):
    return isinstance(value, str) and value.startswith("did:")


def lint_vm(vm):
    errors = []
    if not isinstance(vm, dict):
        return ["verification method is not a dict"]
    if "id" not in vm:
        errors.append("vm missing id")
    if "type" not in vm:
        errors.append("vm missing type")
    if "controller" not in vm:
        errors.append("vm missing controller")
    if "publicKeyMultibase" not in vm and "publicKeyJwk" not in vm:
        errors.append("vm missing public key")
    return errors


def lint(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["doc is not a dict"]
    for field in REQUIRED:
        if field not in doc:
            errors.append("missing field: %s" % field)
    if "id" in doc and not is_did(doc["id"]):
        errors.append("id must start with did:")
    vms = doc.get("verificationMethod")
    if vms is not None:
        if not isinstance(vms, list):
            errors.append("verificationMethod must be a list")
        else:
            for i, vm in enumerate(vms):
                for e in lint_vm(vm):
                    errors.append("vm[%d]: %s" % (i, e))
    return errors


def valid(doc):
    return lint(doc) == []


def run():
    good = {
        "id": "did:example:123",
        "verificationMethod": [
            {"id": "did:example:123#key1", "type": "Ed25519VerificationKey2020",
             "controller": "did:example:123",
             "publicKeyMultibase": "z..."},
        ],
    }
    bad = {"id": "not-a-did", "verificationMethod": "nope"}
    print("good doc errors: %s" % lint(good))
    print("valid: %s" % valid(good))
    print("")
    print("bad doc errors:")
    for e in lint(bad):
        print("  - %s" % e)
    print("valid: %s" % valid(bad))
    print("")
    print("a DID document needs id and verification methods.")
    return 0


def selftest():
    good = {
        "id": "did:example:123",
        "verificationMethod": [
            {"id": "did:example:123#key1", "type": "Ed25519VerificationKey2020",
             "controller": "did:example:123",
             "publicKeyMultibase": "z..."},
        ],
    }
    assert valid(good)
    assert lint(good) == []
    assert is_did("did:example:123")

    # missing id
    p = dict(good)
    del p["id"]
    assert not valid(p)

    # bad id
    p = dict(good, id="nope")
    assert not valid(p)

    # vm not list
    p = dict(good, verificationMethod="x")
    assert not valid(p)

    # vm missing public key
    p = dict(good, verificationMethod=[
        {"id": "k", "type": "t", "controller": "c"}])
    assert not valid(p)

    # not a dict
    assert not valid("nope")
    assert lint("nope") == ["doc is not a dict"]

    # jwk accepted
    p = dict(good, verificationMethod=[
        {"id": "k", "type": "t", "controller": "c",
         "publicKeyJwk": {"kty": "OKP"}}])
    assert valid(p)

    print("selftest PASS")
    print("  required fields")
    print("  id and vm checks")
    print("  multibase and jwk")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/did_lint_identity.py selftest && python3 - <<'PY'
p="tools/did_lint_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/did_lint_identity.py selftest && echo OK