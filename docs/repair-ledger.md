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

`limits` gives these results on one 72-bit block, using the raw block decoder:

| Errors in one block | Patterns | Repaired to datum | Refused | Wrong |
| --- | --- | --- | --- | --- |
| 1 | 72 (all) | 72 | 0 | 0 |
| 2 | 2,556 (all) | 0 | 2,556 | 0 |
| 3 | 59,640 (all) | 0 | 14,336 | 45,304 |
| 4 | 1,028,790 (all) | 0 | 1,017,464 | 11,326 |
| 5 | 20,000 sampled | 0 | 6,477 | 13,523 |
| 6 | 20,000 sampled | 0 | 19,827 | 173 |

At weight 4, a wrong result includes the weight-4 codewords: an error that is
exactly a codeword turns the datum into another codeword, so the decoder has
no reason to refuse. That is why weight 4 has more wrong cases than refused
ones in the sampled rows at 5 and 6.

A `wrong` result is a miscorrection: the decoder flips one bit, says
"corrected", and returns a different word. With eight data bytes plus one
parity byte, one block corrects one error and detects two. A three-bit error
can look like a one-bit error, so it is silently miscorrected. Most three-bit
patterns are like that.

> Correction. An earlier version of this table said every 3-bit pattern was
> refused. That was wrong. The run used the length-prefixed decoder on an empty
> datum, and its length guard refuses any wrong length word. The guard hid the
> miscorrection and inflated the refused count. `limits` now uses the raw block
> decoder.

On a whole sealed file, the mistakes are common. `file 16 3` checks all
1,656,360 three-bit patterns over a 16-byte datum (27 sealed bytes): 373,248
repaired to the datum, 1,192,488 refused, 90,624 wrong (5.47%). A random
50,000-sample run over the same file gives 5.478%, so sampling does not flatter
the code here.

The SHA-256 record turns every `wrong` into `MISMATCH`. The ledger keeps the
zero honest even where the code alone does not. This is the strongest measured
reason for the sidecar record.

One flip in each of three blocks is repaired in all three blocks. The blocks
are independent.

## Worst case, not a sample

`tools/adversary.py` searches every pattern of a given weight, so its numbers
are a floor, not an estimate. `block` looks at one 72-bit block with the raw
decoder, where no length guard is in the way. `file BYTES [w]` looks at a whole
sealed file with the public decoder.

The exact result: one block repairs every one-bit error, and it detects every
two-bit error, so the code needs distance 3 at least. It cannot detect every
three-bit error, and a check of all 45,304 wrong cases shows each one is one
bit away from a codeword. That needs two codewords four bits apart. So the
minimum distance of the block is exactly 4.

The code is then a distance-4 code. It corrects one error and detects two.
It does not promise to detect three errors, and it does not. A three-bit
pattern can look like a one-bit error to the decoder, so the decoder flips
the wrong bit and says "corrected". The table above counts those cases.

`file` prints the first wrong patterns for a reader to check by hand. Example:
bits `(0, 7, 8)` all fall in block 0, the block that holds the length word. The
decoder corrects one bit and returns a length of 0 instead of 16.

What this changes: the numbers are worse than the earlier table said, and the
reason is clear. At three errors the code is already past its design point.
The SHA-256 record is not a nicety; it is the only thing that keeps the zero
at that rate. The measured file rate is 5.47% of three-bit patterns, not 0.03%.

## The price of zero

The code costs 1 byte per 8 data bytes (about 11%). What does that buy?
`tools/price_of_zero.py` uses the measured pattern counts and prices it.

One 72-bit block (8 data bytes + 1 parity byte):

| Bit error rate p | Exact (repaired) | Refused (detected) | Wrong (silent) |
| --- | --- | --- | --- |
| 1e-4 | 0.999975 | 2.5e-5 | 4.5e-8 |
| 1e-5 | 0.99928 | 7.2e-4 | 4.5e-11 |

`Wrong` is the silent miscorrection rate per block. At `p = 1e-4` it is
4.5e-8 per block. The refusal rate is 0.993, so almost every damaged
block is caught, not repaired.

