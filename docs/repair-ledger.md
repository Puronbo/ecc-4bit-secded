# The repair ledger

This is my own framing. It does not replace
[quantum-suicide-link.md](quantum-suicide-link.md). It takes the one part that
can be exact and makes it a tool.

## The rule

> Zero error is a decision, not a distance.

A distance can say "near". It cannot say "exact" unless a datum is stored and
the comparison is byte-for-byte. So the tool keeps a ledger: the encoded file
plus the SHA-256 of the original. "Zero" is then a test with one answer:
the decoded bytes equal the datum.

This is why the quantum-suicide link stays a `rhyme`. There is no stored datum
for "the observer survives". There is a datum for a file.

## The three ledgers

| Ledger | Datum | Zero is decidable? | Label |
| --- | --- | --- | --- |
| Stored file | The file you sealed | Yes, by hash | `exact` |
| Formal checker | The property the checker tests | Yes, for that property | `exact` for the check |
| Model output | The intended answer | No, it is not stored | `rhyme` |

The middle row is the useful one for AI work: a compiler error or a failed
schema check is an exact negative. A pass is only exact for the checked
property.

## How the tool works

`tools/repair_ledger.py` has four commands:

- `seal FILE`: encode with `64rawlen` and write `FILE.ecc` and `FILE.ecc.json`.
  The record holds the SHA-256 of the datum and the block count.
- `verify FILE.ecc`: decode and compare. Prints `ZERO` only on a byte-identical
  repair. Refuses a block with 2 or more errors.
- `flip FILE.ecc N`: flip one bit, for a demonstration.
- `selftest`: prove the claims on one 72-bit block.

Example:

```sh
python3 tools/repair_ledger.py selftest
python3 tools/repair_ledger.py seal model.bin
python3 tools/repair_ledger.py flip model.bin.ecc 3
python3 tools/repair_ledger.py verify model.bin.ecc   # ZERO
```

What the self-test proves:

1. Every one-bit flip in the 72-bit block is repaired. `E = 0` for all 72.
2. Every two-bit flip in the block is refused. `E` is never reported as zero.
3. At `p = 0.01`, the measured repair rate matches
   `P = (1−p)^72 + 72·p·(1−p)^71`.

## Measured limits

`limits` gives these results on one 72-bit block:

| Errors in one block | Patterns | Repaired to datum | Refused | Wrong |
| --- | --- | --- | --- | --- |
| 1 | 72 (all) | 72 | 0 | 0 |
| 2 | 2,556 (all) | 0 | 2,556 | 0 |
| 3 | 59,640 (all) | 0 | 59,640 | 0 |
| 4–6 | 20,000 each | 0 | all | 0 |

On a 16-byte datum, a random 3-bit sample found 14 wrong decodes in 50,000
(0.028%). These are undetected miscorrections. The code accepts them, but the
SHA-256 record turns each one into `MISMATCH`. So the ledger keeps the zero
honest even where the code alone would not.

One flip in each of three blocks is repaired in all three blocks. The blocks
are independent.

## The honest limit

The ledger says "the stored bytes came back". It does not say "the answer is
right". For model output there is no stored datum, so the ledger cannot open.
That gap is not a geometry problem. It is a missing datum.

The circle metric in the other note is a scaled Lee distance on `Z_2^64`.
It does not match bit flips. `metric` prints the measured pairs:

| Pair | Hamming | Circle (Lee) |
| --- | --- | --- |
| `0` vs `2^64 − 1` | 64 | 1 |
| `0` vs `2^63` | 1 | `2^63` |

The rows disagree both ways. The ledger uses SHA-256 and the Hamming distance
of the code, not the circle. That keeps the zero honest.

## Real-file trial

`trial FILE [p] [n]` measures the formula on a real file. On `libecc.so`
(42,696 bytes, 5,338 blocks) at `p = 10⁻⁵` and 100 trials, all 100 decoded to
the exact datum. The formula predicts 0.9986 for all blocks, so the result is
in range. The sample is small; the tool prints both numbers.

## Selection is not repair, measured

`tools/selection_trial.py` uses a synthetic model. Each sample has a true
quality `q` and a style flag `s` that the verifier likes. The true check passes
only when `q ≥ 0.5` and `s = 0`. The proxy verifier scores `q + 0.7·s + noise`
and picks the best of `N`. Results with 20,000 trials per `N`:

| N | Perfect verifier | Proxy verifier | Proxy picks `s=1` |
| --- | --- | --- | --- |
| 1 | 0.397 | 0.397 | 0.21 |
| 4 | 0.871 | 0.434 | 0.51 |
| 16 | 0.9996 | 0.137 | 0.86 |
| 64 | 1.000 | 0.006 | 0.99 |
| 256 | 1.000 | 0.0003 | 0.9998 |

The perfect verifier improves with `N`. The proxy verifier gets worse: it
learns the bias, not the quality. This is selection, not repair. There is no
datum to return to.

This is exact for the synthetic model only. It is not a measurement of a real
model. The run shows the shape of the failure, not a number for any model.

## The middle row, measured on a real checker

The table above says a formal checker is exact for what it checks. That was a
claim. `tools/checker_ledger.py` measures it with a real checker: the Python
compiler. It flips one bit in a real source file and runs two checkers on the
same mutant.

- `C1` is the syntax check alone.
- `C2` is the syntax check plus a stored datum: the SHA-256 of the compiled
  code object. This is the ledger rule again, applied to a checker.
- `C3` is the same datum with the line and column tables removed. A program
  on a new line is the same program.

`selftest` proves the fixed cases: `C1` accepts a semantic change
(`y = x + 3` after `y = x + 2`), and `C2` and `C3` refuse it. `C2` accepts a
trailing comment, which keeps the code object equal. A comment on its own line
shifts the line numbers: `C2` refuses it, `C3` accepts it. Every checker
refuses broken syntax.

`run FILE [n] [seed]` with 4,000 mutants per file. "Same program" ignores line
numbers, so a flip in a comment counts as the same program.

| File | Checker | Passes | Same program | New program |
| --- | --- | --- | --- | --- |
| `bindings/python/ecc.py` (19,898 B) | `C1` syntax | 1,933 | 12 | 1,921 |
| | `C2` syntax + datum | 11 | 11 | 0 |
| | `C3` datum, line-blind | 12 | 12 | 0 |
| `bindings/python/test_ecc.py` (10,794 B) | `C1` syntax | 1,759 | 137 | 1,622 |
| | `C2` syntax + datum | 137 | 137 | 0 |
| | `C3` datum, line-blind | 137 | 137 | 0 |

`New program` is the false pass: the checker says yes to a different program.
`C1` does that in about half of all one-bit mutants. `C2` and `C3` do it zero
times. `C2` and `C3` agree on these runs because a one-bit flip almost never
moves a line; the self-test shows where they differ.

The negative is exact for all three. `C1` refuses 2,067 of 4,000 on `ecc.py`,
and every refusal is a real break. The positive is exact only where a datum is
stored. A green compile is not a green program.

The datum sets what zero means. `C2` says a moved comment is an error. `C3`
says it is not. Neither is wrong; they are different zeros. A stricter datum
is not a better zero.

This is the AI case in one table. A failed test is an exact negative that you
can trust. A passed test is exact only for the property that the test holds a
datum for. For "the answer is right" there is no datum, so the pass stays a
`rhyme`.
