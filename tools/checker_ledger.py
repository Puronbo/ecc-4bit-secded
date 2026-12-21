#!/usr/bin/env python3
"""The checker ledger.

The claim: a checker gives an exact negative and a weak positive. This tool
measures that claim on a real checker, not a synthetic one.

The checker is the Python compiler on a real source file. Two versions run on
the same mutants:

  C1  syntax only.  A pass means "this still parses".
  C2  syntax plus a stored datum.  A pass means "this is the same program".

C2 stores the SHA-256 of the marshalled code object. That stored datum is
what turns a weak positive into a zero.

Commands:
  run FILE [n] [p]   flip bits, compare both checkers
  selftest           small fixed case, no file needed

Exit 0 on success. No file is written.
"""

import argparse
import hashlib
import marshal
import random
import sys
import warnings


def compile_bytes(src, name):
    """Compile source. Return (code_object, None) or (None, error string)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return compile(src.decode("utf-8"), name, "exec"), None
    except Exception as exc:  # SyntaxError, ValueError, UnicodeDecodeError
        return None, "%s: %s" % (type(exc).__name__, exc)


def digest(code):
    return hashlib.sha256(marshal.dumps(code)).hexdigest()


def normalize(code):
    """Drop the line and column tables from a code object, and from the
    code objects nested in it. Line numbers are position data, not program
    data. A comment on its own line moves them, but changes nothing else."""
    consts = tuple(
        normalize(c) if hasattr(c, "co_code") else c for c in code.co_consts
    )
    kwargs = {"co_consts": consts, "co_firstlineno": 0}
    for name in ("co_linetable", "co_columntable"):
        if hasattr(code, name):
            kwargs[name] = b""
    return code.replace(**kwargs)


def line_blind_digest(code):
    return hashlib.sha256(marshal.dumps(normalize(code))).hexdigest()


def check_syntax(src, name, datum):
    """C1: passes when the source compiles."""
    code, _err = compile_bytes(src, name)
    return code is not None


def check_datum(src, name, datum):
    """C2: passes only when the compiled program equals the datum."""
    code, _err = compile_bytes(src, name)
    return code is not None and digest(code) == datum


def check_line_blind(src, name, datum):
    """C3: passes when the program equals the datum after line numbers are
    removed. The datum of C3 is line_blind_digest, not digest."""
    code, _err = compile_bytes(src, name)
    return code is not None and line_blind_digest(code) == datum


def mutate(src, rng):
    """Return a copy with one random bit flipped in the source bytes."""
    data = bytearray(src)
    bit = rng.randrange(len(data) * 8)
    data[bit // 8] ^= 1 << (bit % 8)
    return bytes(data)


def run(path, n, rng):
    src = open(path, "rb").read()
    name = path
    code, err = compile_bytes(src, name)
    if code is None:
        print("the original file does not compile: %s" % err)
        return 1
    datum = digest(code)
    blind = line_blind_digest(code)

    # Per checker: [passes, passes with new text but the same code, passes with new code]
    rows = {"C1": [0, 0, 0], "C2": [0, 0, 0], "C3": [0, 0, 0]}
    for _ in range(n):
        m = mutate(src, rng)
        text_changed = m != src
        for label, fn, d in (
            ("C1", check_syntax, datum),
            ("C2", check_datum, datum),
            ("C3", check_line_blind, blind),
        ):
            if not fn(m, name, d):
                continue
            rows[label][0] += 1
            code, _err = compile_bytes(m, name)
            # "Same program" ignores line numbers, so a moved comment counts
            # as the same program. Every checker is judged by that rule.
            same_code = code is not None and line_blind_digest(code) == blind
            if same_code:
                rows[label][1] += 1
            else:
                rows[label][2] += 1

    print("file      %s" % path)
    print("bytes     %d (one flipped bit per mutant)" % len(src))
    print("mutants   %d" % n)
    print("")
    print("%-3s %-18s %8s %9s %13s" % ("", "checker", "passes", "same prog", "new program"))
    for label, what in (
        ("C1", "syntax only"),
        ("C2", "syntax + datum"),
        ("C3", "datum, line-blind"),
    ):
        passes, same, other = rows[label]
        print("%-3s %-18s %8d %9d %13d" % (label, what, passes, same, other))
    print("")
    print("'same prog'  the mutant passes and the program is unchanged, with")
    print("             line numbers ignored. A flip in a comment is an example.")
    print("'new program' the mutant passes and the program is different. This is")
    print("             the false pass: the checker says yes to a new program.")
    print("             For C2 and C3 it must be 0, by construction.")
    print("")
    print("One-bit flips never shift a statement to a new line, so C3 and C2 agree")
    print("on this run. The selftest shows where they differ: a comment on its own")
    print("line moves the line numbers.")
    print("")
    print("C1 says yes to a new program often. C2 never does, because it holds a")
    print("stored datum. So a checker is an exact negative. Its positive is exact")
    print("only for the property that stores a datum.")
    print("")
    print("C3 holds a coarser datum: the program without line numbers. It accepts")
    print("a moved comment, which C2 refuses, and refuses a new program. The datum")
    print("sets what zero means. A stricter datum is not a better zero; it is a")
    print("different one.")
    return 0


def selftest():
    src = b"x = 1\ny = x + 2\n"
    rng = random.Random(7)
    code, err = compile_bytes(src, "s")
    assert err is None, err
    datum = digest(code)
    blind = line_blind_digest(code)

    # The original passes every checker, with no false pass.
    assert check_syntax(src, "s", datum)
    assert check_datum(src, "s", datum)
    assert check_line_blind(src, "s", blind)

    # A semantic change that still parses: C1 passes, C2 does not.
    changed = b"x = 1\ny = x + 3\n"
    assert check_syntax(changed, "s", datum), "C1 should accept a semantic change"
    assert not check_datum(changed, "s", datum), "C2 must refuse a semantic change"

    # A trailing comment keeps the line numbers, so the code object is equal.
    commented = b"x = 1  # note\ny = x + 2\n"
    assert check_datum(commented, "s", datum), "a trailing comment must not change the code"

    # A new first line shifts the line numbers, so C2 refuses it.
    shifted = b"# note\nx = 1\ny = x + 2\n"
    assert check_syntax(shifted, "s", datum)
    assert not check_datum(shifted, "s", datum), "a line shift must change the datum"
    assert check_line_blind(shifted, "s", blind), "C3 must accept a line shift"

    # Broken syntax: every checker refuses it, C3 included.
    broken = b"x = (\n"
    assert not check_syntax(broken, "s", datum)
    assert not check_datum(broken, "s", datum)
    assert not check_line_blind(broken, "s", blind), "C3 must refuse broken syntax"

    # C3 still refuses a new program.
    assert not check_line_blind(changed, "s", blind), "C3 must refuse a semantic change"

    # The mutator always changes the input.
    for _ in range(200):
        assert mutate(src, rng) != src

    print("selftest PASS")
    print("  C1 accepts a semantic change, C2 and C3 refuse it")
    print("  C2 accepts a trailing comment, and refuses a line shift")
    print("  C3 accepts that line shift and still refuses a new program")
    print("  every checker refuses broken syntax")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["run", "selftest"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("n", nargs="?", type=int, default=2000)
    ap.add_argument("seed", nargs="?", type=int, default=1)
    a = ap.parse_args()

    if a.command == "selftest":
        return selftest()
    if not a.file:
        ap.error("run needs a file")
    if a.n <= 0:
        ap.error("n must be positive")
    return run(a.file, a.n, random.Random(a.seed))


if __name__ == "__main__":
    sys.exit(main())