For a file of more than a few blocks the file-level wrong rate is
essentially zero, because a silent error requires every block to survive
with no refused block. The SHA-256 record is still the last word, but the
code's own refusal does most of the work at file scale.

Compared with a 3x repetition code (overhead 200%, wrong rate ~3 p^2):

| p | This code (wrong/block) | Repetition (wrong) | Winner |
| --- | --- | --- | --- |
| 1e-2 | 2.3e-2 | 3.0e-4 | repetition |
| 1e-3 | 4.2e-5 | 3.0e-6 | repetition |
| 1e-4 | 4.5e-8 | 3.0e-8 | repetition |
| 1e-5 | 4.5e-11 | 3.0e-10 | this code |

The crossover is at `p = 3 / 45304 ≈ 6.6e-5`. Below it, the cubic term
(45304 p^3) beats the quadratic one (3 p^2), despite 18x less redundancy.
Above it, the cheaper code is the better code.

`target EPS` solves for the bit error rate that keeps the per-block wrong
rate at or below EPS. For EPS = 1e-9 the answer is `p ≈ 2.8e-5`. That is
the channel quality the code can tolerate for that target. It says nothing
about whether the channel is that clean.

`selftest` checks the small-p approximation, the block-count scaling and
the solver round trip.

## Sidecar, not self-hash

The ledger keeps its datum in a sidecar file. Could it live inside the sealed
file instead? `tools/selfhash_demo.py` tries the obvious in-band form -
append SHA-256 of the sealed bytes - and shows why it is the wrong choice.

A single-bit flip in the sealed bytes is repaired by the code, so the
decoded datum comes back and the sidecar says `ZERO`. The in-band hash is
over the sealed bytes, which did change, so it refuses the repair. The
in-band form fights the code instead of helping it.

The datum must be over the decoded data, not the sealed bytes, so that a
repair counts as zero. That is why it is a sidecar. An in-band datum also
has a circularity problem: a hash of the whole file including the hash
field has no fixed point, and the excluded region's boundary is itself bytes
in the file.

The sidecar is also a separate channel. Truncate the sealed file and the
in-band hash field is gone, while the sidecar still holds the datum and the
block count.

`selftest` checks every single-bit flip, hash-field flips, truncation, a
wrong block count and a 3-bit miscorrection.

## The audit chain

A hash chain is the ledger rule applied to a sequence. Each entry's hash
includes the previous entry's hash, so the previous hash is the datum for
the next entry. Change one entry and every hash after it fails.

`tools/audit_chain.py` builds, verifies and tampers with such a chain.
`verify` reports the first broken link, if any.

There is no separate datum file. The chain carries its own history, and
the head hash is the only value you need to remember to check the whole
thing. That is the same idea as the sidecar, one link at a time.

`selftest` checks a clean chain, a tampered entry, a tampered hash, an
empty chain, and a build/verify/tamper round trip on a file.

## Cost of a false accept

A false accept returns wrong bytes and says nothing. A false refuse
returns nothing and says so. The two errors do not cost the same.

`tools/cost_of_error.py` compares the expected cost per file, with and
without the ledger, for a given cost of a wrong answer and a cost of a
retry.

Without the ledger, a miscorrection is a false accept: the wrong bytes are
used. With the ledger, the SHA-256 record turns it into a refused block,
which costs one retry. When a wrong answer costs more than a retry, the
ledger is the cheaper mistake. It makes every accept exact, at the price
of refusing the rare wrong one.

At file scale the refused rate dominates, so the ledger's value is small
in expected-cost terms. Its real value is categorical: it removes the
"silent" from "silent error". A wrong answer that is caught is a refused
answer, and a refused answer cannot be shipped.

`selftest` checks that file rates sum to 1, that the ledger never costs
more than code alone, and that it is neutral when both errors cost the
same.

## One datum, several bindings

The bindings are supposed to agree. `tools/one_datum.py` seals one datum
with Python and decodes it with Python, JavaScript and WASM, then compares.
On this machine all three return the datum unchanged.

Go is not installed here, so it is not run. Its coverage is
`bindings/go/vectors_test.go`, which checks the same vectors. The C
binding is the shared library that Python calls, so it is exercised by
the Python run.

