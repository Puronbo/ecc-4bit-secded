#!/usr/bin/env python3
"""Key rotation: simulate create, rotate, revoke over time.

A key is valid at time T if it was created on or before T and not
revoked before T. Rotation revokes the old key and creates a new one.
This tool simulates these events and reports valid keys at a time.

  key        id, created, revoked_at (or None)
  rotate     revoke old key at T, add new key at T
  revoke     set revoked_at = T
  valid_at   True if created <= T < revoked_at
  valid_keys list of keys valid at T

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def valid_at(key, t):
    if t < key["created"]:
        return False
    if key["revoked_at"] is not None and t >= key["revoked_at"]:
        return False
    return True


def revoke(keys, key_id, t):
    for k in keys:
        if k["id"] == key_id:
            k["revoked_at"] = t


def rotate(keys, old_id, new_id, t):
    revoke(keys, old_id, t)
    keys.append({"id": new_id, "created": t, "revoked_at": None})


def valid_keys_at(keys, t):
    return [k["id"] for k in keys if valid_at(k, t)]


def run():
    keys = [{"id": "k1", "created": 0, "revoked_at": None}]
    print("t=5 valid: %s" % valid_keys_at(keys, 5))
    rotate(keys, "k1", "k2", 10)
    print("after rotate at 10:")
    print("  t=5 valid: %s" % valid_keys_at(keys, 5))
    print("  t=10 valid: %s" % valid_keys_at(keys, 10))
    print("  t=15 valid: %s" % valid_keys_at(keys, 15))
    revoke(keys, "k2", 20)
    print("after revoke k2 at 20:")
    print("  t=25 valid: %s" % valid_keys_at(keys, 25))
    print("")
    print("rotation revokes the old key; validity is time-bound.")
    return 0


def selftest():
    keys = [{"id": "k1", "created": 0, "revoked_at": None}]
    assert valid_at(keys[0], 0)
    assert valid_at(keys[0], 5)
    assert valid_at(keys[0], 100)

    revoke(keys, "k1", 10)
    assert valid_at(keys[0], 9)
    assert not valid_at(keys[0], 10)
    assert not valid_at(keys[0], 11)

    # rotate
    keys2 = [{"id": "a", "created": 0, "revoked_at": None}]
    rotate(keys2, "a", "b", 5)
    assert len(keys2) == 2
    assert valid_keys_at(keys2, 3) == ["a"]
    assert valid_keys_at(keys2, 5) == ["b"]
    assert valid_keys_at(keys2, 100) == ["b"]

    # revoke new
    revoke(keys2, "b", 7)
    assert valid_keys_at(keys2, 6) == ["b"]
    assert valid_keys_at(keys2, 7) == []
    assert valid_keys_at(keys2, 8) == []

    # empty
    assert valid_keys_at([], 5) == []

    # created in future
    kf = [{"id": "f", "created": 10, "revoked_at": None}]
    assert not valid_at(kf[0], 5)
    assert valid_at(kf[0], 10)

    print("selftest PASS")
    print("  valid_at boundaries")
    print("  rotate and revoke")
    print("  empty and future-created")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/key_rotation_sim_identity.py selftest && python3 - <<'PY'
p="tools/key_rotation_sim_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/key_rotation_sim_identity.py selftest && echo OK