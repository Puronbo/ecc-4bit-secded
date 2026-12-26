#!/usr/bin/env python3
"""General identity: the merge rule and the repair bound for all sizes.

The assumed USRT-REAL-749 closes rank 1 of the idea map: REAL-745 checked
T1, T2 and T6 on small cases only. This tool gives the general argument and
checks each step.

Theorem A (merge rule, every alphabet and every side count): let v0 be the
ancestor value and let S be the set of values held by at least one side that
are not equal to v0. Then (a) if |S| >= 2, the rule refuses (conflict);
(b) if |S| = 1, the rule takes the single value in S; (c) if S is empty, the
rule takes v0.

  Argument: the rule compares values only for equality. So the outcome
  depends only on the equality pattern of the k+1 values (the ancestor and
  the k sides). Each pattern is one partition of k+1 items. This tool
  enumerates every pattern for k = 2..8 sides and compares the rule with
  the theorem. Any alphabet and any k values give one of those patterns, so
  a check of all patterns covers every alphabet for that k. For k > 8 the
  same two steps of the rule (collect the changed values; take one or
  refuse) give the same result by the same argument.

Theorem B (repair bound, every 72-bit codeword): one flipped bit in a
9-byte block repairs; two flipped bits in the same block refuse; two flipped
bits in two different blocks repair.

  Argument from SPEC.md: the syndrome s is the XOR of the positions 1..71
  whose bit is 1; odd is the parity of all 72 bits. For an error vector e,
  s = XOR of the error positions in 1..71 and odd = the parity of the
  error weight. One error at j <= 71 gives (s = j, odd = 1) and the table
  flips bit j. One error at j = 72 gives (s = 0, odd = 1) and the table
  flips bit 72. Two errors at p < q give odd = 0 and:
    both p, q <= 71: s = p XOR q, not 0 because p != q;
    p = 72:          s = q, not 0.
  So s != 0 and odd = 0 for every pair: the table rejects. No pair reaches
  the (s = 0, odd = 0) "no error" row, so no pair is silently accepted.
  The table is checked for all 72 single positions and all 2556 pairs.

Implementation check: the encoder in this repository is compared with the
XOR map written from SPEC.md on 366 blocks (the zero block, all ones, the
64 basis blocks, and 300 hashed blocks). On the zero codeword all 72 single
flips repair and all 2556 double flips refuse. A composed 4-block message
shows the same for a sealed message: 288 of 288 single flips repair, 10224
of 10224 same-block pairs refuse, and 31104 of 31104 two-block pairs repair.
The spec proof covers every codeword of the linear code. The match of the
implementation to the linear map is measured on 366 blocks, not proved for
all 2^64 blocks.

Commands:
  run       print both theorems and the counts
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import branching_identity as bi  # noqa: E402
import lineage_identity as li  # noqa: E402
import triple_identity as ti  # noqa: E402

MAX_SIDES = 8
SAMPLE_BLOCKS = 300


def patterns(n):
    """All equality patterns of n values: restricted growth strings."""
    out = []

    def rec(cur, top):
        if len(cur) == n:
            out.append(tuple(cur))
            return
        for v in range(top + 2):
            cur.append(v)
            rec(cur, top if v <= top else v)
            cur.pop()

    rec([0], 0)
    return out


def expected(values, ancestor):
    """The theorem: conflict iff two or more changed values; else merge."""
    changed = {v for v in values if v != ancestor}
    if len(changed) >= 2:
        return "conflict", None
    if changed:
        return "merge", next(iter(changed))
    return "merge", ancestor


def rule_n(values, ancestor):
    """The merge rule for k sides, in the form used by REAL-744."""
    distinct = set(values)
    if len(distinct) == 1:
        return "merge", next(iter(distinct))
    changed = {v for v in values if v != ancestor}
    if len(changed) == 1:
        return "merge", next(iter(changed))
    if not changed:
        return "merge", ancestor
    return "conflict", None


def theorem_merge():
    """Theorem A: all equality patterns for k = 2..8 sides."""
    rows = []
    total = 0
    bad = []
    for k in range(2, MAX_SIDES + 1):
        pats = patterns(k + 1)
        bad_k = 0
        for pat in pats:
            vals = [b"v%d" % pat[i] for i in range(1, k + 1)]
            anc = b"v%d" % pat[0]
            if rule_n(vals, anc) != expected(vals, anc):
                bad_k += 1
        rows.append((k, len(pats), bad_k))
        total += len(pats)
        if bad_k:
            bad.append(k)
    return {"rows": rows, "total": total, "bad": bad}


def built_tools():
    """Check the two built rules against the theorem on their patterns."""
    out = {}
    for k in (2, 3):
        pats = patterns(k + 1)
        bad = 0
        for pat in pats:
            vals = [b"v%d" % pat[i] for i in range(1, k + 1)]
            anc = b"v%d" % pat[0]
            if k == 2:
                merged, conflicts, _dec = li.three_way(
                    {"x": vals[0]}, {"x": vals[1]}, {"x": anc})
                got = ("conflict", None) if conflicts else (
                    "merge", merged["x"])
            else:
                merged, conflicts, _dec = ti.three_side(
                    [{"x": v} for v in vals], {"x": anc})
                got = ("conflict", None) if conflicts else (
                    "merge", merged["x"])
            if got != expected(vals, anc):
                bad += 1
        out[k] = (len(pats), bad)
    return out


def spec_encode(block8):
    """The 64-bit encoder written from the XOR equations in SPEC.md."""
    v = int.from_bytes(block8, "little")
    bits = [0] * 73
    di = 0
    for pos in range(1, 72):
        if pos & (pos - 1):
            bits[pos] = (v >> di) & 1
            di += 1
    for k in range(7):
        p = 1 << k
        x = 0
        for u in range(1, 72):
            if u & p and u != p:
                x ^= bits[u]
        bits[p] = x
    x = 0
    for u in range(1, 72):
        x ^= bits[u]
    bits[72] = x
    out = 0
    for pos in range(1, 73):
        out |= bits[pos] << (pos - 1)
    return out.to_bytes(9, "little")


def spec_action(s, odd):
    """The decode table of SPEC.md for the syndrome and parity."""
    if s == 0 and odd == 0:
        return "none"
    if s == 0 and odd == 1:
        return 72
    if 1 <= s <= 71 and odd == 1:
        return s
    return "reject"


def theorem_table():
    """Theorem B from the decode table: all single and all pair errors."""
    single_ok = 0
    single_bad = []
    for j in range(1, 73):
        s = 0 if j == 72 else j
        if spec_action(s, 1) == j:
            single_ok += 1
        else:
            single_bad.append(j)
    pairs = 0
    pair_reject = 0
    silent = 0
    wrong = []
    for p in range(1, 73):
        for q in range(p + 1, 73):
            pairs += 1
            s = (0 if p == 72 else p) ^ (0 if q == 72 else q)
            act = spec_action(s, 0)
            if act == "reject":
                pair_reject += 1
            elif act == "none":
                silent += 1
            else:
                wrong.append((p, q))
    return {"single_ok": single_ok, "single_bad": single_bad,
            "pairs": pairs, "pair_reject": pair_reject, "silent": silent,
            "wrong": wrong}


def encode_check():
    """Compare the implementation with the spec XOR map on 366 blocks."""
    samples = [b"\x00" * 8, b"\xff" * 8]
    for i in range(64):
        blk = bytearray(8)
        blk[i // 8] = 1 << (i % 8)
        samples.append(bytes(blk))
    for i in range(SAMPLE_BLOCKS):
        samples.append(hashlib.sha256(b"enc-%d" % i).digest()[:8])
    agree = 0
    for blk in samples:
        if bi.ecc.encode_bytes64_raw(blk) == spec_encode(blk):
            agree += 1
    zero = bi.ecc.encode_bytes64_raw(b"\x00" * 8)
    return {"blocks": len(samples), "agree": agree,
            "zero_is_zero": zero == b"\x00" * 9}


def _decode(blob):
    try:
        return bi.ecc.decode_bytes64_raw(blob)
    except ValueError:
        return None


def _decode_len(blob):
    try:
        return bi.ecc.decode_bytes64_raw_len(blob)
    except ValueError:
        return None


def zero_block_check():
    """The implementation on the zero codeword: 72 singles, 2556 pairs."""
    zero = b"\x00" * 8
    z = bi.ecc.encode_bytes64_raw(zero)
    single_ok = 0
    for bit in range(72):
        if _decode(bi.flip_bits(z, [bit])) == zero:
            single_ok += 1
    pairs = 0
    refused = 0
    accepted_wrong = 0
    for p in range(72):
        for q in range(p + 1, 72):
            pairs += 1
            out = _decode(bi.flip_bits(z, [p, q]))
            if out is None:
                refused += 1
            else:
                accepted_wrong += 1
    return {"single_ok": single_ok, "pairs": pairs, "refused": refused,
            "accepted_wrong": accepted_wrong}


def message_check():
    """A composed 4-block sealed message: singles, same-block, two-block."""
    raw = b"general-identity-message"
    sealed = bi.ecc.encode_bytes64_raw_len(raw)
    blocks = len(sealed) // 9
    single_ok = 0
    for bit in range(len(sealed) * 8):
        if _decode_len(bi.flip_bits(sealed, [bit])) == raw:
            single_ok += 1
    same = 0
    for blk in range(blocks):
        base = blk * 72
        for p in range(72):
            for q in range(p + 1, 72):
                if _decode(bi.flip_bits(sealed, [base + p, base + q])) \
                        is None:
                    same += 1
    cross = 0
    cross_tot = 0
    for b1 in range(blocks):
        for b2 in range(b1 + 1, blocks):
            for p in range(72):
                for q in range(72):
                    cross_tot += 1
                    blob = bi.flip_bits(sealed, [b1 * 72 + p, b2 * 72 + q])
                    if _decode_len(blob) == raw:
                        cross += 1
    same_tot = blocks * 72 * 71 // 2
    return {"raw": len(raw), "sealed": len(sealed), "blocks": blocks,
            "single_ok": single_ok, "single_tot": len(sealed) * 8,
            "same": same, "same_tot": same_tot,
            "cross": cross, "cross_tot": cross_tot}


def check_all():
    return {"merge": theorem_merge(), "tools": built_tools(),
            "table": theorem_table(), "encode": encode_check(),
            "zero": zero_block_check(), "message": message_check()}


def run():
    r = check_all()
    t = r["merge"]
    print("Theorem A: merge rule for every alphabet and every side count")
    print("  the rule compares values only for equality, so only the equality")
    print("  pattern of the k+1 values (ancestor and k sides) matters.")
    print("  k sides  patterns  counterexamples")
    for k, n, bad in t["rows"]:
        print("  %7d  %8d  %15d" % (k, n, bad))
    print("  total    %8d  %15d" % (t["total"], sum(b for _k, _n, b in
                                                   t["rows"])))
    print("  conflict holds exactly when two or more distinct values differ")
    print("  from the ancestor; else the merge takes the one changed value,")
    print("  or the ancestor when no value differs.")
    print("  built tools on the same patterns:")
    for k, (n, bad) in sorted(r["tools"].items()):
        who = "lineage three_way" if k == 2 else "triple three_side"
        print("    k=%d %-18s %d of %d cases, %d counterexamples"
              % (k, who, n, n, bad))
    print("")

    t = r["table"]
    print("Theorem B: repair bound for every 72-bit codeword of the code")
    print("  spec table: s = XOR of error positions in 1..71, odd = parity")
    print("  single errors: %d of %d give flip of the same position"
          % (t["single_ok"], 72))
    print("  pairs: %d, refused %d, silent accepts %d, wrong %d"
          % (t["pairs"], t["pair_reject"], t["silent"], len(t["wrong"])))
    t = r["encode"]
    print("  implementation vs spec XOR map: %d of %d blocks agree"
          % (t["agree"], t["blocks"]))
    print("    zero block encodes to zero: %s" % t["zero_is_zero"])
    t = r["zero"]
    print("  zero codeword: single flips repair %d of 72; pairs refused"
          " %d of %d; accepted wrong %d"
          % (t["single_ok"], t["refused"], t["pairs"],
             t["accepted_wrong"]))
    t = r["message"]
    print("  composed message: %d raw bytes, %d sealed bytes, %d blocks"
          % (t["raw"], t["sealed"], t["blocks"]))
    print("    single flips repair %d of %d"
          % (t["single_ok"], t["single_tot"]))
    print("    same-block pairs refused %d of %d"
          % (t["same"], t["same_tot"]))
    print("    two-block pairs repair %d of %d"
          % (t["cross"], t["cross_tot"]))
    print("")
    print("theorem A holds for all alphabets and 2 to 8 sides by patterns;")
    print("the same two steps of the rule give all larger side counts.")
    print("theorem B holds for all codewords of the linear code by the spec")
    print("table; the implementation matches that map on 366 blocks.")
    return 0


def selftest():
    r = check_all()
    t = r["merge"]
    want = {2: 5, 3: 15, 4: 52, 5: 203, 6: 877, 7: 4140, 8: 21147}
    got = {k: n for k, n, _b in t["rows"]}
    assert got == want, got
    assert all(b == 0 for _k, _n, b in t["rows"])
    assert t["total"] == sum(want.values()) == 26439
    assert r["tools"] == {2: (5, 0), 3: (15, 0)}, r["tools"]
    t = r["table"]
    assert t["single_ok"] == 72 and t["single_bad"] == []
    assert t["pairs"] == 2556 and t["pair_reject"] == 2556
    assert t["silent"] == 0 and t["wrong"] == []
    t = r["encode"]
    assert t["blocks"] == 366 and t["agree"] == 366 and t["zero_is_zero"]
    t = r["zero"]
    assert t["single_ok"] == 72 and t["pairs"] == 2556
    assert t["refused"] == 2556 and t["accepted_wrong"] == 0
    t = r["message"]
    assert t["blocks"] == 4 and t["single_ok"] == t["single_tot"] == 288
    assert t["same"] == t["same_tot"] == 10224
    assert t["cross"] == t["cross_tot"] == 31104
    print("selftest PASS")
    print("  theorem A: 26439 equality patterns over 2 to 8 sides, 0")
    print("  counterexamples; the built two-side and three-side rules agree")
    print("  theorem B: 72 single errors correct, 2556 pairs refuse, 0 silent")
    print("  accepts; the implementation matches the spec map on 366 blocks")
    print("  the zero codeword and a 4-block message show the bound")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
