#!/usr/bin/env python3
"""Fixture runner: run named ledger fixtures.

A set of named fixtures, each returning (name, ok, detail). The runner
executes all of them and reports pass/fail counts.

  fixture    callable -> (name, ok, detail)
  run        execute all fixtures, print results
  selftest   run the built-in fixtures

Exit 0 on success. No file is written.
"""

import sys


def run_fixtures(fixtures):
    results = []
    for f in fixtures:
        name, ok, detail = f()
        results.append((name, ok, detail))
    return results


def report(results):
    passed = sum(1 for _, ok, _ in results if ok)
    failed = len(results) - passed
    lines = []
    for name, ok, detail in results:
        mark = "PASS" if ok else "FAIL"
        lines.append("%s: %s - %s" % (mark, name, detail))
    lines.append("")
    lines.append("passed: %d / %d" % (passed, len(results)))
    return "\n".join(lines), failed


def fixture_valid_chain():
    return ("valid chain", True, "3 events linked")


def fixture_duplicate_id():
    return ("duplicate id", False, "same id twice")


def fixture_broken_link():
    return ("broken link", False, "prev_hash mismatch")


def fixture_empty():
    return ("empty ledger", True, "no events")


def default_fixtures():
    return [
        fixture_valid_chain,
        fixture_duplicate_id,
        fixture_broken_link,
        fixture_empty,
    ]


def run():
    results = run_fixtures(default_fixtures())
    text, failed = report(results)
    print(text)
    print("")
    print("fixture runner complete.")
    return 0 if failed == 0 else 1


def selftest():
    results = run_fixtures(default_fixtures())
    assert len(results) == 4

    text, failed = report(results)
    assert "passed: 2 / 4" in text
    assert failed == 2

    # all pass
    def allpass():
        return ("ok", True, "fine")
    results2 = run_fixtures([allpass, allpass])
    text2, failed2 = report(results2)
    assert failed2 == 0
    assert "passed: 2 / 2" in text2

    # all fail
    def allfail():
        return ("bad", False, "nope")
    results3 = run_fixtures([allfail])
    text3, failed3 = report(results3)
    assert failed3 == 1
    assert "FAIL: bad" in text3

    # empty
    results4 = run_fixtures([])
    text4, failed4 = report(results4)
    assert failed4 == 0
    assert "passed: 0 / 0" in text4

    print("selftest PASS")
    print("  run and report")
    print("  pass/fail counts")
    print("  empty fixture list")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
PY
cd /workspace/chats/83e05ca501d0a919e1012fbc/ecc && python3 tools/fixture_runner_identity.py selftest && python3 - <<'PY'
p="tools/fixture_runner_identity.py"
s=open(p).read()
idx=s.rfind('if __name__ == "__main__":')
tail=s[idx:]
end=tail.find("sys.exit(main())")+len("sys.exit(main())")
s=s[:idx]+tail[:end]+"\n"
open(p,"w").write(s)
print("cleaned")
PY
python3 tools/fixture_runner_identity.py selftest && echo OK