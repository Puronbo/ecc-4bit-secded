#!/usr/bin/env python3
"""Snapshot manifest: export, checksum and import.

A snapshot export carries a canonical body and a checksum manifest. This
tool verifies the manifest on import and round-trips the body.

  export     canonical body + sha256 checksum
  import     verify checksum, return body
  verify     True if manifest matches body
  roundtrip  import(export(obj)) == obj

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import json
import sys


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def checksum(obj):
    return hashlib.sha256(canonical(obj).encode("ascii")).hexdigest()


def export(obj):
    return {"body": canonical(obj), "checksum": checksum(obj)}


def verify_manifest(snap):
    return snap["checksum"] == hashlib.sha256(
        snap["body"].encode("ascii")).hexdigest()


def import_snap(snap):
    if not verify_manifest(snap):
        return None
    return json.loads(snap["body"])


def roundtrip(obj):
    snap = export(obj)
    imported = import_snap(snap)
    return imported == obj


def run():
    obj = {"z": 1, "a": [2, 3]}
    snap = export(obj)
    print("export checksum: %s" % snap["checksum"][:16] + "...")
    print("verify: %s" % verify_manifest(snap))
    print("imported: %s" % import_snap(snap))
    print("roundtrip: %s" % roundtrip(obj))
    print("")
    # tampered
    bad = dict(snap, body=snap["body"].replace("1", "2", 1))
    print("tampered verify: %s" % verify_manifest(bad))
    print("tampered import: %s" % (import_snap(bad) is None))
    return 0


def selftest():
    obj = {"a": 1, "b": [2, 3], "c": {"d": 4}}
    snap = export(obj)
    assert verify_manifest(snap)
    assert import_snap(snap) == obj
    assert roundtrip(obj)

    # tampered body
    bad = dict(snap, body=snap["body"].replace("1", "9", 1))
    assert not verify_manifest(bad)
    assert import_snap(bad) is None

    # tampered checksum
    bad2 = dict(snap, checksum="0" * 64)
    assert not verify_manifest(bad2)
    assert import_snap(bad2) is None

    # empty
    assert roundtrip({})
    assert roundtrip({"x": []})

    # checksum is sha256
    assert len(snap["checksum"]) == 64

    print("selftest PASS")
    print("  export and verify")
    print("  import and roundtrip")
    print("  tampered body/checksum")
    print("  empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/snapshot_manifest_identity.py selftest && python3 - <<'PY'
p="tools/snapshot_manifest_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/snapshot_manifest_identity.py selftest && echo OK