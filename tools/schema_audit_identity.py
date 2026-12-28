#!/usr/bin/env python3
"""Schema audit: records checked against a required schema.

A record must carry required fields of the right type. This tool audits a
list of records against a schema dict.

  schema     field -> expected type (str/int/list/dict/bool)
  audit      list of problems (empty if valid)
  valid      audit returns no problems

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


TYPE_MAP = {
    "str": str, "int": int, "list": list,
    "dict": dict, "bool": bool,
}


def audit(records, schema):
    problems = []
    for i, rec in enumerate(records):
        if not isinstance(rec, dict):
            problems.append("record %d is not a dict" % i)
            continue
        for field, typ in schema.items():
            if field not in rec:
                problems.append("record %d missing %s" % (i, field))
                continue
            expected = TYPE_MAP.get(typ)
            if expected is not None and not isinstance(rec[field], expected):
                problems.append("record %d %s wrong type" % (i, field))
        # extra fields are allowed
    return problems


def valid(records, schema):
    return audit(records, schema) == []


def run():
    schema = {"id": "str", "seq": "int", "tags": "list"}
    records = [
        {"id": "r1", "seq": 1, "tags": ["a"]},
        {"id": "r2", "seq": "two", "tags": ["b"]},   # wrong type
        {"seq": 3, "tags": []},                        # missing id
        "not a dict",                                 # bad record
    ]
    print("problems:")
    for p in audit(records, schema):
        print("  - %s" % p)
    print("valid: %s" % valid(records, schema))
    print("")
    print("every record must match the schema.")
    return 0


def selftest():
    schema = {"id": "str", "seq": "int", "tags": "list"}
    good = [
        {"id": "r1", "seq": 1, "tags": ["a"]},
        {"id": "r2", "seq": 2, "tags": []},
    ]
    assert valid(good, schema)
    assert audit(good, schema) == []

    # missing field
    bad = [{"seq": 1, "tags": []}]
    assert not valid(bad, schema)
    assert any("missing id" in p for p in audit(bad, schema))

    # wrong type
    bad2 = [{"id": "r1", "seq": "x", "tags": []}]
    assert not valid(bad2, schema)
    assert any("seq wrong type" in p for p in audit(bad2, schema))

    # not a dict
    bad3 = ["nope"]
    assert not valid(bad3, schema)
    assert any("not a dict" in p for p in audit(bad3, schema))

    # empty records valid
    assert valid([], schema)
    assert audit([], schema) == []

    # bool type
    schema2 = {"flag": "bool"}
    assert valid([{"flag": True}], schema2)
    assert not valid([{"flag": 1}], schema2)

    # extra fields allowed
    assert valid([{"id": "r", "seq": 1, "tags": [], "extra": 5}], schema)

    print("selftest PASS")
    print("  missing, wrong type")
    print("  not a dict, empty")
    print("  bool and extra fields")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/schema_audit_identity.py selftest && python3 - <<'PY'
p="tools/schema_audit_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/schema_audit_identity.py selftest && echo OK