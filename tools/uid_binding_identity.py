#!/usr/bin/env python3
"""UID binding: consistent bindings and content fallback.

A binding ties an entity to a UID. This tool audits bindings for
inconsistent UIDs (same entity, different UID) and content fallback
(binding with no UID but matching content).

  binding    entity, uid (or None), content
  inconsistent  entities bound to more than one UID
  fallback   bindings with no UID but content present
  audit      list of problems (empty if consistent)

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def inconsistent(bindings):
    by_entity = {}
    for b in bindings:
        by_entity.setdefault(b["entity"], set()).add(b.get("uid"))
    return {e: uids for e, uids in by_entity.items()
            if len(uids - {None}) > 1}


def fallbacks(bindings):
    return [b for b in bindings if not b.get("uid") and b.get("content")]


def audit(bindings):
    problems = []
    for entity, uids in inconsistent(bindings).items():
        problems.append("inconsistent binding: %s -> %s"
                        % (entity, sorted(uids)))
    # duplicate exact binding
    seen = set()
    for b in bindings:
        key = (b["entity"], b.get("uid"), b.get("content"))
        if key in seen:
            problems.append("duplicate binding: %s" % b["entity"])
        seen.add(key)
    return problems


def valid(bindings):
    return audit(bindings) == []


def run():
    bindings = [
        {"entity": "e1", "uid": "u1", "content": "a"},
        {"entity": "e1", "uid": "u2", "content": "a"},   # inconsistent
        {"entity": "e2", "uid": None, "content": "b"},    # fallback
        {"entity": "e3", "uid": "u3", "content": "c"},
    ]
    print("inconsistent: %s" % inconsistent(bindings))
    print("fallbacks: %d" % len(fallbacks(bindings)))
    print("problems:")
    for p in audit(bindings):
        print("  - %s" % p)
    print("valid: %s" % valid(bindings))
    print("")
    print("an entity should bind to one UID; fallback needs content.")
    return 0


def selftest():
    good = [
        {"entity": "e1", "uid": "u1", "content": "a"},
        {"entity": "e2", "uid": "u2", "content": "b"},
    ]
    assert inconsistent(good) == {}
    assert fallbacks(good) == []
    assert valid(good)
    assert audit(good) == []

    # inconsistent
    bad = [
        {"entity": "e1", "uid": "u1", "content": "a"},
        {"entity": "e1", "uid": "u2", "content": "a"},
    ]
    assert "e1" in inconsistent(bad)
    assert not valid(bad)
    assert any("inconsistent" in p for p in audit(bad))

    # fallback
    fb = [{"entity": "e2", "uid": None, "content": "b"}]
    assert len(fallbacks(fb)) == 1
    assert fallbacks([{"entity": "x", "uid": None, "content": None}]) == []

    # duplicate binding
    dup = [
        {"entity": "e1", "uid": "u1", "content": "a"},
        {"entity": "e1", "uid": "u1", "content": "a"},
    ]
    assert not valid(dup)
    assert any("duplicate binding" in p for p in audit(dup))

    # empty
    assert valid([])
    assert inconsistent([]) == {}
    assert fallbacks([]) == []

    print("selftest PASS")
    print("  inconsistent detection")
    print("  fallback detection")
    print("  duplicate binding")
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
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/uid_binding_identity.py selftest && python3 - <<'PY'
p="tools/uid_binding_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/uid_binding_identity.py selftest && echo OK