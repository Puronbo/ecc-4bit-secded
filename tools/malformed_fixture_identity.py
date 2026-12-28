#!/usr/bin/env python3
"""Malformed fixture: generate valid and invalid ledger records.

Produces a small set of valid and malformed ledger records for parser and
audit testing. Each fixture is a list of records.

  valid_records    well-formed records
  malformed_records records with various defects
  all_fixtures     combined list of (name, records, expect_valid)
  selftest         verify counts and shapes

Commands:
  run       print fixture summary
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def valid_records():
    return [
        {"id": "r1", "seq": 1, "payload": "a"},
        {"id": "r2", "seq": 2, "payload": "b"},
    ]


def missing_field_records():
    return [
        {"seq": 1, "payload": "a"},  # missing id
    ]


def bad_type_records():
    return [
        {"id": "r1", "seq": "one", "payload": "a"},  # seq wrong type
    ]


def duplicate_id_records():
    return [
        {"id": "r1", "seq": 1, "payload": "a"},
        {"id": "r1", "seq": 2, "payload": "b"},
    ]


def empty_id_records():
    return [
        {"id": "", "seq": 1, "payload": "a"},
    ]


def malformed_fixtures():
    return [
        ("valid", valid_records(), True),
        ("missing field", missing_field_records(), False),
        ("bad type", bad_type_records(), False),
        ("duplicate id", duplicate_id_records(), False),
        ("empty id", empty_id_records(), False),
    ]


def run():
    fixtures = malformed_fixtures()
    print("fixtures:")
    for name, recs, expect in fixtures:
        print("  %s: %d records (expect_valid=%s)" % (name, len(recs), expect))
    print("")
    print("total fixtures: %d" % len(fixtures))
    return 0


def selftest():
    fixtures = malformed_fixtures()
    assert len(fixtures) == 5

    valids = [f for f in fixtures if f[2]]
    invalids = [f for f in fixtures if not f[2]]
    assert len(valids) == 1
    assert len(invalids) == 4

    # valid records have required fields
    for name, recs, expect in fixtures:
        assert isinstance(recs, list)
        assert len(recs) >= 1

    # valid records all have id, seq, payload
    for r in valid_records():
        assert "id" in r and "seq" in r and "payload" in r

    # missing field fixture lacks id
    assert "id" not in missing_field_records()[0]

    # bad type fixture has string seq
    assert isinstance(bad_type_records()[0]["seq"], str)

    # duplicate fixture has same id
    ids = [r["id"] for r in duplicate_id_records()]
    assert len(ids) != len(set(ids))

    # empty id fixture
    assert empty_id_records()[0]["id"] == ""

    print("selftest PASS")
    print("  5 fixtures, 1 valid")
    print("  field/type/duplicate/empty")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/malformed_fixture_identity.py selftest && python3 - <<'PY'
p="tools/malformed_fixture_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/malformed_fixture_identity.py selftest && echo OK