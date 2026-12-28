#!/usr/bin/env python3
"""Identity map consistency audit: tools, map rows, README commands.

The identity map, the ledger, the README table, and the tools folder
must agree. This tool reads the repo files and flags a drift: a map tool
with no file, a matrix row count that differs from the problem rows, a
stated count that is wrong, a missing README row, or a missing command.

  audit       list of problems for a root folder
  ok          True if no problems
  problem     rows with 6 pipes starting with | 7 or | 8
  matrix      rows with 9 pipes starting with | 7 or | 8

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import re
import sys


def _read(path):
    with open(path) as f:
        return f.read()


def map_rows(text):
    problems = []
    matrix = []
    for line in text.splitlines():
        if line.startswith("| 7") or line.startswith("| 8"):
            pipes = line.count("|")
            if pipes == 6:
                problems.append(line)
            elif pipes == 9:
                matrix.append(line)
    return problems, matrix


def map_tools(rows):
    names = []
    for row in rows:
        m = re.search(r"`([^`]+\.py)`", row)
        if m:
            names.append(m.group(1))
    return names


def row_ids(rows):
    return [row.split("|")[1].strip() for row in rows]


def correct_count(text):
    m = re.search(r"The (\d+) tools in section 2", text)
    return int(m.group(1)) if m else None


def audit_data(tool_files, map_text, readme_text):
    problems = []
    rows, matrix = map_rows(map_text)
    names = map_tools(rows)
    if len(rows) != len(matrix):
        problems.append("problem rows %d != matrix rows %d"
                        % (len(rows), len(matrix)))
    if row_ids(rows) != row_ids(matrix):
        problems.append("problem ids and matrix ids differ")
    count = correct_count(map_text)
    if count != len(rows):
        problems.append("stated count %s != map rows %d"
                        % (count, len(rows)))
    for name in names:
        if name not in tool_files:
            problems.append("map tool missing file: %s" % name)
        if "| `%s` |" % name not in readme_text:
            problems.append("missing README row: %s" % name)
        if "python3 tools/%s run" % name not in readme_text:
            problems.append("missing README command: %s" % name)
    return problems


def audit(root):
    tools_dir = os.path.join(root, "tools")
    files = [f for f in sorted(os.listdir(tools_dir))
             if f.endswith(".py")]
    map_text = _read(os.path.join(root, "docs", "identity-map.md"))
    readme = _read(os.path.join(tools_dir, "README.md"))
    return audit_data(files, map_text, readme)


def ok(root):
    return audit(root) == []


def run():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print("root:", root)
    probs = audit(root)
    print("problems:")
    for p in probs:
        print("  - %s" % p)
    print("ok: %s" % (probs == []))
    print("")
    print("map rows, matrix rows, count, and README must agree.")
    return 0


def selftest():
    map_text = (
        "The 2 tools in section 2.\n"
        "| 724 | q | `a_identity.py` | x | y |\n"
        "| 725 | q | `b_identity.py` | x | y |\n"
        "| 724 | - | - | - | - | - | exact | rhyme |\n"
        "| 725 | - | - | - | - | - | exact | rhyme |\n"
    )
    readme = (
        "| `a_identity.py` | x |\n"
        "| `b_identity.py` | y |\n"
        "python3 tools/a_identity.py run\n"
        "python3 tools/b_identity.py run\n"
    )
    files = ["a_identity.py", "b_identity.py"]
    assert audit_data(files, map_text, readme) == []
    rows, matrix = map_rows(map_text)
    assert len(rows) == 2 and len(matrix) == 2
    assert map_tools(rows) == ["a_identity.py", "b_identity.py"]
    assert row_ids(rows) == ["724", "725"]
    assert correct_count(map_text) == 2
    # missing file
    probs = audit_data(["a_identity.py"], map_text, readme)
    assert any("missing file" in p for p in probs)
    # count mismatch
    bad_map = map_text.replace("The 2 tools", "The 3 tools")
    assert any("stated count" in p
               for p in audit_data(files, bad_map, readme))
    # missing matrix row
    bad_rows = "\n".join(map_text.splitlines()[:-1])
    assert any("matrix rows" in p
               for p in audit_data(files, bad_rows, readme))
    # wrong matrix id
    bad_ids = map_text.replace("| 725 | - |", "| 726 | - |")
    assert any("ids differ" in p
               for p in audit_data(files, bad_ids, readme))
    # missing README row and command
    assert any("README row" in p
               for p in audit_data(files, map_text, readme.replace(
                   "| `a_identity.py` | x |\n", "")))
    assert any("README command" in p
               for p in audit_data(files, map_text, readme.replace(
                   "python3 tools/a_identity.py run\n", "")))
    print("selftest PASS")
    print("  rows, ids, count, files, README row and command")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
