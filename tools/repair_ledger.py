#!/usr/bin/env python3
"""Repair ledger: an exact zero-error record for stored files.

The ledger has one rule: "zero error" is a decision, not a distance. You can
decide it only when a datum is stored and hashed. This tool stores the datum
(the encoded file and its SHA-256), then measures the repaired file against it.

Commands:
  seal FILE          Encode FILE with 64rawlen and write FILE.ecc + FILE.ecc.json.
  verify FILE.ecc    Decode the sealed file and compare its SHA-256 to the
                     record. Prints ZERO only when the file is byte-identical
                     to the datum.
  flip FILE.ecc N    Flip bit N of the sealed file (for a demonstration).
  selftest           Prove the SECDED claims on one 72-bit block:
                     every 1-bit flip is repaired, every 2-bit flip is refused,
                     and the repair rate matches the formula.
  limits             Measure 1, 2, and 3-bit flips in one block, sample
                     larger patterns, and show the per-block limit.
  metric             Compare the circle (Lee) distance with the Hamming
                     distance. Shows why the circle is the wrong picture
                     for bit-flip repair.
  trial FILE [p] [n] Measure the repair rate on a real sealed file.
  show FILE.ecc      Print the ledger record as JSON.

Exit codes: 0 exact zero, 1 mismatch, 2 refused (detected but not repaired).
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bindings" / "python"))

import ecc  # noqa: E402

MODE = "64rawlen"
SIDECAR = ".json"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record_path(sealed: Path) -> Path:
    return sealed.with_name(sealed.name + SIDECAR)


def seal(path: Path) -> int:
    data = path.read_bytes()
    sealed = ecc.encode_bytes64_raw_len(data)
    out = path.with_name(path.name + ".ecc")
    out.write_bytes(sealed)
    rec = {
        "tool": "repair-ledger",
        "version": 1,
        "mode": MODE,
        "datum_sha256": digest(data),
        "datum_bytes": len(data),
        "sealed_bytes": len(sealed),
        "blocks": (len(data) + 8 + 7) // 8,
        "sealed_file": out.name,
    }
    record_path(out).write_text(json.dumps(rec, indent=2) + "\n")
    print(f"sealed {path.name}: {len(data)} -> {len(sealed)} bytes")
    print(f"datum sha256: {rec['datum_sha256']}")
    print(f"record: {record_path(out).name}")
    return 0


def load_record(sealed: Path) -> dict | None:
    path = record_path(sealed)
    if not path.exists():
        return None
    return json.loads(path.read_text())


def verify(path: Path) -> int:
    rec = load_record(path)
    sealed = path.read_bytes()
    try:
        data, stats = ecc.decode_bytes64_raw_len_stats(sealed)
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        print("The block has 2 or more errors. The datum cannot be recovered.")
        return 2
    got = digest(data)
    if rec is None:
        print(f"decoded {len(data)} bytes, no record to compare")
        print(f"datum sha256: {got}")
        return 1
    print(f"repaired bits: {stats['corrected_bits']}")
    print(f"decoded sha256: {got}")
    print(f"expected sha256: {rec['datum_sha256']}")
    if got == rec["datum_sha256"] and len(data) == rec["datum_bytes"]:
        print("ZERO: the repaired file is exact. E = 0.")
        return 0
    print("MISMATCH: E > 0. The repair did not return the datum.")
    return 1


def flip(path: Path, bit: int) -> int:
    data = bytearray(path.read_bytes())
    if not 0 <= bit < len(data) * 8:
        print(f"bit must be in 0..{len(data) * 8 - 1}")
        return 1
    data[bit // 8] ^= 1 << (bit % 8)
    path.write_bytes(bytes(data))
    print(f"flipped bit {bit} in {path.name}")
    return 0


def show(path: Path) -> int:
    rec = load_record(path)
    if rec is None:
        print("no record")
        return 1
    print(json.dumps(rec, indent=2))
    return 0


def selftest() -> int:
    # The 8-byte length prefix fills one 9-byte block. An empty datum is one
    # exact 72-bit block, so the bit counts below are the SECDED limits.
    datum = b""
    sealed = ecc.encode_bytes64_raw_len(datum)
    assert len(sealed) == 9, "one 64rawlen block holds 8 data bytes plus length"
    bits = len(sealed) * 8

    for bit in range(bits):
        broken = bytearray(sealed)
        broken[bit // 8] ^= 1 << (bit % 8)
        data, stats = ecc.decode_bytes64_raw_len_stats(bytes(broken))
        assert data == datum, f"1-bit flip at {bit} not repaired"
        assert stats["corrected_bits"] == 1
    print(f"1-bit flips: all {bits} positions repaired, E = 0")

    for first in range(bits):
        for second in range(first + 1, bits):
            broken = bytearray(sealed)
            broken[first // 8] ^= 1 << (first % 8)
            broken[second // 8] ^= 1 << (second % 8)
            try:
                ecc.decode_bytes64_raw_len_stats(bytes(broken))
            except ValueError:
                continue
            raise AssertionError(f"2-bit flip at {first},{second} was not refused")
    print(f"2-bit flips: all {bits * (bits - 1) // 2} pairs refused")

    p = 0.01
    trials = 20000
    rng = random.Random(0)
    measured = 0
    exact = 0
    for _ in range(trials):
        broken = bytearray(sealed)
        for bit in range(bits):
            if rng.random() < p:
                broken[bit // 8] ^= 1 << (bit % 8)
        try:
            data, _ = ecc.decode_bytes64_raw_len_stats(bytes(broken))
        except ValueError:
            continue
        measured += 1
        if data == datum:
            exact += 1
    predicted = (1 - p) ** bits + bits * p * (1 - p) ** (bits - 1)
    observed = exact / trials
    sigma = (predicted * (1 - predicted) / trials) ** 0.5
    print(f"repair rate p=0.01: observed {observed:.4f}, formula {predicted:.4f}")
    assert abs(observed - predicted) < 4 * sigma + 1e-4, "repair rate is off"
    print("selftest: PASS")
    return 0


def metric() -> int:
    m = 1 << 64
    print("pair                 Hamming  Lee    note")
    for a, b, note in (
        (0, m - 1, "1 circle step, 64 flips"),
        (0, 1 << 63, "half circle, 1 flip"),
        (0, 1, "1 step, 1 flip"),
    ):
        hamming = (a ^ b).bit_count()
        lee = min(abs(a - b), m - abs(a - b))
        print(f"{a:>5} vs {b:<12} {hamming:>7}  {lee:<5}  {note}")
    print("The code repairs Hamming errors. The circle shows Lee steps.")
    print("They are not the same metric, so the circle cannot decide E = 0.")
    return 0


def trial(path: str, p: float, trials: int) -> int:
    data = Path(path).read_bytes()
    sealed = ecc.encode_bytes64_raw_len(data)
    bits = len(sealed) * 8
    blocks = (len(data) + 8 + 7) // 8
    rng = random.Random(0)
    exact = refused = wrong = 0
    for _ in range(trials):
        broken = bytearray(sealed)
        for bit in range(bits):
            if rng.random() < p:
                broken[bit // 8] ^= 1 << (bit % 8)
        try:
            out, _ = ecc.decode_bytes64_raw_len_stats(bytes(broken))
        except ValueError:
            refused += 1
            continue
        if out == data:
            exact += 1
        else:
            wrong += 1
    per_block = (1 - p) ** 72 + 72 * p * (1 - p) ** 71
    predicted = per_block ** blocks
    print(f"file {path}: {len(data)} bytes, {blocks} blocks")
    print(f"p = {p}, trials = {trials}")
    print(f"exact {exact} | wrong {wrong} | refused {refused}")
    print(f"predicted all-block repair = {predicted:.4f}")
    print(f"observed all-block repair = {exact / trials:.4f}")
    return 0


def limits() -> int:
    # Use the raw block decoder, not the length-prefixed decoder. The length
    # guard refuses any wrong length word, so it hides a wrong correction and
    # inflates the refused count. One block holds 8 data bytes.
    datum = bytes(8)
    sealed = ecc.encode_bytes64_raw(datum)
    bits = len(sealed) * 8

    def classify(broken: bytearray) -> tuple[str, bool]:
        try:
            data = ecc.decode_bytes64_raw(bytes(broken))
        except ValueError:
            return "refused", False
        return ("exact", True) if data == datum else ("wrong", True)

    from itertools import combinations

    for count in (1, 2, 3):
        stats = {"exact": 0, "refused": 0, "wrong": 0}
        for combo in combinations(range(bits), count):
            broken = bytearray(sealed)
            for bit in combo:
                broken[bit // 8] ^= 1 << (bit % 8)
            result, _ = classify(broken)
            stats[result] += 1
        total = sum(stats.values())
        print(
            f"{count}-bit flips: {total} patterns | "
            f"exact {stats['exact']} | refused {stats['refused']} | "
            f"wrong {stats['wrong']}"
        )

    rng = random.Random(0)
    for count in (4, 5, 6):
        stats = {"exact": 0, "refused": 0, "wrong": 0}
        trials = 20000
        for _ in range(trials):
            broken = bytearray(sealed)
            for bit in rng.sample(range(bits), count):
                broken[bit // 8] ^= 1 << (bit % 8)
            result, _ = classify(broken)
            stats[result] += 1
        print(
            f"{count}-bit flips: {trials} sampled | "
            f"exact {stats['exact']} | refused {stats['refused']} | "
            f"wrong {stats['wrong']}"
        )

    # Miscorrection probe over a whole sealed file: 3-bit errors are refused
    # often, but some decode to a wrong word. The hash catches them.
    data = bytes(range(16))
    multi = ecc.encode_bytes64_raw_len(data)
    rng = random.Random(1)
    wrong = 0
    trials = 50000
    big_bits = len(multi) * 8
    for _ in range(trials):
        broken = bytearray(multi)
        for bit in rng.sample(range(big_bits), 3):
            broken[bit // 8] ^= 1 << (bit % 8)
        try:
            out, _ = ecc.decode_bytes64_raw_len_stats(bytes(broken))
        except ValueError:
            continue
        wrong += out != data
    print(
        f"3-bit sample over a 27-byte sealed file: {wrong}/{trials} decoded wrong "
        f"({100 * wrong / trials:.3f}%) - the record turns these into MISMATCH"
    )

    # One flip per block across 3 blocks: every block sees one error.
    assert len(multi) == 3 * 9
    repaired = 0
    for offset in range(0, len(multi), 9):
        broken = bytearray(multi)
        broken[offset] ^= 0x01
        out, _ = ecc.decode_bytes64_raw_len_stats(bytes(broken))
        repaired += out == data
    print(f"3 blocks, 1 flip in one block per trial: {repaired}/3 repaired to the datum")
    print("The ledger record (SHA-256) turns every 'wrong' into MISMATCH.")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == "seal" and len(argv) == 3:
        return seal(Path(argv[2]))
    if cmd == "verify" and len(argv) == 3:
        return verify(Path(argv[2]))
    if cmd == "flip" and len(argv) == 4:
        return flip(Path(argv[2]), int(argv[3]))
    if cmd == "show" and len(argv) == 3:
        return show(Path(argv[2]))
    if cmd == "selftest" and len(argv) == 2:
        return selftest()
    if cmd == "limits" and len(argv) == 2:
        return limits()
    if cmd == "metric" and len(argv) == 2:
        return metric()
    if cmd == "trial" and len(argv) in (3, 4, 5):
        p = float(argv[3]) if len(argv) > 3 else 0.001
        trials = int(argv[4]) if len(argv) > 4 else 200
        return trial(argv[2], p, trials)
    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
