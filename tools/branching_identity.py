#!/usr/bin/env python3
"""Branching identity: a split copies a record; it does not stretch identity.

USRT-REAL-724 asks if one system can divide into two while both successors
preserve its identity. This tool applies the ledger rule to that question.

Before the split it stores one record and its SHA-256 datum:

  - the component list (names and content hashes)
  - the relationship list
  - the behaviour on a fixed test set

The record is sealed with 64rawlen. After the split, each successor is checked
against the stored datum:

  copy    two full copies both verify ZERO against the record
  cover   overlapping parts make a cover, not a partition
  fault   a changed component gives MISMATCH; a bit flip in the sealed record
          is repaired or refused, never accepted wrong
  rhyme   equal-weight means of the note's percentages are 75% and 50%,
          not 83% and 67%; no weights are stated

Commands:
  run       run the four cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bindings", "python"))
import ecc  # noqa: E402

COMPONENTS = {
    "a": b"alpha",
    "b": b"bravo",
    "c": b"charlie",
    "d": b"delta",
    "e": b"echo",
    "f": b"foxtrot",
}
RELATIONS = [
    ("a", "c"), ("b", "c"), ("c", "d"),
    ("d", "e"), ("e", "f"), ("a", "b"),
]
TEST_SET = [b"in-0", b"in-1", b"in-2"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run_behaviour(components, test_set=TEST_SET):
    """A fixed test set: for each input, fold every component in name order."""
    result = {}
    for x in test_set:
        h = x
        for name in sorted(components):
            h = hashlib.sha256(h + name.encode() + b"=" + components[name]).digest()
        result[x.decode()] = h.hex()
    return result


def make_record(components, relations):
    return {
        "components": [
            {"name": k, "sha256": sha(components[k])} for k in sorted(components)
        ],
        "relations": sorted([list(r) for r in relations]),
        "behaviour": run_behaviour(components),
    }


def canonical(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":")).encode()


def seal_record(record):
    raw = canonical(record)
    sealed = ecc.encode_bytes64_raw_len(raw)
    datum = sha(raw)
    return sealed, datum, raw


def verify_record(sealed, datum, expected):
    """Return (verdict, decoded_bytes). Verdict is ZERO, MISMATCH, or REFUSED."""
    try:
        raw = ecc.decode_bytes64_raw_len(sealed)
    except ValueError:
        return "REFUSED", None
    if sha(raw) != datum or raw != expected:
        return "MISMATCH", raw
    return "ZERO", raw


def filter_relations(relations, names):
    names = set(names)
    return [r for r in relations if r[0] in names and r[1] in names]


def flip_bits(blob, bits):
    b = bytearray(blob)
    for bit in bits:
        b[bit // 8] ^= 1 << (bit % 8)
    return bytes(b)


def run():
    original = make_record(COMPONENTS, RELATIONS)
    sealed, datum, raw0 = seal_record(original)
    print("record: %d bytes, sealed: %d bytes, %d components"
          % (len(raw0), len(sealed), len(COMPONENTS)))
    print("datum (SHA-256 of the record): %s" % datum[:16])
    print("")

    # 1. Two full copies. Both match the record. They are still two systems.
    copy_a = make_record(dict(COMPONENTS), list(RELATIONS))
    copy_b = make_record(dict(COMPONENTS), list(RELATIONS))
    va, _ = verify_record(*seal_record(copy_a)[:2], raw0)
    vb, _ = verify_record(*seal_record(copy_b)[:2], raw0)
    print("copy: two full copies")
    print("  copy a: %s   copy b: %s" % (va, vb))
    print("  both match the record: %s" % (va == "ZERO" and vb == "ZERO"))
    print("  strict identity is transitive and single-valued, so two different")
    print("  successors cannot both be strictly identical to the original.")
    print("  the record says 'matches these parts, relations, behaviour'.")
    print("")

    # 2. An overlap split: shared parts make a cover, not a partition.
    part_a = {k: COMPONENTS[k] for k in ("a", "b", "c", "d")}
    part_b = {k: COMPONENTS[k] for k in ("c", "d", "e", "f")}
    rec_a = make_record(part_a, filter_relations(RELATIONS, part_a))
    rec_b = make_record(part_b, filter_relations(RELATIONS, part_b))
    va, _ = verify_record(*seal_record(rec_a)[:2], raw0)
    vb, _ = verify_record(*seal_record(rec_b)[:2], raw0)
    whole = set(COMPONENTS)
    names_a, names_b = set(part_a), set(part_b)
    is_cover = (names_a | names_b) == whole
    is_partition = is_cover and not (names_a & names_b)
    shared = sorted(names_a & names_b)
    print("cover: split with shared parts")
    print("  a = %s   b = %s" % (sorted(names_a), sorted(names_b)))
    print("  union is the whole: %s   shared: %s" % (is_cover, shared))
    print("  cover: %s   partition: %s" % (is_cover, is_partition))
    print("  against the full record: a %s, b %s" % (va, vb))
    print("")

    # 3. A damaged successor and a damaged sealed record.
    bad = dict(COMPONENTS)
    bad["b"] = b"bravX"
    rec_bad = make_record(bad, RELATIONS)
    v_bad, _ = verify_record(*seal_record(rec_bad)[:2], raw0)
    v_one, raw_one = verify_record(flip_bits(sealed, [0]), datum, raw0)
    v_three, raw_three = verify_record(flip_bits(sealed, [0, 1, 2]), datum, raw0)
    print("fault:")
    print("  one changed component (b): %s" % v_bad)
    print("  sealed record, 1 bit flipped: %s" % v_one)
    print("  sealed record, 3 bits flipped: %s" % v_three)
    print("")

    # 4. The quoted averages are not a measurement.
    pairs = [(80, 70, 83), (40, 60, 67)]
    print("rhyme: quoted interactive averages")
    for m, o, q in pairs:
        mean = (m + o) / 2
        print("  %d%% and %d%%: equal-weight mean %.0f%%, quoted %d%%"
              % (m, o, mean, q))
    print("  the note gives no weights and no procedure, so the quoted")
    print("  numbers cannot be repeated. they are a rhyme, not a measurement.")
    print("")
    print("a split copies a record. both copies can match it. the record is")
    print("the decision, and it must exist before the split.")
    return 0


def selftest():
    original = make_record(COMPONENTS, RELATIONS)
    sealed, datum, raw0 = seal_record(original)
    assert ecc.decode_bytes64_raw_len(sealed) == raw0

    # Two full copies both match the stored record.
    for _ in range(2):
        copy = make_record(dict(COMPONENTS), list(RELATIONS))
        v, raw = verify_record(*seal_record(copy)[:2], raw0)
        assert v == "ZERO" and raw == raw0

    # Overlap split: cover, not partition; neither matches the full record.
    part_a = {k: COMPONENTS[k] for k in ("a", "b", "c", "d")}
    part_b = {k: COMPONENTS[k] for k in ("c", "d", "e", "f")}
    names_a, names_b = set(part_a), set(part_b)
    assert (names_a | names_b) == set(COMPONENTS)
    assert names_a & names_b == {"c", "d"}
    for part in (part_a, part_b):
        rec = make_record(part, filter_relations(RELATIONS, part))
        v, _ = verify_record(*seal_record(rec)[:2], raw0)
        assert v == "MISMATCH"

    # One changed component is caught exactly.
    bad = dict(COMPONENTS)
    bad["b"] = b"bravX"
    rec_bad = make_record(bad, RELATIONS)
    v_bad, _ = verify_record(*seal_record(rec_bad)[:2], raw0)
    assert v_bad == "MISMATCH"

    # Sealed record: a 1-bit flip is repaired; a 3-bit flip is never ZERO.
    v_one, raw_one = verify_record(flip_bits(sealed, [0]), datum, raw0)
    assert v_one == "ZERO" and raw_one == raw0
    v_three, _ = verify_record(flip_bits(sealed, [0, 1, 2]), datum, raw0)
    assert v_three != "ZERO"

    # The note's averages do not follow from an equal-weight mean.
    assert (80 + 70) / 2 == 75.0 and 75.0 != 83
    assert (40 + 60) / 2 == 50.0 and 50.0 != 67

    print("selftest PASS")
    print("  two full copies both verify ZERO against the pre-split record")
    print("  the overlap split is a cover, not a partition, and fails the record")
    print("  one changed component gives MISMATCH")
    print("  a 1-bit record flip repairs; a 3-bit flip is never accepted")
    print("  equal-weight means are 75% and 50%, not 83% and 67%")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
