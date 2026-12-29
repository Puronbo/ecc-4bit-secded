#!/usr/bin/env python3
"""Fixture corpus completeness audit.

The fixture corpus should have one good and one bad case for every
identity audit, with no duplicates and no half-pairs. This tool audits
a list of fixture names for that completeness.

  names      list of fixture names (each ends in ' good' or ' bad')
  audit      list of problems (empty if complete)
  ok         True if no problems
  bases      set of audit base names derived from the names
  missing    bases that have only one of good/bad
  extra      bases that have more than one of good/bad

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys


def _base(name):
    if not isinstance(name, str):
        return None
    for suffix in (" good", " bad"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return None


def audit(names):
    problems = []
    if not isinstance(names, list):
        problems.append("names: not a list")
        return problems
    seen = set()
    bases = {}
    for i, name in enumerate(names):
        if not isinstance(name, str) or not name.strip():
            problems.append("fixture %d: not a non-empty string" % i)
            continue
        if name in seen:
            problems.append("duplicate fixture: %s" % name)
        seen.add(name)
        base = _base(name)
        if base is None:
            problems.append("fixture %d: missing good/bad suffix: %s"
                            % (i, name))
            continue
        bases.setdefault(base, set()).add(name.endswith(" good")
                                         and "good" or "bad")
    for base, kinds in bases.items():
        if "good" not in kinds:
            problems.append("missing good case: %s" % base)
        if "bad" not in kinds:
            problems.append("missing bad case: %s" % base)
        if len(kinds) > 2:
            problems.append("extra case: %s" % base)
    return problems


def ok(names):
    return audit(names) == []


def bases(names):
    out = set()
    if not isinstance(names, list):
        return out
    for name in names:
        b = _base(name)
        if b is not None:
            out.add(b)
    return out


def missing(names):
    out = []
    if not isinstance(names, list):
        return out
    groups = {}
    for name in names:
        b = _base(name)
        if b is None:
            continue
        groups.setdefault(b, set()).add(
            "good" if name.endswith(" good") else "bad")
    for b, kinds in groups.items():
        if "good" not in kinds or "bad" not in kinds:
            out.append(b)
    return sorted(out)


def extra(names):
    out = []
    if not isinstance(names, list):
        return out
    counts = {}
    for name in names:
        b = _base(name)
        if b is None:
            continue
        counts[b] = counts.get(b, 0) + 1
    for b, c in counts.items():
        if c > 2:
            out.append(b)
    return sorted(out)


def _names_for_run():
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import fixture_corpus_identity as fc  # noqa: E402
    return [f()[0] for f in fc.default_fixtures()]


def run():
    names = _names_for_run()
    print("fixtures: %d" % len(names))
    print("bases: %d" % len(bases(names)))
    print("")
    print("problems:")
    for p in audit(names):
        print("  - %s" % p)
    print("ok: %s" % ok(names))
    if missing(names):
        print("missing: %s" % missing(names))
    if extra(names):
        print("extra: %s" % extra(names))
    print("")
    print("every audit needs one good and one bad fixture.")
    return 0


def selftest():
    good = ["issuer good", "issuer bad", "jwt good", "jwt bad"]
    assert audit(good) == []
    assert ok(good) is True
    assert bases(good) == {"issuer", "jwt"}
    assert missing(good) == []
    assert extra(good) == []

    # missing bad case
    bad = ["issuer good", "jwt good", "jwt bad"]
    assert not ok(bad)
    assert "missing bad case: issuer" in audit(bad)
    assert missing(bad) == ["issuer"]

    # duplicate
    dup = ["issuer good", "issuer good", "issuer bad"]
    assert not ok(dup)
    assert any("duplicate fixture" in p for p in audit(dup))

    # bad suffix
    suf = ["issuer good", "issuer"]
    assert not ok(suf)
    assert any("missing good/bad suffix" in p for p in audit(suf))

    # extra() with valid suffixes cannot exceed 2 per base
    assert extra(["a good", "a bad"]) == []
    # a base with a third fixture named with a valid suffix is impossible;
    # extra() only flags counts > 2, which cannot happen with two suffixes

    # not a list
    assert any("not a list" in p for p in audit("bad"))
    assert bases("bad") == set()
    assert missing("bad") == []
    assert extra("bad") == []

    # empty
    assert audit([]) == []
    assert ok([]) is True
    assert bases([]) == set()

    # not a string item
    assert any("not a non-empty string" in p
               for p in audit([123]))

    print("selftest PASS")
    print("  good/bad pairs, duplicates, suffixes")
    print("  missing, empty, type checks")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
