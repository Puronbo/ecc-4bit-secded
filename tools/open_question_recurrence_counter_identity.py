#!/usr/bin/env python3
"""Open question recurrence counter.

An open question that keeps coming back is a signal that the answer is
not settled. This tool counts how often each open question recurs in a
list and reports the ones that appear more than once.

  question   a string, or a dict with id and text
  audit      list of recurrence findings (empty if none recur)
  ok         True if no question recurs
  counts     dict question -> number of occurrences
  total      number of questions in the list

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import sys


def _key(q):
    if isinstance(q, str):
        return q
    if isinstance(q, dict):
        if isinstance(q.get("id"), str) and q.get("id").strip():
            return q["id"]
        if isinstance(q.get("text"), str):
            return q["text"]
    return repr(q)


def counts(questions):
    out = {}
    if not isinstance(questions, list):
        return out
    for q in questions:
        k = _key(q)
        out[k] = out.get(k, 0) + 1
    return out


def audit(questions):
    problems = []
    if not isinstance(questions, list):
        problems.append("questions: not a list")
        return problems
    c = counts(questions)
    for k in sorted(c):
        if c[k] > 1:
            problems.append("recurs: %s (%d times)" % (k, c[k]))
    return problems


def ok(questions):
    return audit(questions) == []


def total(questions):
    if not isinstance(questions, list):
        return 0
    return len(questions)


def distinct(questions):
    return len(counts(questions))


def run():
    questions = [
        "Who owns the anchor?",
        "Who owns the anchor?",
        "Is the nonce reusable?",
        "Who owns the anchor?",
        "Is the nonce reusable?",
        "What is the expiry?",
    ]
    c = counts(questions)
    print("questions:")
    for q in questions:
        print("  %s" % q)
    print("")
    print("counts:")
    for k in sorted(c):
        print("  %s: %d" % (k, c[k]))
    print("")
    print("problems:")
    for p in audit(questions):
        print("  - %s" % p)
    print("ok: %s" % ok(questions))
    print("total: %d  distinct: %d" % (total(questions), distinct(questions)))
    print("")
    print("a question that recurs more than once is reported.")
    return 0


def selftest():
    qs = ["a", "b", "a", "c", "b", "b"]
    c = counts(qs)
    assert c == {"a": 2, "b": 3, "c": 1}
    probs = audit(qs)
    assert "recurs: a (2 times)" in probs
    assert "recurs: b (3 times)" in probs
    assert len(probs) == 2
    assert ok(qs) is False
    # no recurrence
    assert ok(["a", "b", "c"]) is True
    assert audit(["a", "b", "c"]) == []
    # empty
    assert counts([]) == {}
    assert audit([]) == []
    assert ok([]) is True
    assert total([]) == 0
    assert distinct([]) == 0
    # not a list
    assert any("not a list" in p for p in audit("bad"))
    assert counts("bad") == {}
    assert total("bad") == 0
    # dict questions by id
    dq = [{"id": "q1", "text": "x"}, {"id": "q1", "text": "x"},
          {"id": "q2", "text": "y"}]
    assert counts(dq) == {"q1": 2, "q2": 1}
    assert audit(dq) == ["recurs: q1 (2 times)"]
    # dict without id uses text
    dt = [{"text": "hello"}, {"text": "hello"}]
    assert counts(dt) == {"hello": 2}
    print("selftest PASS")
    print("  counts, recurrence, distinct")
    print("  empty, type checks, dict keys")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
