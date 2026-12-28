#!/usr/bin/env python3
"""Run selftest for every tool that defines one.

Discovers tools/*.py containing a selftest function and runs each with
the 'selftest' argument. Reports pass/fail counts and exits non-zero
if any tool fails.

Commands:
  run       run all selftests (default)
  selftest  check discovery helpers

Exit 0 on success. No file is written.
"""

import glob
import os
import subprocess
import sys


def tool_dir():
    return os.path.dirname(os.path.abspath(__file__))


def has_selftest(path):
    try:
        with open(path) as f:
            return "def selftest" in f.read()
    except OSError:
        return False


def discover():
    d = tool_dir()
    out = []
    for path in sorted(glob.glob(os.path.join(d, "*.py"))):
        if os.path.basename(path) == "run_all_selftests.py":
            continue
        if has_selftest(path):
            out.append(path)
    return out


def run_one(path):
    try:
        proc = subprocess.run(
            [sys.executable, path, "selftest"],
            capture_output=True, text=True, timeout=60,
        )
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    tail = (proc.stdout + proc.stderr).strip().splitlines()
    last = tail[-3:] if tail else []
    ok = proc.returncode == 0
    return ok, "\n".join(last)


def run_all():
    tools = discover()
    print("discovered %d tools with selftest" % len(tools))
    passed = 0
    failed = []
    for path in tools:
        name = os.path.basename(path)
        ok, tail = run_one(path)
        if ok:
            passed += 1
            print("PASS %s" % name)
        else:
            failed.append(name)
            print("FAIL %s" % name)
            if tail:
                for line in tail.splitlines():
                    print("  %s" % line)
    print("")
    print("passed: %d  failed: %d  total: %d"
          % (passed, len(failed), len(tools)))
    if failed:
        print("failed tools:")
        for name in failed:
            print("  %s" % name)
    return 0 if not failed else 1


def selftest():
    tools = discover()
    assert len(tools) > 100, "expected many tools"
    assert all(has_selftest(p) for p in tools)
    # has_selftest on a file without it
    dummy = os.path.join(tool_dir(), "no_such_selftest_xyz.py")
    # create temp
    tmp = os.path.join(tool_dir(), "_runner_tmp_no_selftest.py")
    with open(tmp, "w") as f:
        f.write("# no selftest here\n")
    try:
        assert has_selftest(tmp) is False
    finally:
        os.remove(tmp)
    print("selftest PASS")
    print("  discovery, has_selftest checks")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    if sys.argv[1] == "selftest":
        return selftest()
    return run_all()


if __name__ == "__main__":
    sys.exit(main())