The point of the check is not speed. It is that the zero is defined by the
datum, not by the implementation. If two bindings disagree on one file,
one of them is wrong, and the datum is the judge.

`selftest` checks round trips for 11-byte, 1-byte and empty data.

## Correct and keep, or detect and discard

When a block is damaged there are two honest choices: correct it and keep
it (risking a miscorrection) or throw it away (losing those bytes).
`tools/keep_or_discard.py` compares three strategies on the same file.

- `A` correct and keep, with the ledger. Every non-exact block is refused,
  which aborts the whole file. The loss is all or nothing.
- `B` correct and keep, code only. Miscorrected blocks leak through as wrong
  bytes; refused blocks abort the file.
- `C` detect and discard. No correction and no miscorrection: each non-exact
  block loses its 8 bytes, but the rest of the file survives.

`A` is safest when the whole file must be right. `C` is safest when partial
loss is acceptable and a whole-file failure is not. `B` is `A` without the
ledger, and it is the worst of the three for anything you would ship.

`selftest` checks zero loss at p = 0, that discard beats whole-file abort
at high p, and that losses stay within the file size.

## The formula on a real file

The formula is for one block. A file has many blocks, and a refused block
aborts the whole file. `tools/file_flip_curve.py` checks the formula against
a file by flipping bits at a given rate, many times, and counting how often
the file still decodes to the exact datum.

At `p = 1e-4` on a 256-byte file (32 blocks), 300 trials gave an observed
exact rate of 1.000 against a formula prediction of 0.9992. The sample is
small; the tool prints both numbers so the gap is visible.

`selftest` checks zero p gives exact every time, high p produces non-exact
trials, and the formula is consistent at p = 0.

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

## The contract, measured on a real module

The checker ledger used the compiled code as the datum. That is strict: a
moved comment fails. The contract ledger uses the program's output as the
datum: a fixed set of watched inputs and the bytes the program returns for
them. That is the datum most tests and evaluations really hold.

`tools/contract_ledger.py` flips one bit in a small module (`classify(n, k)`)
and runs three checkers on each mutant.

- `B1` runs. A pass means "it did not crash on the watched inputs".
- `B2` contract. A pass means "the watched outputs equal the datum".
- `B3` code datum. A pass means "the program is the same", line numbers
  ignored. This is the rule from `checker_ledger.py`, kept for comparison.

The tool also runs every mutant on a wider grid of 28 inputs. The grid is a
measuring stick, not part of any checker.

`run` with 800 mutants (one bit each, seed 1): 594 do not compile, 206 run.

| Checker | Passes | Same grid output | Hidden |
| --- | --- | --- | --- |
| `B1` runs | 58 | 19 | 39 |
| `B2` contract | 19 | 19 | 0 |
| `B3` code datum | 4 | 4 | 0 |

`Hidden` is the false pass: the checker says yes, but the mutant disagrees
with the datum on at least one grid input. `B1` has 39 of them. `B2` has 0
in this sample, because a one-bit flip in this module rarely changes an
unwatched input. The self-test shows that it can: a change only at `n == 6`
keeps the watched outputs equal and moves the grid output. So `B2` is exact
for the watched inputs and blind outside them. The watched input set is part
of the datum.

The contract watches 4 of 28 grid inputs. That leaves 86% of the grid
unmeasured. Even the 28-input grid is a proxy, not a proof: two programs can
agree on all of it and differ on an input it does not hold.

Two costs come with an output datum. It must run the program, so it needs
a sandbox or at least a time limit; the runner here has a one-second alarm
per mutant and nothing else. And it is coarser than a code datum: `B2` has
19 passes where `B3` has 4. The extra passes are programs that agree on the
watched inputs and differ in code. Whether that is a flaw depends on what
zero should mean.

`selftest` proves the fixed cases: the original passes all three; a change
inside the watched range is refused by the contract; a change only at
`n == 6` keeps the watched output and moves the grid; a comment passes the
contract and passes `B3` (which is line-blind by rule, so a moved comment
is the same program); broken syntax, a crash and an endless loop all fail.

This is the same rule once more. A failed run is an exact negative. A
passed run is exact only for the inputs the contract watched. For "the
answer is right" there is no watched set that covers every input, so the
pass stays a `rhyme`.
