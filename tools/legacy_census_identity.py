#!/usr/bin/env python3
"""Legacy census: count native-recovery and pre-v4 records.

A migration can retire legacy readers only when no native-recovery or
pre-v4 proof records remain. This tool counts records by type and reports
whether it is safe to retire.

  record     id, kind (native-recovery, pre-v4, v4)
  census     counts per kind
  safe       True if no native-recovery and no pre-v4 records
  report     human-readable summary

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


KINDS = ("native-recovery", "pre-v4", "v4")


def census(records):
    result = {k: 0 for k in KINDS}
    for r in records:
        if r["kind"] in result:
            result[r["kind"]] += 1
        else:
            result[r["kind"]] = result.get(r["kind"], 0) + 1
    return result


def safe(records):
    c = census(records)
    return c.get("native-recovery", 0) == 0 and c.get("pre-v4", 0) == 0


def run():
    records = [
        {"id": "r1", "kind": "native-recovery"},
        {"id": "r2", "kind": "pre-v4"},
        {"id": "r3", "kind": "v4"},
        {"id": "r4", "kind": "v4"},
    ]
    c = census(records)
    print("census: %s" % c)
    print("safe to retire legacy: %s" % safe(records))
    print("")
    # clean
    clean = [{"id": "a", "kind": "v4"}, {"id": "b", "kind": "v4"}]
    print("clean census: %s" % census(clean))
    print("safe: %s" % safe(clean))
    print("")
    print("retire legacy readers only when counts are zero.")
    return 0


def selftest():
    records = [
        {"id": "a", "kind": "native-recovery"},
        {"id": "b", "kind": "pre-v4"},
        {"id": "c", "kind": "v4"},
    ]
    c = census(records)
    assert c["native-recovery"] == 1
    assert c["pre-v4"] == 1
    assert c["v4"] == 1
    assert not safe(records)

    clean = [{"id": "x", "kind": "v4"}, {"id": "y", "kind": "v4"}]
    assert safe(clean)
    cc = census(clean)
    assert cc["native-recovery"] == 0
    assert cc["pre-v4"] == 0
    assert cc["v4"] == 2

    # empty
    assert safe([])
    assert census([]) == {k: 0 for k in KINDS}

    # unknown kind counted
    unk = [{"id": "z", "kind": "other"}]
    cu = census(unk)
    assert cu["other"] == 1
    assert safe(unk)  # unknown kind does not block safety

    # only native-recovery blocks
    nr = [{"id": "n", "kind": "native-recovery"}]
    assert not safe(nr)

    # only pre-v4 blocks
    pv = [{"id": "p", "kind": "pre-v4"}]
    assert not safe(pv)

    print("selftest PASS")
    print("  census counts")
    print("  safe determination")
    print("  empty and unknown kind")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/legacy_census_identity.py selftest && python3 - <<'PY'
p="tools/legacy_census_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/legacy_census_identity.py selftest && echo OK