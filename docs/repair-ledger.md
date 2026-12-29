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

## The datum cannot come from the data

A datum that is computed from the bytes it protects can never disagree with
them. `tools/derived_datum.py` shows three cases on a 3-bit miscorrection of
a 16-byte datum:

- `D1` derives the datum from the decoded bytes. It says `ZERO` on the wrong
  bytes, because the datum was made from them.
- `D2` stores the datum in a sidecar at seal time. It says `MISMATCH` on the
  same bytes.
- `D3` stores a weak checksum (sum of bytes mod 256) with the data. Two
  different messages, `pay 10 to bob` and `pay 01 to bob`, both checksum to
  33, so the check passes on wrong data. The SHA-256 values differ.

`selftest` checks that D1 accepts, D2 refuses, and D3 collides on two
different messages.

This is the negative form of the rule: the datum must stand outside the data
and be recorded before damage. If it is a function of the received data, it
is a tautology, not a check.

## The datum needs a second channel

The sidecar helps only if one fault cannot reach both the data and the datum.
`tools/two_channel.py` models a 16-byte datum as 27 sealed bytes plus a
64-character datum.

- Independent fault in the file: all 216 single-bit flips are repaired to the
  datum. False accepts: 0.
- Independent fault in the datum: all 64 one-character flips give `MISMATCH`
  or `REFUSED`. False accepts: 0. A bad datum fails closed.
- Shared replacement: one event writes a new sealed file and its matching
  datum. `verify` says `ZERO` on bytes that are not the original. That is a
  false accept by construction.

`selftest` checks all three. The separation of channels is a deployment
choice, like the location of the datum. What matters is that the datum is
not on the same failure line as the data it protects.

## More than one copy of the datum

One sidecar can be lost. `tools/redundant_datum.py` shows what a majority
vote over copies buys:

| Copies | Bytes (hex) | Tolerated bad copies | Outvoted with |
| --- | --- | --- | --- |
| 1 | 64 | 0 | 1 |
| 3 | 192 | 1 | 2 |
| 5 | 320 | 2 | 3 |

Three copies with one bad copy still say `ZERO` on the good file. With two
bad copies of three, the majority becomes the wrong datum; if the file is
also replaced, `verify` says `ZERO` on wrong bytes. Two copies can tie, and a
tie refuses. Invalid copy text is ignored, not counted.

`selftest` checks all of these. More copies buy tolerance, but a majority of
bad copies is still bad. The copies must also sit in different failure
domains, as in the section above.

## Partial repair: keep the good blocks

A whole-file check is all or nothing. `tools/partial_repair.py` repairs a
32-byte datum (four 9-byte blocks) block by block:

| Block | Damage | Code only | With per-block datum | Kept |
| --- | --- | --- | --- | --- |
| 0 | 1 bit | repaired | repaired | yes |
| 1 | 2 bits | refused | refused | no |
| 2 | 3 bits at (0, 1, 2) | repaired | wrong | no |
| 3 | none | exact | exact | yes |

The code-only column calls block 2 `repaired`. It cannot tell a wrong
correction from a good one. The per-block datum marks it `wrong` and drops
it. Three of the four blocks are kept; the lost block is marked `??`.

`selftest` checks the four cases and that the datum separates wrong from
repaired. Partial recovery is only as honest as the per-block datum. Without
one, a wrong block passes as repaired.

## Where the dangerous bits are

`tools/position_heatmap.py` searches all 59,640 three-bit patterns in one
72-bit block. 45,304 are silent miscorrections. Counting every bit in every
wrong pattern gives 135,912 appearances (3 x 45,304):

| Part | Bits | Appearances | Share | Mean per bit |
| --- | --- | --- | --- | --- |
| Data | 0..63 | 129,024 | 94.9% | 2,016 |
| Parity | 64..71 | 6,888 | 5.1% | 861 |

The most dangerous data bits appear 2,037 times; the least dangerous parity
bits appear 693 times. The first wrong pattern is `(0, 1, 2)`. No single
position is safe or always wrong: the pattern matters.

`selftest` checks that all 72 one-bit flips repair, that the wrong count is
45,304, and that the per-bit counts sum to 3 x wrong. This is the same block
search as `adversary.py`, shown by position instead of by weight.

## Comparing codes on the same footing

`tools/code_compare.py` puts three codes on one table for one block of 8
data bytes:

| Code | Overhead | Silent-error rate per block |
| --- | --- | --- |
| No code | 0% | `1 - (1-p)^64` |
| This code (SECDED) | 12.5% (1 parity byte per 8 data bytes) | measured, about `45304 p^3` |
| 3x repetition | 200% | `3p^2(1-p) + p^3` |

| p | No code | SECDED | 3x repetition | Winner |
| --- | --- | --- | --- | --- |
| 1e-3 | 0.062 | 4.23e-5 | 3e-6 | repetition |
| 1e-4 | 6.38e-3 | 4.5e-8 | 3e-8 | repetition |
| 6.6e-5 | 4.22e-3 | 1.3e-8 | 1.31e-8 | SECDED |
| 1e-5 | 6.4e-4 | 4.53e-11 | 3e-10 | SECDED |
| 1e-6 | 6.4e-5 | 4.53e-14 | 3e-12 | SECDED |

The crossover is near `3 / 45304` (6.6e-5). Below it the cubic SECDED term
beats the quadratic repetition term with 16x less redundancy. Above it the
cheaper code is the better code. SECDED uses the measured counts; weights 7+
are omitted, so treat high `p` rows as approximate.

`selftest` checks the small-p limits, the ordering at 1e-6 and 1e-3, and the
overhead ordering.

## Repair count and trust decay

Without a datum, a decoded block only says "I did not refuse". Every decoded
block carries the same chance of a silent miscorrection, so the chance a
file is wrong grows with its block count. `tools/repair_count.py` at p = 1e-3,
where one decoded block is wrong with probability 4.24e-5:

| Blocks | Code only: file wrong | With datum: accepted wrong |
| --- | --- | --- |
| 1 | 4.24e-5 | 0 |
| 8 | 3.39e-4 | 0 |
| 64 | 2.71e-3 | 0 |
| 512 | 2.15e-2 | 0 |

With a stored datum every accepted file is exact, so trust does not decay
with the count. The datum resets trust at each file, not at each repair.

`selftest` checks zero decay at p = 0, growth with block count, and zero
accepted wrong with the datum.

## A policy for a corpus: pack size

A corpus of many small files needs one sidecar datum per file, or one datum
for a pack of files. `tools/corpus_policy.py` adds the two costs:

> cost per file = 64 / K + file_bytes x (1 - pe^(K x blocks))

where `K` is the pack size and `pe` is the measured per-block exact rate. On
1,000 files of 64 bytes (9 blocks each) at p = 1e-4:

| Pack K | Datum bytes/file | Re-sent bytes/file | Total bytes/file |
| --- | --- | --- | --- |
| 1 | 64 | 0.01465 | 64.01 |
| 8 | 8 | 0.1171 | 8.117 |
| 64 | 1 | 0.931 | 1.931 |
| 67 | 0.9552 | 0.9743 | 1.93 (best) |
| 1000 | 0.064 | 13.1 | 13.16 |

At p = 0 the largest pack is cheapest (sidecar bytes only). At p = 1e-4 the
best pack is K = 67: 1.93 bytes per file, against 64.01 for one sidecar per
file and 13.16 for one sidecar for all. Small K pays more sidecar bytes;
large K pays a larger re-send when one block refuses.

`selftest` checks the p = 0 case, an interior optimum at p > 0, and that a
higher p gives a smaller best pack.

## Can one system divide into two and keep its identity?

USRT-REAL-724 asks a question that is not about bytes: can one system divide
into two while both successors preserve its identity? The answer splits into
exact, definition and rhyme, as in the rest of this document.

**Exact.** Strict identity is transitive. If A is the same as B, and B is
the same as C, then A is the same as C. It is also single-valued: if B and C
are different, one system cannot be strictly identical to both. A copy is
not a move: if the original stays and a copy appears, both exist. If the
original ends and two successors exist, the original has two successors,
not one.

**What must be defined.** "Identity" needs four things before it can be
tested:

- the boundary of the system, its inside and its outside;
- the part list: component IDs, contents, or hashes;
- the relationship list: which parts connect, contain, or depend on others;
- a stored record (a datum) made before the split.

Without these, "preserved identity" is a word, not a test.

**Shared components.** If the two successors share parts, those parts do not
form a partition. A partition needs disjoint subsets whose union is the
whole system. Overlapping subsets make a cover: every part is in at least
one subset, and subsets may overlap. A continuity claim over shared parts is
a cover claim, not a partition claim. The two successors are neither
disjoint nor identical.

**The numbers.** The note gives interactive averages (A: 80% material, 70%
organization, quoted as 83%; B: 40% and 60%, quoted as 67%). The numbers do
not state what is measured, what weights are used, or how to repeat them.
They are a rhyme, not a measurement. A number needs a unit, a procedure, and
a stored datum to be exact.

**The datum test.** Before the split, store a sidecar that contains:

1. the component list;
2. the relationship list;
3. the behaviour of the system on a fixed test set;
4. a SHA-256 hash over items 1 to 3.

After the split, run the same test set on each successor and compare. A
successor that matches is `exact` for the recorded list and behaviour. A
successor that differs is not the same under that record. Both successors can
pass the same datum, because a record can be copied. That makes each one
equal to the record; it does not make them equal to each other unless the
record is complete. This is the shape of `one_datum.py`: one datum, several
bindings. A split is one datum and two copies.

**Merging.** The proposed USRT-REAL-725 turns the question around: can two
systems merge and keep an identity? The same rule applies. A merge needs a
datum made before the merge, over both inputs. Without it, "the merged
system is both" is a rhyme. With it, the result is exact only for the
recorded properties.

| Claim | Label | Reason |
| --- | --- | --- |
| Strict identity holds for both successors | cannot hold | identity is transitive and single-valued |
| Both successors match the stored part and behaviour record | `exact` for that record | the datum was made before the split |
| Shared parts make a partition of the original | no | overlapping subsets make a cover, not a partition |
| "83% / 67% continuity" | `rhyme` | no unit, method, or stored datum |

`tools/branching_identity.py` runs this test on a small system of six
components (`a` to `f`). The record is 860 bytes (components, relations,
behaviour on three fixed inputs), sealed with 64rawlen to 981 bytes, with its
SHA-256 datum stored:

- two full copies both verify `ZERO` against the pre-split record;
- an overlap split (`a b c d` and `c d e f`) has the whole as union and `c, d`
as shared parts: cover, not partition. Both fail the full-system datum
(`MISMATCH`);
- one changed component gives `MISMATCH`;
- one bit flip in the sealed record is repaired to `ZERO`; three bits at
`(0, 1, 2)` give `MISMATCH`, never `ZERO`;
- with equal weights, the note's pairs give means of 75% and 50%, not 83%
and 67%. No weights are stated, so the quoted numbers are a rhyme.

`selftest` checks all of these. The record is `exact` only for what it
stores. "Identity" beyond that record stays a rhyme.

A split does not stretch identity. It copies a record. Both copies can match
the record. The record is the decision, and it must exist before the split.

## Can two systems merge and keep an identity?

The proposed USRT-REAL-725 turns the question around: can two systems merge
while each keeps its identity? `tools/merge_identity.py` applies the same
record test to four cases. It reuses the six-component system from
`branching_identity.py` and merges by union: parts with the same name must
have the same bytes; a different value is a conflict.

| Case | Inputs | Result | Against an input datum |
| --- | --- | --- | --- |
| split, then re-merge | `a b c d` and `c d e f` | union `a..f`, no conflict | `ZERO` against the pre-split record |
| name conflict | `b` is `bravo` in one, `BRAVO` in the other | refused: conflict `b` | silent B-wins merge: `MISMATCH` against both |
| union of two systems | `a..f` and `g` | union `a..g` | `MISMATCH` against both; needs a new datum |
| merge of identical copies | `a..f` and `a..f` | same record | `ZERO` against both (idempotent) |

Merging the two halves of a split recovers the original only when three
things hold: the halves cover every part, shared parts agree, and the
pre-split record is kept. The merged record then equals the original record,
so the pre-split datum says `ZERO`.

A merge of two different systems is a new system. It matches neither input
record, so it needs its own datum, made after the merge and before damage.
"Strictly identical to both inputs" is impossible: strict identity is
transitive, so that would make the inputs identical to each other.

`selftest` checks all four cases, the conflict list, and that the silent
overwrite matches neither input. A merge is `exact` only for a record stored
before the damage; the word "identity" beyond the record stays a rhyme.

## Does a chain of splits and merges keep one identity?

The assumed USRT-REAL-726 continues the split question (REAL-724) and the
merge question (REAL-725) into a lineage: repeated splits and merges, with a
record at each node. `tools/lineage_identity.py` reuses the six-component
system and tests three cases.

**A partition still loses data.** Split the system into disjoint parts
`a b c` and `d e f`. The union is the whole and the parts do not overlap: this
is a partition, not a cover. The re-merge still loses the relation `c-d`,
because that relation crosses the split boundary. The merged record has 5
of 6 relations and gives `MISMATCH` against the pre-split datum. Only the
stored ancestor record can restore the crossing relation; with it, the
re-merge gives `ZERO`.

**A shared part diverges.** Start from the cover split `a b c d` and
`c d e f`, and change `c` in branch A (`charlie-2`) while branch B keeps
`charlie`.

| Merge rule | Result | Against a stored datum |
| --- | --- | --- |
| union, same name must agree | refused: conflict `c` | none |
| three-way with the ancestor | take A (`A changed, take A`) | `MISMATCH` against the pre-split record: the system changed, so it needs a new datum |
| silent B-wins, no ancestor | `c` is `charlie` again | `ZERO` against the pre-split record: A's change is lost; `MISMATCH` against A's record |
| both sides change `c` | refused: conflict `c` | none |

Without the stored ancestor record, a merge cannot say which side changed
the shared part. The ancestor turns a conflict into a decision or a refusal.

**The lineage record.** Each node stores an id, a kind, its parent datums,
its record, and the SHA-256 of its record. A tree of four nodes (root, two
split children, one merge) is 3635 bytes, sealed with 64rawlen to 4104 bytes.
The merge node recovers the root record (same datum). Verification checks
each record hash and each parent link:

- a changed record at node N1 gives `record hash mismatch at N1`;
- a changed record with its datum updated leaves
  `missing parent datum at N3`, so the child points to a datum that no
  longer exists;
- one bit flip in the sealed lineage is repaired, and the datum matches.

| Claim | Label | Reason |
| --- | --- | --- |
| A partition split keeps all of the original | no | a relation that crosses the split is lost; the ancestor restores it |
| A merged branch is the same as the original | `exact` only for a matching record | a one-sided change gives `MISMATCH` and needs a new datum |
| A silent overwrite merged the branches | no | it matches the old datum only by losing the change |
| Every node in the lineage has its stored record | `exact` for that datum | record hash and parent link both verify |

`selftest` checks all three cases. Each node is `exact` for its own datum.
The lineage is a decision tree of records, and identity beyond them stays a
rhyme.

## Who decides when both branches change the same part?

The assumed USRT-REAL-727 continues the lineage question (REAL-726). In that
case a shared part changed in one branch, and the stored ancestor could say
which side changed. Here both branches change `c`: A has `charlie-2`, B has
`charlie-3`.

**The tie.** No record can choose between them. A union merge refuses the
conflict `c`. A three-way merge with the stored ancestor also refuses it. A
merge with no choice given leaves `c` unresolved. The tie is a decision from
outside the record.

**The resolve node.** A person picks a value. `tools/resolve_identity.py`
stores the decision as a node in the lineage. The node holds the two parent
datums (A and B), the chosen bytes, the basis (which side the bytes came
from, or `new`), and the record of the merged system after the choice.

| Pick | `c` | Basis | Resolve datum |
| --- | --- | --- | --- |
| from A | `charlie-2` | `A` | `10ff2ead…` |
| from B | `charlie-3` | `B` | `db98cfe7…` |
| a new value | `charlie-4` | `new` | `9ccb665e…` |

Each pick is allowed. Each gives one record that verifies `ZERO` against its
own datum, and `MISMATCH` against the root, A, and B records. The record is
`exact` for the chosen bytes. The choice itself is a decision, not a
derivation: the record says what was chosen, not that the choice was right.

**The anchor.** A lineage of four nodes (root, A, B, resolve) is 3879 bytes,
sealed with 64rawlen to 4374 bytes, with its datum stored outside.

- The clean tree gives no problems.
- A changed record at the resolve node gives `record hash mismatch at R`.
- A changed record with its datum, choice, and basis all updated to
  `charlie-2` / `A` passes the node check and the parent links. Only the
  outside lineage datum catches it: the sealed lineage no longer matches the
  stored datum `030248ee…`.

| Claim | Label | Reason |
| --- | --- | --- |
| A merge rule picks the right value for a tie | no | both merge rules refuse; a person decides |
| The resolve node equals either parent | no | `MISMATCH` against the root, A, and B records |
| The chosen bytes match the resolve record | `exact` | the record was made after the choice |
| The choice was correct | `rhyme` | the record stores `what`, not `why` |
| A quiet edit of the decision is caught | `exact` for the stored outside datum | the node check alone can be satisfied; the outside datum cannot |

`selftest` checks the tie, the three picks, the node check, the substitution,
and the 1-bit repair of the sealed lineage. A tie is a decision. The datum
makes the decision exact. It cannot make it right.

## Can a person change their mind after a decision?

The assumed USRT-REAL-728 continues the resolve node (REAL-727). In that
case a tie on `c` is decided by a person, and the record holds the chosen
bytes. Here a person changes their mind:

- `R1` chooses B (`charlie-3`). Datum `db98cfe7…`.
- `R2` chooses A (`charlie-2`). It supersedes `R1` and points at `R1`'s datum
  as a parent. Datum `10ff2ead…`.
- `RV` revokes the decision: it chooses the stored ancestor value (`charlie`).
  Its record is the root record again (`ae1cf7e7…`).

**The record forgets the path.** A direct pick of A against `[A, B]` gives the
same record as `R2` (`10ff2ead…`). The record says the current value. It does
not say how many decisions came before it. The lineage keeps every decision,
because each new node points at the old datum.

**The lineage.** Six nodes (root, A, B, R1, R2, RV) are 6521 bytes, sealed
with 64rawlen to 7353 bytes, with datum `d0d68771…` outside.

- The clean tree gives no problems.
- Drop `R1` from the tree: `missing parent datum at R2`. The old decision
  cannot be removed while `R2` points at it.
- A quiet edit of `R1` to a new value, with its datum updated: the node
  check passes, and `R2`'s parent link is dangling. Move the link as well:
  the node check and the parent links pass, and only the outside lineage
  datum catches the edit.
- An older lineage (root, A, B, R1 only) still verifies and has its own
  datum `20ecdcd7…`. An older tree stays valid. The outside datum is the
  name of the current one.

**A revoke with no chosen value.** The revoke node names a value. If it
names none, there is no merged record: the conflict on `c` is still there,
and both merge rules refuse it again. The branches did not change; only the
record did.

| Claim | Label | Reason |
| --- | --- | --- |
| `R2` equals either parent record | no | `MISMATCH` against the root, A, and B records |
| `R2` has the same record as a direct pick of A | `exact` | same bytes, same datum; the path is lost |
| The lineage remembers the first decision | `exact` for the stored tree | drop `R1` and `R2`'s parent link dangles |
| A revoke erases the decision | no | the old node stays; the revoke is a pick of the ancestor value |
| A quiet edit of `R1` is caught | `exact` for the stored outside datum | the link must move too; the datum still catches it |
| An older lineage is invalid | no | it verifies; only the outside datum names the current one |

`selftest` checks the chain, the direct pick, the dropped node, the older
tree, the quiet edit, and the revoke with no value. A decision can be
changed. Each change is one more exact node, and the datum of the lineage
is the anchor for the whole history.

## Do two different histories give the same record?

The assumed USRT-REAL-729 continues the changed decision (REAL-728). In that
case a direct pick of A and the pick after a first decision (R1 picks B, then
R2 picks A) gave the same record. Here that fact is the question: does the
record say which history made it?

- Short history: one decision, pick A (`charlie-2`). Four nodes (root, A, B,
  D). 3879 bytes, sealed to 4374 bytes, datum `c9f3402c…`.
- Long history: two decisions, pick B (`charlie-3`), then pick A. Five nodes
  (root, A, B, R1, R2). 5198 bytes, sealed to 5859 bytes, datum
  `26d38e75…`.

**The record.** Both histories end in one record: `10ff2ead…`. A record
anchor accepts both. The record datum names the state. It does not name the
path that reached the state. (R1 alone ends at `db98cfe7…`, the direct B
pick.)

**The lineage.** Each history has its own lineage datum, and a lineage
anchor accepts only one. Drop `R1` from the long tree: `R2`'s parent link is
missing. Then set `R2`'s parents back to `[A, B]` and drop its `supersedes`
field: the rewritten node equals `D`, the rewritten tree equals the short
history, and the node check passes. The record datum still matches
`10ff2ead…`. Only the outside lineage datum catches the loss: the stored
long datum `26d38e75…` no longer matches.

**The node datum.** `D` and `R2` have the same datum `10ff2ead…`, because a
node datum is the hash of its record. But the nodes differ: `D` has parents
`[A, B]`; `R2` has parents `[R1, A, B]` and a `supersedes` field. The datum
names a record, not a place in the tree.

| Claim | Label | Reason |
| --- | --- | --- |
| Two histories ended in one record | `exact` | same record, same datum `10ff2ead…` |
| The record says which history made it | no | a record anchor accepts both |
| The lineage remembers the path | `exact` for the stored tree | drop `R1` and the link is missing; rewrite the node and only the outside datum catches it |
| A node datum names a place in the tree | no | `D` and `R2` share a datum with different parents |
| A rewritten history is caught | `exact` for the stored outside lineage datum | the node check and the record datum accept it |

`selftest` checks both histories, both anchors, the dropped node, the
rewrite, the shared node datum, and the 1-bit repair of the sealed long
lineage. A record datum names the state. A lineage datum names the path. Two
histories can share one record and never share one lineage.

## What happens when two people decide the same tie?

The assumed USRT-REAL-730 continues the history question (REAL-729). In
REAL-727 one person decides the tie on `c`. Here two people decide it at the
same time:

- `RA` picks A (`charlie-2`), parents `[A, B]`, datum `10ff2ead…`.
- `RB` picks B (`charlie-3`), parents `[A, B]`, datum `db98cfe7…`.

**Two heads.** Both resolve nodes are leaves of the tree, and both verify.
The tree cannot say which leaf is current. A union merge and a three-way
merge with the root ancestor both refuse the conflict `c`. No merge rule
picks one of the two decisions.

**The head pointer.** The sealed tree stores one head datum next to the
nodes. A head check needs the head to be in the tree and to be a leaf:

- a tree with no head gives `head datum not in the tree`;
- a head that names the root gives `head is not a leaf`;
- with head `RA`, the tree gives no problem. Five nodes are 5125 bytes,
  sealed to 5778 bytes, datum `8c85e103…`. The record at the head is
  `10ff2ead…`.
- Change the head to `RB`: the tree check still passes, and the record at
  the head is `db98cfe7…`. Only the outside datum of the sealed tree catches
  the change.

**The join.** A new decision node `J` has both decisions as parents,
`[RA, RB, A, B]`, and picks a new value `charlie-4` (`9ccb665e…`). The tree
has one leaf again. `RA` and `RB` stay in the tree as parents of `J`. Six
nodes are 6431 bytes, sealed to 7245 bytes, datum `fa77a984…`. A 1-bit flip
in the sealed tree is repaired.

| Claim | Label | Reason |
| --- | --- | --- |
| Both decisions are valid records | `exact` | each verifies against its own datum |
| The tree picks the current decision | no | two leaves, both verify |
| A merge rule picks one decision | no | union and three-way both refuse `c` |
| The head is the current record | `exact` for the stored head datum | the head must be a leaf; the outside datum anchors it |
| Change the head and the tree stays valid | `exact` for the stored outside datum | the head check passes; the datum does not match |
| A join keeps both decisions | `exact` | `RA` and `RB` are parents of `J`; one leaf remains |

`selftest` checks the two leaves, both refusals, the head cases, the head
change, the join node, and the 1-bit repair of both sealed trees. Two people
can decide the same tie. The tree holds both decisions. A head pointer names
the current one, and the outside datum makes that name exact.

## What does one decision cost?

The assumed USRT-REAL-731 continues the fork question (REAL-730). A decision
names a record with a 32-byte datum, but it also adds a node to the tree, and
the tree is what the code must carry and repair. The tool measures the same
tie at three stages:

| Tree | Nodes | Raw bytes | Sealed bytes | 9-byte blocks | Survive at e=1e-4 | Survive at e=1e-3 |
| --- | --- | --- | --- | --- | --- | --- |
| tie (one decision) | 4 | 3880 | 4374 | 486 | 0.9877 | 0.3051 |
| fork (two decisions) | 5 | 5051 | 5697 | 633 | 0.9840 | 0.2130 |
| join (three decisions) | 6 | 6357 | 7164 | 796 | 0.9800 | 0.1431 |

One decision costs about 1171 raw bytes, 1323 sealed bytes and 147 blocks.
The join decision costs about 1306 raw bytes, 1467 sealed bytes and 163
blocks. The record datum stays 64 hex characters.

**The survival estimate is a model.** The measured part is the size and the
block count. Each 9-byte block holds 8 data bytes and corrects one bit. If
each bit is flipped with probability `e`, the chance that a block survives is
`(1-e)^72 + 72e(1-e)^71`, and the chance for the whole tree is that number to
the power of the block count. The model assumes independent flips and one
corrected bit per block. It says that a longer tree has more blocks, so it
has a lower chance to survive a fixed error rate.

**Checked by the code.** A 1-bit flip in the fork tree is repaired, at byte 0
and at byte 904. Two flips in one block are not repaired: the decoder reports
`uncorrectable at output byte 0`.

| Claim | Label | Reason |
| --- | --- | --- |
| One decision adds about 1.2 KB and 147 blocks | `exact` | the sizes of two sealed trees |
| The record datum stays 32 bytes | `exact` | `sha` of the tree is 64 hex chars |
| A longer tree has more blocks | `exact` | 486, 633, 796 |
| The chance to survive falls as the tree grows | `rhyme` | a model, not a channel measurement |
| Two flips in one block are not repaired | `exact` | the decoder says `uncorrectable` |

A decision is cheap to name and not cheap to carry. The datum does not grow.
The tree does, and each added block is one more place where a second flip can
end the repair. The price of a decision is in the tree, not in the name.

## Who made the decision?

The assumed USRT-REAL-732 continues the cost question (REAL-731). A resolve
node stores a choice, a basis and its parents. It does not store a person.
This question adds one field and asks what that field can prove.

**No actor.** Let alice and bob each pick A against `[A, B]`. Their nodes have
the same bytes and the same datum `10ff2ead…`. The tree cannot tell them
apart. A record that does not name a person does not tell you who wrote it.

**With an actor.** The record gains a field `by`. Alice's decision is
`a6b57227…` and bob's pick of B is `32bb23d1…`. The datums split, and each
node still verifies. The four-node tree is 3906 bytes, sealed to 4410 bytes,
datum `9e5271f8…`.

Rename alice to bob and update the datum. The node check passes, because the
record and its datum agree and the parent links still point at records in the
tree. The allow list `{alice}` refuses it with `not allowed to decide: bob`.
The sealed tree datum no longer equals the stored outside datum.

**The limit.** A hash shows that a stored record did not change after
sealing. It does not show that the person named in it made it. An allow list
checks the name in the record, not the hand that wrote the record. A forger
who writes `by = alice` passes the rule; only the outside datum catches the
changed record. Bob's own tree verifies with no problem (4401 sealed bytes,
datum `e3e955b3…`) while the rule refuses it. The rule is a separate check,
not part of the tree.

| Claim | Label | Reason |
| --- | --- | --- |
| The record can name the person | `exact` | the `by` field is in the record and in its datum |
| The datum shows the record did not change | `exact` | a change gives a new datum, and the outside datum disagrees |
| The tree can tell alice's hand from bob's | no | both give the same node and datum without the field |
| Alice is allowed to decide | `rhyme` | a rule on the name, not a proof of the hand |
| Bob's decision verifies | `exact` | the tree is valid; the rule refuses it separately |
| Alice made the decision | no | that needs a signature, and this repository holds no keys |

A record can name the person who decided. A hash shows the record did not
change; it does not show who made it. An allow list checks the name in the
record, not the hand that wrote it. Proof of who decided needs a signature,
and this repository holds no keys.

## Can the tree prove the order of decisions?

The assumed USRT-REAL-733 follows the actor question (REAL-732). A tree
records who a node points at, not when. Two decisions that do not point at
each other have no order in the tree. This question adds a thin chain of
steps and asks what each structure can keep.

**The tree keeps the parents, not the order.** A verified tree of five nodes
is 5051 bytes, sealed to 5697 bytes, datum `b55ed3db…`. Reverse the node
list: every node still verifies, and the sealed datum changes to
`4594f058…`. The datum depends on list order, so a change of order looks
like a change of tree. The tree does not say which order is true.

**A chain keeps the order.** Each step stores the datum of the step before
it, and its own datum covers `id`, `prev`, `choice` and `by`:

- `S1` by alice picks A, prev is the root datum `ae1cf7e7…`, datum
  `aea0c245…`;
- `S2` by bob picks B, prev is `aea0c245…`, datum `dbe8b50b…`;
- `S3` by alice picks `charlie-4`, prev is `dbe8b50b…`, datum `93a180e7…`.

The sealed chain of three steps is 687 bytes, sealed to 783 bytes, datum
`bc8d1d12…`. The check walks the steps and checks each hash, each `prev`
link and each id:

- swap `S1` and `S2`: three `prev mismatch` problems;
- drop `S2`: one `prev mismatch` at `S3`;
- replay `S1` at the end: `duplicate step S1` and a `prev mismatch`.

**A forger can re-link.** Change `S2` and give the later steps new `prev`
links: the chain verifies with no problem. Only the outside datum of the
sealed chain catches it. The chain shows order; the outside datum shows that
the order did not change after sealing.

**The cost.** One step is 287 bytes, two are 486, three are 687. A step costs
about 199 bytes of chain.

| Claim | Label | Reason |
| --- | --- | --- |
| The tree verifies after a reversal of the node list | `exact` | `verify_nodes` gives no problem |
| The tree carries the order | no | a reversal verifies and gives a new datum |
| The chain catches a swap, a drop and a replay | `exact` | the check gives each problem |
| The chain catches a re-linked forgery | no | the re-linked chain verifies |
| The sealed chain datum catches the re-link | `exact` | the stored outside datum disagrees |
| A step costs about 199 bytes | `exact` | the sizes of one, two and three steps |

A tree keeps the parents, not the order. A chain keeps the order, and a swap,
a drop or a replay each fail. A forger can re-link a chain, and the outside
datum still catches the change.

## How many bit flips can the tree take?

The assumed USRT-REAL-734 follows the order question (REAL-733). REAL-731
modeled the chance that a sealed tree survives. This tool measures the hard
limit on the join tree: 6 nodes, 7164 sealed bytes, 796 blocks, datum
`d4c9927…`.

| Test | Flips | Result |
| --- | --- | --- |
| bit 0 of every block | 796 | repaired, same datum |
| bit 0 of block 0 and of block 1 | 2 | repaired, same datum |
| each of the 72 positions in block 100, one at a time | 1 each | 72 of 72 repaired |
| two positions in block 100 | 2 | 12 of 12 pairs not repaired |
| the last bit of the last block | 1 | repaired |

**The budget is one flip in each block.** The code corrects one bit in a
9-byte block. A tree of `B` blocks takes `B` single flips if no block gets
two, and 796 is the count for this tree. A second flip in the same block ends
the repair for that block.

The tree does not count flips. It counts blocks that hold two flips. This is
the same limit as the model in REAL-731, now checked by use: 796 separate
repairs in one decode, and every one of 72 bit positions repaired alone.

| Claim | Label | Reason |
| --- | --- | --- |
| 796 flips, one per block, are repaired | `exact` | one decode returns the stored bytes |
| All 72 single flips in a block are repaired | `exact` | 72 of 72 |
| Two flips in one block are not repaired | `exact` | 12 of 12 pairs fail |
| Two flips in two blocks are repaired | `exact` | block 0 and block 1 |
| The tree holds 796 single-flip repairs | `exact` | the block count of this tree |
| The tree fails when two flips meet in one block | `exact` | the decoder reports `uncorrectable` |

The tree does not count flips. It counts blocks with two flips. The answer
stays zero error while each block holds at most one flip.

## Does the model hold on a real channel?

The assumed USRT-REAL-735 follows the flip budget (REAL-734). REAL-731 gave
a model for the chance that a sealed tree survives an error rate `e`. This
tool sends the same three trees through a simulated channel and counts what
happens.

The channel draws the number of flipped bits from a binomial law with
`e * bits` expected, picks that many bit positions without replacement, flips
them, and decodes. A decode that raises, or that returns other bytes, is a
failure. The seed is 731, so the numbers repeat.

| Tree | Blocks | Rate | Trials | Measured | Model | Band of 3 standard errors |
| --- | --- | --- | --- | --- | --- | --- |
| tie | 486 | 1e-3 | 2000 | 0.3155 | 0.3051 | 0.2742..0.3360 |
| tie | 486 | 1e-4 | 800 | 0.9850 | 0.9877 | 0.9760..0.9994 |
| fork | 633 | 1e-3 | 2000 | 0.2315 | 0.2130 | 0.1856..0.2405 |
| fork | 633 | 1e-4 | 800 | 0.9900 | 0.9840 | 0.9707..0.9973 |
| join | 796 | 1e-3 | 2000 | 0.1405 | 0.1431 | 0.1196..0.1666 |
| join | 796 | 1e-4 | 800 | 0.9762 | 0.9800 | 0.9651..0.9948 |

Every measured rate falls inside the band. The fork rate at `1e-3` is the
largest gap (`0.2315` against `0.2130`) and it is still inside. The measured
rates keep the order of the model: tie above fork above join. A channel with
no flips gives an exact result in every trial, and `e = 1e-5` gives 45 or
more clean trials of 50.

| Claim | Label | Reason |
| --- | --- | --- |
| The model rates come from the block counts | `exact` | the same formula as REAL-731 |
| Measured rates fall inside the bands | `exact` | six tests, seed 731 |
| The measured order is tie > fork > join | `exact` | 0.3155, 0.2315, 0.1405 |
| A longer tree survives less often | `exact` | measured and modelled |
| The model describes a physical channel | `rhyme` | this is a simulation with a chosen law |

The model holds on this simulated channel: a binomial number of flips, picked
at random, one corrected bit per block. It is still a model. A physical
channel needs its own measurement, and this tool does not make that claim.

## What does depth do to a lineage?

The assumed USRT-REAL-736 follows the channel test (REAL-735). Every tree so
far was wide: a split, a fork, a join. This tool builds one deep line instead:
a root, then 200 decisions in a row, each decision one parent.

| Depth (decisions) | Nodes | Raw bytes | Blocks | Sealed bytes | Bytes per decision |
| --- | --- | --- | --- | --- | --- |
| 1 | 2 | 2107 | 265 | 2385 | 2107.0 |
| 10 | 11 | 12662 | 1584 | 14256 | 1266.2 |
| 50 | 51 | 59662 | 7459 | 67131 | 1193.2 |
| 200 | 201 | 236114 | 29516 | 265644 | 1180.6 |

Each decision adds about 1180 raw bytes and about 148 blocks. The line grows
at a fixed price, not a growing one, and every one of the four lines verifies
with no problems.

| Test | Result |
| --- | --- |
| The record of choice `charlie-1` at depth 1 | datum `70a32f1b…` |
| The same record at depth 200 | datum `70a32f1b…` |
| Drop R100 from the 200-decision line | one problem: `missing parent datum at R101` |
| Keep 189 of 200 decisions | verifies, datum `f557c441…` against `3f0ad769…` |
| Edit R100 and move the link | verifies; only the outside datum catches it |
| One bit flipped in the 265644-byte line | repaired, datum matches |

Three facts follow.

- The record does not hold its depth. The same choice has the same datum at
  depth 1 and at depth 200. Depth lives in the parent links only. The `basis`
  field follows the value, not the depth: of 200 decisions, one picks A's
  value, one picks B's value, and 198 pick a new one.
- A cut shows at one place. Parent links name datums, not positions, so
  dropping R100 gives exactly one problem, at R101. There is no cascade.
- A shorter line verifies. Like a shorter fork tree (REAL-730) and an older
  lineage (REAL-728), the tree does not say how long the line should be. Only
  the outside datum names the current line.

| Claim | Label | Reason |
| --- | --- | --- |
| Each line of 1, 2, 10, 50, 200 decisions verifies | `exact` | node check, no problems |
| The R1 record has the same datum at depth 1 and 200 | `exact` | `70a32f1b…` in both |
| One decision costs about 1180 bytes and 148 blocks | `exact` | measured sizes |
| A cut in the middle shows at one child | `exact` | one problem, at R101 |
| A shorter tail verifies | `exact` | 189 of 200 decisions, no problems |
| Depth is part of the identity | `rhyme` | the tree does not store it |

So a long history is cheap and cheap to check. It is also silent about its own
length: to say how many decisions led to a record, the record needs the outside
datum, exactly as a fork needs a head pointer. Who decided is still a rhyme
(REAL-732), and so is depth.


## What does width do to a lineage?

The assumed USRT-REAL-737 follows the depth question (REAL-736). That tool
built one deep line. This tool builds wide trees instead: one parent with
many children, and one node with many parents.

| Width (children) | Nodes | Raw bytes | Blocks | Sealed bytes | Bytes per child |
| --- | --- | --- | --- | --- | --- |
| 0 | 1 | 1000 | 126 | 1134 | - |
| 1 | 2 | 2057 | 259 | 2331 | 1057 |
| 2 | 3 | 3114 | 391 | 3519 | 1057 |
| 5 | 6 | 6285 | 787 | 7083 | 1057 |
| 10 | 11 | 11571 | 1448 | 13032 | 1057 |
| 50 | 51 | 53891 | 6738 | 60642 | 1058 |

| Parents | Nodes | Raw bytes | Blocks | Sealed bytes | Bytes per parent |
| --- | --- | --- | --- | --- | --- |
| 1 | 2 | 2058 | 259 | 2331 | - |
| 2 | 3 | 3117 | 391 | 3519 | 1059 |
| 4 | 5 | 5235 | 656 | 5904 | 1059 |
| 8 | 9 | 9471 | 1185 | 10665 | 1059 |

Each child and each parent adds about 1057-1059 bytes. The tree grows by a
list, not by a square.

Three facts follow.

- The record does not hold its width. The parent `R` has datum
  `ae1cf7e7…` with 0 children and the same datum with 50 children. The
  join node has the same datum with 1 parent and with 8 parents. Width
  lives in the links: a child points at its parent, a node lists its
  parents. Neither list is in the record. A parent does not know how many
  children it has; a node's record does not name its parents.
- A cut shows nowhere at the parent. Drop one child from a 50-child tree:
  zero problems. The parent never named that child, so there is no
  dangling link and no cascade. Fan-out children are unguarded by the
  parent they point at. A child can be edited and its record changed, and
  the node check and the parent links still pass. Only the outside datum
  catches the edit.
- Fan-in costs bytes per parent, and the parents are not in the record
  either. A node with 8 parents has the same record datum as one with 1
  parent. The parent list is metadata in the node, not part of the record.

| Claim | Label | Reason |
| --- | --- | --- |
| A parent has the same datum with 0 or 50 children | `exact` | `ae1cf7e7…` in both |
| A join has the same datum with 1 or 8 parents | `exact` | `ae1cf7e7…` in both |
| Dropping a child gives no problem | `exact` | zero problems |
| Each child or parent adds about 1058 bytes | `exact` | measured sizes |
| A wide tree repairs a one-bit flip | `exact` | 6738 blocks, one flip repaired |
| Width is part of the identity | `rhyme` | the tree does not store it |

So width, like depth (REAL-736), is not in the record. Depth is not stored
in the node it belongs to; width is not stored in the node it belongs to.
A long line and a wide tree both cost a fixed number of bytes per step, and
both are silent about their own shape. Only the outside datum names the
shape, and only for the tree it was made for. Who decided is still a rhyme
(REAL-732), and so is width.

## Can checkpoints fix a long line?

The assumed USRT-REAL-738 follows the depth question (REAL-736) and the idea
list that followed REAL-737. REAL-736 showed a limit: drop the last decisions
and the shorter line verifies with no problem. This tool puts small
checkpoints beside the line. A checkpoint is a pair `(id, datum)` of a node
every K decisions. The list is sealed with the same codec, and its datum is
stored outside.

The line is the 200-decision line of REAL-736: 201 nodes, 236114 raw bytes,
29516 blocks, 265644 sealed bytes.

| Every | Checkpoints | Raw bytes | Sealed bytes | Bytes per checkpoint | Extra sealed | Overhead |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 200 | 17709 | 19935 | 88.5 | 19935 | 7.50% |
| 10 | 20 | 1788 | 2025 | 89.4 | 2025 | 0.76% |
| 25 | 8 | 726 | 828 | 90.8 | 828 | 0.31% |
| 50 | 4 | 372 | 432 | 93.0 | 432 | 0.16% |
| 100 | 2 | 195 | 234 | 97.5 | 234 | 0.09% |

A checkpoint costs about 88 to 98 bytes. A checkpoint at every decision costs
7.50% more than the line. Every 50 steps costs 0.16%.

| Test | Result |
| --- | --- |
| Full line, checkpoints at R50, R100, R150, R200 | no tree problem, no checkpoint problem |
| Keep 175 of 200 decisions, last checkpoint at R200 | one problem: `missing checkpoint R200` |
| Keep 175 of 200, checkpoints to R150 only | no problem; the 25 lost decisions are hidden |
| Add one decision R201 after R200 | no problem |
| Drop R100 | one tree problem at R101, one checkpoint problem at R100 |
| Edit R100 and move the link at R101 | tree passes, checkpoint `checkpoint mismatch at R100` |
| Edit R100 and rewrite its checkpoint | tree and checkpoint pass; outside datum of the list differs |
| One bit flipped in the sealed checkpoint list | repaired, 48 blocks, datum matches |

The checkpoint list of 4 items is 48 blocks. The stored checkpoint datum is
`7bb0a114…`; the forged list gives `1a355a78…`.

Three facts follow.

- A checkpoint catches a local edit. REAL-736 showed that an edit at R100 with
a moved link still verifies the tree. A checkpoint at R100 names the old
datum, so the edit fails without the outside datum of the whole line.
- A last checkpoint stops a shorter line. It does not stop a longer one. A
loss past R200 gives one problem. A loss inside the last gap of 50 steps, or
an extra decision R201 after R200, gives no problem. The checkpoint bounds
the line only at the points it names.
- A checkpoint list is small, but its own datum lives outside. A forger who
edits the node and rewrites its checkpoint passes every check. The outside
datum of the sealed list is the only catch, the same as for a chain (REAL-733).

| Claim | Label | Reason |
| --- | --- | --- |
| A checkpoint list costs 0.09% to 7.50% of the line | `exact` | measured sizes |
| A checkpoint catches a moved-link edit at R100 | `exact` | `checkpoint mismatch at R100` |
| A last checkpoint catches a tail loss past R200 | `exact` | `missing checkpoint R200` |
| A tail loss inside the last gap is hidden | `exact` | no problem |
| An extra decision after R200 is hidden | `exact` | no problem |
| A cut shows at one place in both checks | `exact` | R101 and R100 |
| A rewritten checkpoint is caught by the outside datum | `exact` | the stored datum differs |
| The line has exactly 200 decisions | `rhyme` | a checkpoint bounds only the points it names |

So checkpoints make the length and the content exact at the points they name.
Between two checkpoints, and after the last one, the line stays open. The
outside datum still names the whole line, and who wrote the checkpoints stays
a rhyme (REAL-732).

## Can one node be checked without the whole line?

The assumed USRT-REAL-739 follows the idea map (rank 1) and the long line of
REAL-736. That line is 201 nodes, 236114 raw bytes, 29516 blocks, 265644
sealed bytes. To check one node, `tools/path_identity.py` builds a Merkle tree
over the node hashes in line order. The root and the node count are sealed
and stored outside as the anchor. A proof carries one node and the sibling
hash on each level of its path to the root.

| Index | Node | Siblings | Raw bytes | Sealed bytes | Blocks | Problems |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | R1 | 8 | 1743 | 1971 | 219 | none |
| 100 | R100 | 8 | 1816 | 2052 | 228 | none |
| 200 | R200 | 8 | 1476 | 1674 | 186 | none |

One proof of R100 is 2052 sealed bytes against 265644 for the line: about
134.8 times smaller. The anchor itself is 126 sealed bytes, with datum
`f5647b0c…` and root `0ab2f98b…`.

| Test | Result |
| --- | --- |
| Edit the R100 record, keep its datum | `record hash mismatch at R100` and `root mismatch` |
| Edit the R100 record, set its new datum | `root mismatch` only |
| Put the R101 node in the R100 proof | `root mismatch` |
| Change one sibling hash | `root mismatch` |
| Edit R100, rebuild the whole tree and the anchor | proof passes the forged anchor; stored datum `f5647b0c…` differs from forged `04baa306…` |
| Drop R200 and rebuild the anchor | `count mismatch: proof says 200, anchor says 201` and `root mismatch` |
| Drop R50 and rebuild the anchor | proof of R100 passes; rebuilt anchor datum `1eec6ec2…` differs from stored `f5647b0c…` |
| Check the two parents of R100 with two more paths | `R99` and `N0`; three proofs verify; parent proofs are 2052 + 1845 sealed bytes |
| Flip one bit in the sealed proof of R100 | repaired, datum matches (228 blocks) |
| Flip two bits in one block of the proof | refused: `uncorrectable at output byte 0` |

Three facts follow.

- A path is cheap and checks one node. A single node and 8 hashes replace the
  whole 265644-byte line. The record hash checks the node against its datum,
  and the path checks the leaf against the anchored root.
- A parent link needs one more path. R100 names two parents, `R99` and `N0`.
  Their paths plus the R100 path prove both links without the whole line.
- A path does not check the rest of the line. Drop R50, rebuild the tree: the
  proof of R100 still passes the rebuilt anchor. Only the stored anchor datum
  names the full line. The same limit as a checkpoint (REAL-738): the anchor
  is the whole claim, and it must live outside.

| Claim | Label | Reason |
| --- | --- | --- |
| A proof of R100 is 2052 sealed bytes, not 265644 | `exact` | measured sizes |
| Paths for R1, R100 and R200 verify against the anchor | `exact` | no problems |
| An edited record with a new datum fails the root | `exact` | `root mismatch` |
| A swapped node or a changed sibling fails the root | `exact` | `root mismatch` |
| A rebuilt tree passes its own anchor | `exact` | no problem; stored datum differs |
| A tail loss fails count and root | `exact` | 200 against 201 |
| A cut in the middle is caught only by the anchor datum | `exact` | rebuilt anchor differs |
| The line has exactly 201 nodes | `exact` for the stored anchor | the count is in the anchor, not in the tree |
| The anchor names the whole line | `rhyme` beyond the stored datum | a forger with the anchor writes the same count and root |

So one node can be checked from a small proof. The anchor with the root and
the count makes the line and its length exact for the stored datum. It does
not make the tree store its own shape: beyond the anchor, the whole line is
still a rhyme, as in REAL-736.

## Can a signature prove who decided?

The assumed USRT-REAL-740 continues the actor question (REAL-732) and
follows the idea map (rank 1). REAL-732 showed that a `by` field and an allow
list check the name in the record, not the hand that wrote it. This tool adds
a demo signature over a resolve node. The public keys sit in the outside
anchor, sealed with `64rawlen`.

The signature is standard RSA (PKCS#1 v1.5 with SHA-256), written with the
Python standard library only. The demo makes two 1024-bit key pairs fresh in
memory on each run. No private key is stored in any record or file. The
signed bytes are the node id, kind, parent datums, record, choice and basis.
The signature adds 128 bytes (256 hex characters).

| Object | Raw bytes | Sealed bytes | Blocks |
| --- | --- | --- | --- |
| anchor with two public keys | 574 | 657 | 73 |
| signed tree, 4 nodes | 4171 | 4707 | 523 |
| same tree without the signature | 3906 | 4410 | 490 |

One signature adds 265 raw bytes to the node. The anchor is 73 blocks. The
anchor datum changes on each run because the keys are fresh, so it is not
quoted here.

| Test | Result |
| --- | --- |
| Alice signs her decision | node check none, signature check none |
| Bob signs a record that says `by = alice` | fails under alice's key: `bad signature at RA for alice`; the same signature is valid under bob's key |
| Change the choice after signing | record hash still matches; `bad signature at RA for alice` |
| Copy alice's signature to bob's decision | `bad signature at RB for bob` |
| Carol signs as carol, who is not in the anchor | `no public key for carol` |
| Bad signature, or a signature cut by one byte | `bad signature at RA for alice` |
| Bob's signed decision and the alice-only allow list | signature none; rule `not allowed to decide: bob` |
| Replace bob's public key in the anchor with a forger's key, sign as bob | signature check passes; the stored anchor datum differs |
| One bit flipped in the sealed signed tree | repaired (523 blocks) |
| One bit flipped in the sealed anchor | repaired (73 blocks) |

Three facts follow.

- A signature names the key, not the name in the record. Bob can write
  `by = alice` and sign the record; the check under alice's key fails. An
  edit after signing, a replay, an unknown actor and a cut signature all
  fail with a clear problem.
- The allow list is still policy. Bob's signature is valid, and the rule
  refuses him. A signature shows who holds a private key; it does not show
  who is allowed to decide.
- The anchor is still the final check. A forger who replaces a public key in
  the anchor signs as bob and passes every check. Only the stored anchor
  datum catches the change, the same limit as REAL-738 and REAL-739.

| Claim | Label | Reason |
| --- | --- | --- |
| A signed decision verifies against the public key in the anchor | `exact` | record hash and signature both pass |
| One signature adds 128 bytes and 265 raw node bytes | `exact` | measured sizes |
| A record that claims another name fails under that name's key | `exact` | `bad signature at RA for alice` |
| An edit after signing fails the signature | `exact` | record hash matches; signature fails |
| A replay fails | `exact` | `bad signature at RB for bob` |
| An unknown actor fails | `exact` | `no public key for carol` |
| A forger who rewrites the anchor is caught | `exact` for the stored anchor datum | the forged anchor passes its own check |
| The holder of alice's private key signed | `exact` | the signature verifies under her public key |
| Alice the person decided | `rhyme` | a stolen key still signs; a key proves possession, not a person |
| The demo key size is safe for real use | `no` | 1024-bit RSA is a demo size |

So a signature moves "who decided" from a name in a record to a key that
signed the bytes. That part is `exact`. The person, the permission, and the
key size stay open: a key proves possession, an allow list is policy, and the
stored anchor datum still names the whole anchor.

## Does a shared ancestor keep two paths?

The assumed USRT-REAL-741 continues the lineage question (REAL-726) and the
two-histories question (REAL-729), and follows the idea map (rank 1). In a
diamond, two branches split from one ancestor and meet again at a join. The
tool builds `N0` (root), `NA` and `NB` (both split nodes, both point at
`N0`), and `J` (a join with parents `NA` and `NB` that picks `charlie-4`).

| Object | Nodes | Raw bytes | Blocks | Sealed bytes | Node check |
| --- | --- | --- | --- | --- | --- |
| diamond | 4 | 3881 | 487 | 4383 | none |
| unrolled: copy `N0` once | 5 | 4872 | 610 | 5490 | none |

The diamond is 4383 sealed bytes, datum `8a87f9f5…`. The shared ancestor is
stored once. A copy for the second path costs 991 raw bytes, 1107 sealed
bytes and 123 blocks, and has the same datum `ae1cf7e7…`: a node datum names
a record, not a place in the graph.

| Change | Node check | Paths from `J` to `N0` | Common ancestor of `NA`, `NB` | Lineage datum |
| --- | --- | --- | --- | --- |
| none | none | 2 | `N0` | `8a87f9f5…` |
| `J` keeps only parent `NA` | none | 1 | `N0` | differs |
| `NA` no longer points at `N0` | none | 1 | none | differs |
| drop `N0` from the list | 2 problems: `missing parent datum at NA` and at `NB` | 0 | none | differs |

Three facts follow.

- The shared ancestor is cheap and reached twice. `N0` is one node, and `J`
  reaches it by `J-NA-N0` and `J-NB-N0`. The record of `J` does not hold
  that count: with one parent or two, the `J` record datum is `9ccb665e…`.
- A diamond hides a cut in one branch. Set `NA`'s parent list to empty: every
  record hash and every remaining parent link passes, yet `NA` and `NB` have
  no common ancestor any more and `J` has one path to `N0` instead of two.
  Only the stored lineage datum catches the cut. This is the same limit as
  the depth cut (REAL-736) and the width cut (REAL-737).
- Dropping the ancestor shows twice. `N0` is a parent of both split nodes, so
  a missing `N0` gives one problem at `NA` and one at `NB`: two problems,
  one shared cause.

**Two bases.** A criss-cross shape has five nodes: `X` (root), `A1` and `B1`
(point at `X`), and `M1`, `M2` (both have parents `A1` and `B1`). The nodes
are 5050 raw bytes, 633 blocks, 5697 sealed bytes, and the node check gives
no problem. `M1` and `M2` share three ancestors: `A1`, `B1`, `X`. The lowest
common ancestors are `A1` and `B1`: two, not one. The result depends on the
base:

- three-way merge with base `A1`: `c = charlie-3`, no conflict;
- three-way merge with base `B1`: `c = charlie-2`, no conflict.

The shape does not pick a base. Like a tie (REAL-727), the base is a
decision.

| Claim | Label | Reason |
| --- | --- | --- |
| A diamond stores the shared ancestor once | `exact` | 4 nodes; a copy adds 991 raw bytes |
| `N0` is the one shared ancestor of `NA` and `NB` | `exact` | `J` has 2 paths to `N0` |
| The record holds the path count | `no` | `J` datum `9ccb665e…` with 1 or 2 paths |
| One dropped parent link passes the node check | `exact` | 1 path; lineage datum differs |
| A cut branch removes the shared ancestor with no problem | `exact` | common ancestors none; node check none |
| Dropping the ancestor gives two problems | `exact` | one at `NA`, one at `NB` |
| A criss-cross has two lowest common ancestors | `exact` | `A1` and `B1` |
| The shape picks one merge base | `no` | two bases give `charlie-3` and `charlie-2` |
| The shape is part of the identity | `rhyme` | only the stored outside datum names it |

So a shared ancestor makes the content cheap and the graph small. It does not
make the record hold the path count, it hides a cut of one path, and a
criss-cross leaves two bases to choose from. The stored lineage datum still
names the full shape.

## Does the tool set hold on this repo's real history?

The assumed USRT-REAL-742 follows the idea map (rank 1): a trial on real
data. The tool reads the commits reachable from a fixed end commit (REAL-741,
`e7b94cf`) with `git rev-list` and `git cat-file`, and writes nothing. Each
git commit becomes one lineage node. The record holds the tree hash, the
author line, the committer line and the full message; the parent links sit
in `parent_datums`, not in the record.

The real range has 135 commits: 128 commit, 6 merge, 1 root.

| Measure | Value |
| --- | --- |
| Git commit payloads | 50980 bytes |
| Lineage | 135 nodes, 78629 raw bytes, 9830 blocks, 88470 sealed bytes |
| Raw bytes per commit | 582.4 |
| Lineage against git payload | 1.54 times |
| Node check | none; lineage datum `d75025e4…` |
| Anchor | count 135, root `58e1f1d1…`, 126 sealed bytes, datum `db928b17…` |
| Path for head `e7b94cf` | 8 siblings, 1098 raw bytes, 1251 sealed bytes, 139 blocks, 70.7 times smaller than the sealed lineage |

| Test | Result |
| --- | --- |
| Clean real history | node check none |
| Drop commit `5ca6743` | one problem: `missing parent datum at 7f214f6: 28df959d0c874b84` |
| Edit the message of `5ca6743`, new datum, moved child link | node check none; stored datum `d75025e4…`, edited datum `35646a85…`; without the moved link: `missing parent datum at 7f214f6: 0a1de541c3b7eb8e` |
| Drop one parent of merge `56f901a` | record datum same; node check none; lineage datum differs |
| Keep the oldest 100 commits of 135 | node check none; path of the 100th against the stored anchor: `count mismatch: proof says 100, anchor says 135` and `root mismatch` |
| One bit flipped in the sealed lineage | repaired, datum matches (9830 blocks) |

Three facts follow.

- Real history behaves like the small models. The node check is clean; a cut
  shows at one child; an edit needs the outside datum; a merge commit keeps
  its record datum when one parent goes (the record does not hold parents);
  the anchor count and root catch a shorter line; a small path names the head.
- The sealed lineage is 1.54 times the git payload. The record stores hex
  hashes in JSON and the whole message text. That is the cost of sealing the
  history as nodes.
- The trial does not replace git. The tool reads git objects and seals the
  chosen fields with SHA-256. It does not recompute git's SHA-1 hashes. The
  range ends at `e7b94cf`, so the numbers stay the same when new commits come.

| Claim | Label | Reason |
| --- | --- | --- |
| 135 real commits verify as one lineage | `exact` | node check none |
| The lineage is 1.54 times the git payload | `exact` | 78629 against 50980 bytes |
| A head proof is 1251 sealed bytes | `exact` | 70.7 times smaller than the lineage |
| A dropped commit shows at one child | `exact` | `missing parent datum at 7f214f6` |
| An edited message with a moved link passes the node check | `exact` | the stored lineage datum differs |
| A merge record does not hold its parents | `exact` | same datum with 1 or 2 parents |
| The anchor catches a shorter real line | `exact` | count 100 against 135, root differs |
| The sealed lineage repairs a one-bit flip | `exact` | 9830 blocks |
| The record holds the whole history | `no` | the history lives in the links and the seal |
| This tool verifies git's SHA-1 hashes | `no` | it reads objects; git checks its own hashes |
| The numbers hold after new commits | `exact` for the fixed end `e7b94cf` | the range ends at REAL-741 |

So the tools hold on real data: the same cuts, edits, merges and anchors show
on the repository's own history. Git supplies the commits and the order; the
lineage supplies an outside datum and a small proof.

## Can a long line be pruned?

The assumed USRT-REAL-743 continues the checkpoint question (REAL-738), the
path question (REAL-739) and the real-history trial (REAL-742), and follows
the idea map (rank 1): pruning and retention. The tool keeps the root `N0`
and the last 50 decisions `R151` to `R200` of the 200-decision line, and
prunes `R1` to `R150` (150 nodes). Every decision names `N0` as a parent, so
`N0` stays in the file.

The pruned file alone shows one problem: `missing parent datum at R151:
9927c457791079d4` (the datum of `R150`). Two Merkle paths against the
original anchor travel with the file: one for `R150`, which shows the pruned
parent is a real node of the anchored line, and one for `R151`, which binds
its parent link to that line.

| Object | Nodes | Raw bytes | Blocks | Sealed bytes |
| --- | --- | --- | --- | --- |
| full line | 201 | 236114 | 29516 | 265644 |
| pruned file (`N0`, `R151`..`R200`) | 51 | 59851 | 7483 | 67347 |
| boundary paths (`R150`, `R151`) | - | 3632 | 456 | 4104 |
| original anchor | - | 98 | 14 | 126 |
| total kept + paths + anchor | - | - | 7953 | 71577 |

The total is 71577 sealed bytes against 265644 for the full line: it saves
194067 bytes, or 73.1%. The pruned file datum is `1fda4a0e…`; the anchor
still has count 201 and root `0ab2f98b…`.

| Test | Result |
| --- | --- |
| Clean pruned file with both paths | prune check none; `R100` is absent |
| Drop `R175` from the kept suffix | `missing parent datum at R176: a2aaf341b031e811` |
| Change `R175` and move the link at `R176` | prune check none; stored datum `1fda4a0e…` differs from edited `38808207…` |
| Change `R151`'s first parent to the `R50` datum | `kept node R151 differs from its anchored proof`, `pruned boundary node R150 is not a parent of any kept node`, `missing parent datum at R151` |
| Replace `R150`'s path with `R50`'s path | `pruned boundary node R50 is not a parent of any kept node`, `missing parent datum at R151: 9927c457791079d4` |
| Drop `R151`, no new proof | `pruned boundary node R150 is not a parent of any kept node`, `kept boundary node R152 has no proof against the anchor` |
| Drop `R151`, add paths for `R151` and `R152` | prune check none; sealed 66024 bytes, datum `27586c1e…` differs from stored |
| One bit flipped in the sealed pruned file | repaired, datum matches (7483 blocks) |

Three facts follow.

- Pruning saves most of the line. The kept root and 50 decisions plus two
  paths and the anchor take 26.9% of the full sealed size. The pruned file
  alone is honest about the boundary: it reports one missing parent at `R151`.
- Two paths make the boundary exact. The path of `R150` proves the pruned
  parent is in the anchored line. The path of `R151` binds its parent link:
  change that link, and the kept node no longer equals its anchored proof. A
  swapped or missing proof leaves a parent missing.
- The boundary needs one proof of the first kept node. Drop `R151` and the
  new file names `R151` (a proven node) as its pruned parent, but `R152` has
  no proof of its own. Add the path of `R152` and the smaller suffix verifies
  against the anchor. Only the stored pruned-file datum names which suffix
  is current, the same limit as an older lineage (REAL-728).

The pruned prefix `R1` to `R150` is gone from the file. It cannot be checked
node by node any more. The original anchor names the full count and root,
and the paths bind the boundary, not every pruned node.

| Claim | Label | Reason |
| --- | --- | --- |
| Kept root and 50 decisions take 67347 sealed bytes | `exact` | measured; 26.9% of the full line with paths and anchor |
| The pruned file alone shows one missing parent at `R151` | `exact` | full node check gives one problem |
| Two boundary paths make the prune check clean | `exact` | no problems |
| A cut inside the kept suffix fails at its child | `exact` | `missing parent datum at R176` |
| An edit inside the suffix needs the pruned-file datum | `exact` | prune check none; datum differs |
| A changed boundary parent fails its proof | `exact` | kept node differs from its anchored proof |
| A smaller suffix needs a proof of its new first node | `exact` | without it, one problem; with it, none |
| The stored pruned-file datum names the chosen suffix | `exact` | the smaller suffix passes with a different datum |
| The pruned prefix can be checked | `no` | its nodes are gone; only the anchor names count and root |

So pruning keeps the line small and the boundary exact with two paths. The
pruned part stays a claim of the anchor: its count, its root, and the two
boundary nodes. What is pruned is not lost from the record of the full line;
it is lost from what a holder can check alone.

## Can three branches merge into one node?

The assumed USRT-REAL-744 continues the merge question (REAL-725), the tie
question (REAL-727) and the diamond (REAL-741), and follows the idea map
(rank 1): a merge with three parents. Three branches share the root ancestor
`N0`:

- `A`: `a=alpha, b=bravo, c=charlie-2, d=delta`;
- `B`: `c=charlie-3, d=delta, e=echo, f=foxtrot`;
- `C`: `c=charlie, d=delta-2, e=echo, f=foxtrot, g=golf`.

The rule for three sides is the same as for two. One changed value against
the ancestor is taken. Two or more changed values are a conflict.

| Part | A | B | C | Result |
| --- | --- | --- | --- | --- |
| `c` | `charlie-2` | `charlie-3` | `charlie` | conflict: two changed values |
| `d` | `delta` | `delta` | `delta-2` | take C: `delta-2` |
| `g` | - | - | `golf` | take C: `golf` |

The merge node `R3` has parents `NA`, `NB`, `NC`. It picks `charlie-4` for
`c`. The lineage of root, three branches and the merge node is 5 nodes,
4975 raw bytes, 623 blocks, 5607 sealed bytes, datum `c97d20e0…`. The node
check gives no problem. Branch datums: `N0 ae1cf7e7…`, `NA 04a51eee…`,
`NB fa4cd1c7…`, `NC ad98ab09…`.

| Pick for `c` | Value | Basis | Merge datum |
| --- | --- | --- | --- |
| from A | `charlie-2` | `A` | `83d01f13…` |
| from B | `charlie-3` | `B` | `347d7fe8…` |
| a new value | `charlie-4` | `new` | `f021aa49…` |

**A majority is not a rule.** Give `C` the value `charlie-2` instead. Now two
sides (A and C) hold `charlie-2` and one side (B) holds `charlie-3`. The rule
still refuses: `conflicts ['c']`. A decision that picks `charlie-2` records
basis `A+C` and gives datum `83d01f13…`. The sides that hold the value are
stored; the count of sides is not a rule.

| Test | Result |
| --- | --- |
| `R3` with 3, 2 and 1 parent | the same record datum; node check none in all three; sealed datum differs |
| Drop the branch node `NC` | `missing parent datum at R3: ad98ab09608f5d08` |
| Change the `R3` record and set its datum | node check none (it is a leaf); stored `c97d20e0…` differs from edited `edc52173…` |
| One bit flipped in the sealed lineage | repaired, datum matches (623 blocks) |

Three facts follow.

- A one-sided change is taken without a decision. `d` changes only in `C`,
  and `g` exists only in `C`; the merge takes both. With three sides the
  conflict list still holds only the parts with two or more changed values.
- Two changed values still need a decision. Three sides do not make a tie
  easier to resolve. Even a majority does not decide; a person picks, and
  the node stores which sides hold the picked value (`A`, `B`, `A+C`, or
  `new`).
- The record does not hold the parent count. The merge record datum is the
  same with 1, 2 or 3 parents, and the record still holds `C`'s change
  `d = delta-2` after a parent link is dropped. The node check passes; only
  the outside lineage datum catches the dropped link. Dropping the node
  `NC` itself shows at `R3` as a missing parent datum.

| Claim | Label | Reason |
| --- | --- | --- |
| Three sides with one changed value take that value | `exact` | `d = delta-2` from C |
| A part only in C is taken | `exact` | `g = golf` |
| Two changed values conflict with three parents | `exact` | `conflicts ['c']` |
| A majority of two sides decides the tie | `no` | the rule refuses; a decision stores basis `A+C` |
| A three-parent decision node names all three parents | `exact` | 3 parents; node check none |
| The record holds the parent count | `no` | same datum with 1, 2 or 3 parents |
| Dropping one parent link is caught by the node check | `no` | node check none; the outside datum differs |
| Dropping the node NC is caught | `exact` | one missing parent datum at R3 |
| An edit of R3 with its datum is caught | `exact` for the stored lineage datum | node check none; datum differs |
| The merge node costs 5607 sealed bytes in a 5-node lineage | `exact` | measured sizes |

So a three-parent merge uses the same rule, the same decision node and the
same anchor as a two-parent merge. More sides add bytes and parents, not a
new way to break a tie.

## REAL-745: theorems checked by exhaustion

`tools/theorem_identity.py` states the general claims of the tools as seven
theorems and checks each one over every case in a small domain. A check by
exhaustion is exact for that domain. It is not a proof for all sizes.

| Theorem | Domain | Cases | Counterexamples | Result |
| --- | --- | --- | --- | --- |
| T1 two sides | ancestor and 2 branch values over 3 values | 27 | 0 | conflict exactly when the 3 values are all different; else the value that differs from the ancestor |
| T2 three sides | ancestor and 3 branch values over 3 values | 81 | 0 | conflict exactly when 2 or more distinct values differ from the ancestor; a majority is one of those cases |
| T3 width | all 8 parent subsets of the merge node | 8 | 0 | same record datum `f021aa49…` and no node problem; 8 of 8 sealed datums differ |
| T4 leaf edit | 7 parts, 2 edits each | 14 | 0 | node check none for every edit; 14 of 14 sealed datums differ from `c97d20e0…` |
| T5 drop | drop 1 of the 5 triple-lineage nodes | 5 | 0 | 6 problems in total: N0 3, NA 1, NB 1, NC 1, R3 0 |
| T6 repair | 16 raw bytes, 27 sealed bytes, 3 blocks | 23436 | 0 | 216 of 216 one flips repair; 7668 of 7668 same-block pairs refused; 15552 of 15552 two-block pairs repair |
| T7 tail | 7-node anchored line, all 6 suffixes | 21 | 0 | count and root mismatch at every remaining node; a mid cut passes its own anchor |

The T6 count is 216 + 7668 + 15552 = 23436 inputs. The T7 count is
6 + 5 + 4 + 3 + 2 + 1 = 21 suffix and node cases. For the mid cut, the
stored anchor datum is `8280b42c…` and the mid-cut datum is `ef10e2b3…`.

| Claim | Label | Reason |
| --- | --- | --- |
| T1 holds for all 27 two-side cases over 3 values | `exact` | 0 counterexamples |
| T2 holds for all 81 three-side cases over 3 values | `exact` | 0 counterexamples |
| A majority is a merge rule | `no` | T2: two or more changed values conflict, even when two sides hold one value |
| The same rule holds for every alphabet and every side count | `rhyme` | checked on 27 and 81 cases only |
| The node check cannot see the parent count or an edited leaf datum | `exact` | T3 and T4: 0 counterexamples; the sealed datum differs in all 8 and 14 cases |
| A changed tree with a fresh datum changes the sealed datum | `rhyme` | checked in 22 cases; it assumes no SHA-256 collision |
| One flip per block repairs; two flips in one block refuse | `exact` for the 3-block message | T6: 23436 inputs, 0 counterexamples; the codec works per block |
| Dropping a referenced node gives one problem per remaining child | `exact` | T5: the problem list equals the hand-made list in all 5 drops |
| A suffix loss of an anchored line fails count and root | `exact` | T7: 21 of 21 cases |
| A mid cut fails without the stored anchor datum | `no` | the mid cut passes its own rebuilt anchor; the stored datum differs |
| SHA-256 has no collision | not proved | an assumption of the design |

Three results repeat earlier single cases as general statements.

- The merge rule (REAL-726, 742, 744) has one condition: a conflict is a
  second distinct value that differs from the ancestor. A majority does not
  change that. The rule is exact on the table; a general argument is open.
- The node check is blind to width (REAL-737, 744) and to a leaf edit with a
  fresh datum (REAL-727). In every case the stored sealed datum catches it.
- The unit of repair (REAL-734) is the 9-byte block. Every single flip in
  the 3-block message repairs (216 of 216). Two flips in two different
  blocks repair (15552 of 15552). Two flips in one block refuse (7668 of
  7668).

## REAL-746: application: a document approval ledger

`tools/application_identity.py` applies the tool set to one real task: record
which version of three repository docs was reviewed and approved. The docs
stay in the repository; the ledger holds only their SHA-256 hashes. The tool
reads the three real files at the fixed REAL-741 commit `e7b94cf`, so the
numbers below do not change with later commits.

| Name | Path | Bytes | SHA-256 |
| --- | --- | --- | --- |
| repair-ledger | `docs/repair-ledger.md` | 77682 | `7dce3ab0759f3d00…` |
| identity-map | `docs/identity-map.md` | 12369 | `13221cb8ef2a3367…` |
| tools-readme | `tools/README.md` | 4948 | `cd227ab572ac22a6…` |

The root record `V0` holds the three hashes. It is 665 raw bytes for 94999
bytes of docs; 3 of 3 hashes equal the file bytes. Datum `cb81b6a4…`.

| Step | Node | Parents | Result |
| --- | --- | --- | --- |
| root | `V0` | none | 3 file hashes; datum `cb81b6a4…` |
| round 1 | `NA`, `NB` | `V0` | A changes identity-map, B changes repair-ledger |
| merge | `M` | `NA`, `NB` | conflicts `[]`; takes A's map and B's ledger; datum `b6d202b8…` |
| round 2 | `NC`, `ND` | `M` | C and D both change `tools/README.md`; conflict `['tools-readme']` |
| resolve | `R1` | `NC`, `ND` | alice picks D's value; basis `B`; datum `73b8fb63…` |

For the tie on `tools/README.md`, three picks give three records:

| Pick | Basis | Datum |
| --- | --- | --- |
| C's value | `A` | `01aa838d…` |
| D's value | `B` | `5afd5d98…` without the actor, `73b8fb63…` with alice |
| a new value | `new` | `16db4101…` |

The ledger has 7 nodes: 11287 raw bytes, 1412 blocks, 12708 sealed bytes,
datum `5f7eceaa…`. The anchor has count 7 and root `171ffe35…`; it is 117
sealed bytes with datum `fe73acd9…`. The node check reports none.

| Audit item | Bytes | Check |
| --- | --- | --- |
| head proof (`R1`, index 6) | 6307 raw, 7110 sealed | verifies against the anchor; names parents `NC`, `ND` |
| `NC` proof, `ND` proof | 1132 raw, 1287 sealed each | verify against the anchor |
| `V0` proof | 1065 raw, 1215 sealed | verifies against the anchor |
| anchor plus head proof | 7227 sealed | 1.8 times smaller than the 12708-byte ledger |

The saving is small here because the ledger has only 7 nodes. It grows with
the line: in REAL-739 one proof was 134.8 times smaller than the line.

| Tamper | Node check | Caught by |
| --- | --- | --- |
| swap the head for a valid pick of C by alice | none | proof against the stored anchor: root mismatch; rebuilt anchor datum `50ae816b…` differs from `fe73acd9…` |
| drop the `ND` parent link from the head | none | proof against the stored anchor: root mismatch; rebuilt anchor datum differs |
| rename alice to bob and set the new datum | none | allow list: `not allowed to decide: bob`; sealed datum differs from `5f7eceaa…` |
| one bit flipped in the sealed ledger or the head proof | - | both repaired |

| Claim | Label | Reason |
| --- | --- | --- |
| The ledger binds the 3 real files at commit `e7b94cf` | `exact` | 3 of 3 hashes equal the file bytes; root datum `cb81b6a4…` |
| Round 1 merge takes both changes | `exact` | conflicts `[]`; `M` holds A's map and B's ledger |
| The tie on `tools/README.md` needs a decision | `exact` | conflict `['tools-readme']`; 3 picks give 3 datums |
| The approved head is the ledger with the stored anchor datum | `exact` | anchor datum `fe73acd9…`; another valid pick gives `50ae816b…` |
| Alice made the decision | `rhyme` | the name is in the record and the allow list; no key signs it |
| The pick was right | `no` | the record stores what was picked, not why |
| The ledger stores the docs | `no` | 665 raw bytes for 94999 bytes; only hashes |
| The current docs equal the approved head | `no` | 0 of 3 head hashes equal the commit files; the proposals are not applied |

In practice, an auditor needs the anchor datum and some proofs. The anchor
(117 bytes) names the whole ledger. The head proof (7110 sealed bytes) shows
the approved head and its two parents. The `V0` proof (1215 sealed bytes)
shows that the head comes from the real files. The actor needs a signature
(REAL-740) to be more than a name. The anchor and the head proof can be
signed together in a later step.

## REAL-747: width in the outside datum (shape header)

`tools/shape_identity.py` closes rank 1 of the idea map. Width is not in the
record (REAL-737, REAL-744), so a dropped parent link passes the node check.
The anchor of REAL-739 holds the count and the root. This tool adds a shape
header beside them:

  shape = {nodes, edges, parents: [p per node], children: [c per node]}

The tree is the 5-node triple lineage (`N0`, `NA`, `NB`, `NC`, `R3`).

| Item | Value |
| --- | --- |
| nodes | 5 |
| links | 6 |
| parents per node | `[0, 1, 1, 1, 3]` |
| children per node | `[3, 1, 1, 1, 0]` |
| per node (parents/children) | `N0 0/3, NA 1/1, NB 1/1, NC 1/1, R3 3/0` |
| root | `cc4042451a755fc6…` |
| anchor bare | 96 raw, 117 sealed bytes, datum `8ed93e7c…` |
| anchor with shape | 171 raw, 207 sealed bytes, datum `8fc3d261…` |
| header cost | +75 raw, +90 sealed bytes |

The shape check on the clean tree reports none; the node check reports none;
a path proof of `R3` verifies against the anchor.

| Test | Node check | Shape check |
| --- | --- | --- |
| Drop the `NC` parent link at `R3` | none | `root mismatch`; `edge count: tree 5, header 6`; `child count at NC: tree 0, header 1`; `parent count at R3: tree 2, header 3` |
| Add a dangling parent datum at `R3` | `missing parent datum at R3: ead6ef03…` | `root mismatch`; `edge count: tree 7, header 6`; `parent count at R3: tree 4, header 3` |
| Drop the node `NA` | `missing parent datum at R3: 04a51eee…` | 8 problems: count, root, node count, edge count, header rows, and 3 shifted rows |
| Edit the header: `R3` parents 3 to 2 | - | `parent count at R3: tree 3, header 2` |

The dropped parent link is the case REAL-744 could not name. The node check
reports none. The shape check names the two counts and the root. The rebuilt
anchor datum is `6292247a…` against the stored `8fc3d261…`. The edited header
gives anchor datum `eb2099ea…` against the stored `8fc3d261…`.

All 8 parent subsets of `R3` keep one record datum `f021aa49…` and no node
problem. The header gives 8 different shapes. One bit flipped in the sealed
anchor repairs (23 blocks).

| Claim | Label | Reason |
| --- | --- | --- |
| The header names the width of every node | `exact` | 5 nodes: parents `[0,1,1,1,3]`, children `[3,1,1,1,0]` |
| A dropped parent link is named | `exact` | shape check names the `R3` parent count and the `NC` child count |
| The header is inside the sealed anchor | `exact` | stored datum `8fc3d261…`; edited header `eb2099ea…` |
| The record holds the width | `no` | 8 of 8 parent subsets share record datum `f021aa49…` |
| A rebuilt tree with a rebuilt header is caught locally | `no` | node and shape checks pass; only the stored anchor datum catches it |
| An edited header row is named | `exact` | shape check: `parent count at R3: tree 3, header 2` |

The header closes the width cell in the outside datum: an auditor can read
the shape from the anchor alone (171 raw bytes) and can name a dropped link.
The record still does not hold the width. A forger who rebuilds the tree edits
the header too, so the stored anchor datum stays the final anchor.

## REAL-748: sign the ledger anchor and head proof

`tools/signed_ledger_identity.py` closes rank 1 of the idea map. In REAL-746
the actor is a name in the record and an allow list. This tool puts the
demo RSA signature of REAL-740 over one release statement for the approval
ledger:

  package = {anchor, head, by, sig}

- `anchor`: count, Merkle root and shape header (REAL-747) of the 7-node
  ledger from REAL-746;
- `head`: the proof of the approved head node (REAL-739);
- `sig`: RSA PKCS#1 v1.5 with SHA-256 over canonical({anchor, head});
- `by`: the actor name.

The public keys sit in their own sealed key anchor. The keys are 1024-bit
demo keys made fresh in memory on each run. The key datums and the package
datum change on each run; the anchor, its datum, and all sizes do not.

| Item | Value |
| --- | --- |
| ledger | 7 nodes from REAL-746 |
| anchor with shape header | 179 raw bytes, stored datum `3b7545c3…` |
| key anchor (alice, bob) | 574 raw, 657 sealed bytes |
| head proof | 6307 raw, 7110 sealed bytes, 3 siblings |
| package without signature | 6497 raw bytes |
| package with signature | 6774 raw bytes (+277), 7632 sealed, 848 blocks |
| signature | 128 bytes, 256 hex chars |

| Test | Package check | What catches it |
| --- | --- | --- |
| valid release by alice | none | - (anchor, proof, both stored datums, node check, allow list pass) |
| edit the shape header (`R3` parents 3 to 2) and sign again | signature valid; proof against the edited anchor none | stored anchor datum: `anchor datum differs from the stored one` |
| change the head choice, keep the signature | `root mismatch`; `bad signature for alice` | signature and proof |
| bob signs a package that says `by = alice` | `bad signature for alice` | alice's public key; the same signature is valid under bob's key |
| bob signs a package that says `by = bob` | none | allow list: `not allowed to decide: bob` (policy, separate) |
| carol signs with her own key | `no public key for carol` | key anchor |
| replay alice's signature from the pick-C release | `bad signature for alice` | the signed bytes differ |
| replace alice's public key with the forger's key and sign again | none locally with the forged keys | stored key datum: `key anchor datum differs from the stored one` |
| one bit flipped in the sealed package or key anchor | - | both repaired (848 and 73 blocks) |

| Claim | Label | Reason |
| --- | --- | --- |
| The signature binds alice's key to this anchor and head proof | `exact` | valid release: signature, proof, anchor datum, key datum all pass |
| Another release by alice (pick C) fails this stored anchor datum | `exact` | a signature names a key over bytes; the stored anchor datum names the release |
| A head edit without a new signature is caught | `exact` | `root mismatch` and `bad signature for alice` |
| bob's signature names bob's key, not alice | `exact` | bob as alice fails; under bob's key the signature is valid |
| bob may decide | `no` | the allow list refuses bob; it is policy, not proof |
| A forged key anchor is caught locally | `no` | local checks pass with the forged keys; only the stored key datum catches it |
| The signer is alice the person | `rhyme` | a key proves possession; a stolen key signs |
| The choice is right | `no` | unchanged from REAL-746 |

The release statement adds 277 raw bytes to a 6497-byte statement (the
signature hex and the `by` field). An auditor with the anchor datum, the key
datum, the public keys and the package checks the whole release without the
ledger. A changed header or a changed head needs a new signature, and the
stored datums still choose the approved release.

## REAL-749: the merge rule and the repair bound for all sizes

`tools/general_identity.py` closes rank 1 of the idea map. REAL-745 checked
T1, T2 and T6 on small cases. This tool states the general theorems and
checks each step of the argument.

**Theorem A (merge rule, every alphabet and every side count).** Let `v0`
be the ancestor value and `S` the set of values held by a side that are not
equal to `v0`. Then a conflict holds exactly when `|S| >= 2`; when `|S| = 1`
the merge takes that value; when `S` is empty the merge takes `v0`.

The rule compares values only for equality. So the outcome depends only on
the equality pattern of the `k+1` values (the ancestor and `k` sides). Each
pattern is one partition of `k+1` items. The tool checks every pattern:

| k sides | patterns (Bell number B(k+1)) | counterexamples |
| --- | --- | --- |
| 2 | 5 | 0 |
| 3 | 15 | 0 |
| 4 | 52 | 0 |
| 5 | 203 | 0 |
| 6 | 877 | 0 |
| 7 | 4140 | 0 |
| 8 | 21147 | 0 |
| total | 26439 | 0 |

Every alphabet and every `k` values give one of those patterns, so all
patterns for one `k` cover every alphabet. The built tools agree on their
patterns: `lineage three_way` 5 of 5 (two sides), `triple three_side` 15 of
15 (three sides). For `k > 8` the same two steps of the rule (collect the
changed values; take one or refuse) give the same result by the same
argument.

**Theorem B (repair bound, every 72-bit codeword of the code).** One flipped
bit in a 9-byte block repairs; two flipped bits in the same block refuse;
two flipped bits in two different blocks repair.

From `SPEC.md`: the syndrome `s` is the XOR of the positions 1..71 whose
bit is 1, and `odd` is the parity of all 72 bits. For an error vector, `s`
is the XOR of the error positions in 1..71 and `odd` is the parity of the
error weight. The decode table then gives:

| Error | `s` | `odd` | Table action |
| --- | --- | --- | --- |
| one at `j <= 71` | `j` | 1 | flip bit `j` |
| one at `j = 72` | 0 | 1 | flip bit 72 |
| two at `p < q`, both `<= 71` | `p XOR q`, not 0 | 0 | reject |
| two at `p < q`, `p = 72` | `q`, not 0 | 0 | reject |
| three | may hit a correctable row | 1 | miscorrect (limit) |

No pair reaches the `(s = 0, odd = 0)` "no error" row, so no pair is
silently accepted. The table check covers all 72 single positions and all
2556 pairs:

| Check | Count |
| --- | --- |
| single errors mapped to the same position | 72 of 72 |
| pairs mapped to reject | 2556 of 2556 |
| silent accepts | 0 |

The implementation matches the XOR map written from `SPEC.md` on 366 blocks
(the zero block, all ones, 64 basis blocks, 300 hashed blocks). The zero
codeword encodes to zero. On it the decoder repairs 72 of 72 single flips,
refuses 2556 of 2556 pairs, and accepts no wrong block. On a composed
4-block message (24 raw bytes, 36 sealed bytes) all 288 single flips repair,
all 10224 same-block pairs refuse, and all 31104 two-block pairs repair.

| Claim | Label | Reason |
| --- | --- | --- |
| Theorem A holds for all alphabets and 2 to 8 sides | `exact` | 26439 patterns, 0 counterexamples |
| Theorem A holds for all side counts | `exact` for the rule definition | the same two steps apply to every side; the built tools match for 2 and 3 |
| Theorem B holds for all 72-bit codewords of the linear code | `exact` | proof from the XOR equations and the spec table |
| The implementation equals the spec linear map for all 2^64 blocks | `rhyme` | 366 blocks measured, not all 2^64 |
| The bound composes over blocks of a sealed message | `exact` | 288 singles, 10224 same-block pairs, 31104 two-block pairs on 4 blocks |
| A 3-bit error is always refused | `no` | spec: a 3-bit error can be miscorrected |
| SHA-256 collision resistance | not proved | an assumption of the design |

Theorem B also explains the earlier measured numbers: REAL-734 saw 12 of 12
pairs fail in one block, REAL-745 saw 7668 of 7668 same-block pairs refuse
and 15552 of 15552 two-block pairs repair. The general argument shows that
no larger sample can find a different result for the code.

## REAL-750: key rotation with a signed validity note

`tools/rotation_identity.py` closes rank 1 of the idea map. In REAL-748 one
public key per actor sits in the key anchor. This tool gives each actor a
chain of keys and adds a release number to the package:

- `keys`: for each actor, a list of entries `{n, e, from}`. An entry is
  active from its release number up to the release number of the next entry;
- `rotation`: one note per new entry, `{actor, old, new, from, sig}`. The
  note is signed by the old key over `{actor, old, new, from}`;
- release package: `{release, anchor, head, by, sig}`. The signature covers
  `{release, anchor, head, by}` and is checked against the key that is
  active for `by` at `release`.

The ledger anchor and head proof come from REAL-746/747. The keys are fresh
1024-bit demo keys on each run, so the key datums and the package datum
change on each run; the sizes and the anchor datum do not.

| Item | Value |
| --- | --- |
| ledger anchor datum | `3b7545c3…` |
| base key anchor (alice 1 key, bob 1 key) | 610 raw, 702 sealed bytes |
| key anchor with rotation | 1715 raw, 1944 sealed bytes (+1105 raw, +1242 sealed) |
| rotation note | 556 raw bytes, 256 hex chars of signature |
| alice chain | keys from release 1 and 3 (2 keys); bob chain: release 1 |
| release 4 package | 6786 raw, 7650 sealed bytes (+12 raw over REAL-748) |

| Test | Verify result |
| --- | --- |
| release 1 by alice's first key | none |
| release 4 by alice's new key (from release 3) | none |
| release 1 after the rotation | none (an old release keeps its key) |
| release 4 by alice's first key | `key of alice is not active at release 4 (key from release 1)` |
| release 2 by alice's new key | `key of alice is not active at release 2 (key from release 3)` |
| forged note: add an alice key from release 5, note signed by a forger | `bad rotation signature for alice`; release 5 by the forged key fails the same check |
| replay: fit alice's note into bob's chain (actor bob, old bob's key) | `bad rotation signature for bob` |
| range edit: new key's from release 3 to 5 | `rotation note for alice says release 3, key says 5`; release 4 by the new key also names the key from release 5 |
| forged root: replace alice's first key with the forger's key and sign the note | local checks pass against the forged key datum; against the stored key datum: `key anchor datum differs from the stored one` |
| one bit flipped in the sealed key anchor or release package | both repaired (216 and 850 blocks) |

| Claim | Label | Reason |
| --- | --- | --- |
| A release names the key active at its release | `exact` | releases 1 and 4 verify; a wrong release is refused |
| An old release stays valid after a rotation | `exact` | release 1 verifies with the old key |
| A new key must be announced by the old key | `exact` | a forged note fails under the old key |
| A note replay and a range edit are caught | `exact` | the replay fails the signature; the edit makes note and key disagree |
| The first key of a chain is trusted through the stored key datum | `exact` | a forged root passes locally; the stored datum differs |
| A stolen old key is harmless after rotation | `no` | a stolen key can sign a rotation note and hand authority to a new key |
| The signer is alice the person | `rhyme` | unchanged from REAL-748 |
| The choice is right | `no` | unchanged from REAL-746 |

A rotation costs 1242 sealed bytes in the key anchor once (two keys and one
note for alice). The release number adds 12 raw bytes to each package.
Rotation works by release number, not by time, and the release number is
inside the signed bytes. The first key and the stored key datum stay the
root of trust. A stolen key can rotate before the owner acts; a revocation
list outside the signed chain is the next open idea.

## REAL-751: revocation outside the rotation chain

`tools/revocation_identity.py` closes rank 1 of the idea map. In REAL-750 a
rotation note is signed by the old key, so a stolen old key can rotate to
the thief's key. This tool adds a recovery root key and a revocation list
inside the same sealed key anchor:

- `roots`: `{"root": public key}`. The root key is trusted through the
  stored key datum, like the first key of each chain;
- `revoked`: one note per retired key, `{actor, key, from, by, sig}`,
  signed by the root key over `{actor, key, from, by}`;
- `rotation`: a note is signed by the old key (`by = "old"`) or by the root
  key (`by = "root"`). The note covers `{actor, old, new, from}`.

Rules:

- a rotation note signed by the old key is refused when that old key is
  revoked at the note's `from` release or earlier;
- a rotation note signed by the root key is accepted for any chain; the old
  key fingerprint and the chain order are still checked;
- a release signed by a key revoked at its release is refused;
- a release before the revocation release still verifies with the old key.

| Item | Value |
| --- | --- |
| ledger anchor datum | `3b7545c3…` |
| base key anchor (alice 1 key, bob 1 key) | 596 raw, 684 sealed bytes |
| owner key anchor | 2600 raw, 2934 sealed bytes |
| revocation note | 303 raw bytes, 256 hex chars of signature |
| thief key anchor (no revocation) | 1726 raw, 1953 sealed bytes |
| closed anchor (same note, with revocation) | 2599 raw, 2934 sealed bytes |
| release 4 package | 6786 raw, 7650 sealed bytes |

Key datums and the package datum change on each run (fresh keys).

| Test | Result |
| --- | --- |
| owner release 1 by alice's first key (before revocation) | none |
| owner release 4 by alice's recovery key (root-signed note) | none |
| owner release 4 by alice's first key | `key of alice is not active at release 4 (key from release 1)` |
| owner release 3 by alice's first key (at the revocation release) | the same not-active message (selftest) |
| theft, no revocation list: stolen key signs a note to the thief's key from release 3 | rotation check none; release 4 by the thief's key none (the REAL-750 hole) |
| theft, with the revocation list | `rotation note for alice uses a key revoked from release 3` (rotation check and release) |
| replay: point the revocation at alice's new key, keep the signature | `bad revocation signature for alice` |
| revocation for a key not in the chain (bob, thief key) | `revocation names a key not in the anchor for bob` |
| old-key note at the revocation release, signed correctly by the old key | `rotation note for alice uses a key revoked from release 3` |
| root swap: thief's key in the root slot, root-signed recovery note | local checks pass against the forged key datum; against the stored key datum: `key anchor datum differs from the stored one` |
| one bit flipped in the sealed owner anchor or release package | both repaired (326 and 850 blocks) |

| Claim | Label | Reason |
| --- | --- | --- |
| A revoked old key cannot rotate at or after the revocation release | `exact` | the root-signed owner anchor verifies; the thief's note fails |
| A release before the revocation release stays valid | `exact` | release 1 by the first key verifies |
| A recovery rotation signed by the root key is accepted | `exact` | release 4 by alice's recovery key verifies |
| Revocation and recovery notes cannot be edited or replayed | `exact` | a changed revoked key fails the root signature; a wrong actor is named |
| A stolen root key is harmless | `no` | a root-signed recovery note passes every local check; only the stored key datum catches a rewritten root |
| The signer is alice the person | `rhyme` | unchanged from REAL-748 |
| The choice is right | `no` | unchanged from REAL-746 |

Cost: the revocation list and the root key add to the sealed key anchor. The
owner anchor is 2600 raw / 2934 sealed bytes against 596 raw / 684 sealed for
the one-key base. The revocation note itself is 303 raw bytes. A release
package stays at 6786 raw bytes. The root key is the single point of trust:
only the stored key datum anchors it. A quorum of root keys is the next
open idea.

## REAL-752: threshold recovery with k of n root keys

`tools/quorum_identity.py` closes rank 1 of the idea map. In REAL-751 one
root key signs a revocation or a recovery rotation, so one stolen root key
can act. This tool replaces the single root key with a set of root keys and
a threshold in the sealed key anchor:

- `roots`: `{"r1": pub, "r2": pub, "r3": pub}`;
- `threshold`: 2 (k of n);
- `revoked`: `{actor, key, from, by: "root", signers: {name: sig}}`;
- `rotation`: a root note `{actor, old, new, from, by: "root",
  signers: ...}` or an old-key note as in REAL-750/751.

A root action is valid when at least `threshold` distinct root names have a
valid signature over the same body. Unknown root names and bad signatures
are named. Old-key notes work as before.

| Item | Value |
| --- | --- |
| ledger anchor datum | `3b7545c3…` |
| single root key anchor (1 of 1) | 2634 raw, 2979 sealed bytes |
| quorum anchor (2 of 3 roots: r1, r2, r3) | 3722 raw, 4203 sealed bytes (+1088 raw, +1224 sealed) |
| release 4 package | 6786 raw, 7650 sealed bytes (same as REAL-751) |
| root signatures per action | two, one per signer |

Key datums and the package datum change on each run (fresh keys).

| Test | Result |
| --- | --- |
| owner anchor, 2 of 3 signatures (r1, r2) | release 1 by alice0 and release 4 by alice1 verify; release 4 by alice0: `key of alice is not active at release 4 (key from release 1)` |
| one signer only (r1) | `recovery note for alice has 1 of 2 required root signatures`; `revocation for alice has 1 of 2 required root signatures` |
| forged second signer (r1 signs, a forger signs as r2) | `bad root signature from r2 in recovery note for alice`, then 1 of 2 required |
| unknown root name r4 | `unknown root signer r4 in recovery note for alice`, then 1 of 2 required |
| one stolen root key (r1) tries to rotate to the thief's key and revoke alice1 | 1 of 2 required for the rotation note and for the revocation |
| threshold rewrite (2 to 1, r1 only) | local check passes against the rewritten key datum; against the stored key datum: `key anchor datum differs from the stored one` |
| two stolen root keys (r1, r2) build a full anchor and a release 4 by the thief's key | local check passes against the thief's key datum; against the stored key datum: `key anchor datum differs from the stored one` |
| one bit flipped in the sealed quorum anchor or release package | both repaired (467 and 850 blocks) |

| Claim | Label | Reason |
| --- | --- | --- |
| Two of three root keys can revoke a key and install a recovery key | `exact` | release 1 and release 4 verify; release 4 by the old key fails |
| One root key cannot revoke or rotate | `exact` | 1 of 2 required for both actions |
| A forged or unknown root signer is named | `exact` | bad and unknown signers are named; the count is 1 of 2 |
| The threshold is part of the sealed key anchor | `exact` | a rewrite to 1 passes locally and fails the stored key datum |
| Two stolen root keys are harmless | `no` | two signers build a full anchor; only the stored key datum catches it |
| The signer is alice the person | `rhyme` | unchanged from REAL-748 |
| The choice is right | `no` | unchanged from REAL-746 |

Cost: the root set (three keys) and two root signatures replace one root key
and one signature. The quorum anchor is 3722 raw / 4203 sealed bytes against
2634 raw / 2979 sealed for the 1-of-1 root anchor (+1224 sealed). A release
package is unchanged because root signatures live in the key anchor, not in
the package. A quorum of two root keys still acts: 2 of 3 stops one stolen
key, not two.

## REAL-753: audit of the C codec against SPEC.md

`tools/c_audit_identity.py` closes rank 1 of the idea map. REAL-749 showed
the implementation matches the SPEC.md linear map on 366 blocks. This tool
audits the C side directly, without a compiler: it parses the tables, reads
the 64-bit functions, and checks the generator claim.

| Table in `src/ecc64_tables.h` | Rows | Entries | Mismatches |
| --- | --- | --- | --- |
| `ecc64_enc_lo` | 16 | 256 | 0 |
| `ecc64_enc_hi` | 16 | 256 | 0 |
| `ecc64_syndrome` | 18 | 288 | 0 |
| `ecc64_data` | 18 | 288 | 0 |
| total | - | 1088 | 0 |

Each entry is recomputed from the XOR equations of `SPEC.md`: the codeword
contribution of one data bit for the encode tables, the XOR of positions
1..71 for the syndrome table (position 72 adds nothing), and the data bit at
each non-check position for the data table.

The 64-bit functions in `src/ecc.c` are read as text. Thirteen rule
statements are searched in the function region and each appears the wanted
number of times: 4-bit nibble extraction (encode once, decode twice), XOR of
the low, high, syndrome and data tables, little-endian store, the 9th byte,
the 9-byte parity fold, the parity call, the reject rule
(`!overall_odd || syndrome > 71u`), the bit flip (`syndrome - 1`), and the
bit 72 flip.

| Check on the compiled library | Result |
| --- | --- |
| 256 single-nibble blocks and 500 hashed blocks | encode equals the spec map 756 of 756 |
| one flipped bit (rotating position) in each encoded block | repair 756 of 756 |
| all pairs on the zero codeword | refuse 2556 of 2556 |

**Finding.** The table header starts with
`/* Generated by tools/gen_tables.py. Do not edit by hand. */`. The file
`tools/gen_tables.py` has 43 lines and emits no tables: it prints only
`ECC64_CODE_BITS` and a comment. The header cannot be rebuilt from the
present generator. The audit recomputes the entries from `SPEC.md` instead.

REAL-755 later rebuilt the generator. The finding above stays as the
record of REAL-753.

| Claim | Label | Reason |
| --- | --- | --- |
| The four tables equal the SPEC.md equations | `exact` | 1088 of 1088 entries |
| The C functions carry the table XOR and the table decode rule | `exact` as a text reading | 13 of 13 statements match the wanted count |
| The compiled library encodes like the spec map | `exact` for 756 blocks | 256 single nibble, 500 hashed |
| The tables can be rebuilt from `tools/gen_tables.py` | `no` at REAL-753 | the generator was a stub of 43 lines; REAL-755 rebuilt it |
| The compiled binary equals the spec for all 2^64 blocks | `rhyme` | tables exact and 756 blocks measured; a build difference is not excluded |

The tool needs no compiler. It reads `src/ecc64_tables.h`, `src/ecc.c` and
`tools/gen_tables.py`, and calls the Python binding for the library checks.

## REAL-754: root set rotation by a quorum of the old roots

`tools/root_rotation_identity.py` closes rank 1 of the idea map. In REAL-752
the root set is fixed in the sealed key anchor: no root key can retire and
no new root can join. This tool adds root change notes to the same anchor:

```
root_changes  [{from, old, new, threshold, signers}]
              old      names of the active root set
              new      the next root set
              signers  {name: sig} by k of the old roots
```

A change note is checked against the set that it retires: the `old` names
must equal the active set, and k of that set must sign, where k is its
threshold. A root action (recovery note, revocation, or a later change) is
checked against the set that is active at its own `from` release. A root
that is no longer active is named, and its signature does not count.

| Object | Size |
| --- | --- |
| base anchor (3 roots, 2 keys, no change) | 1460 raw, 1656 sealed bytes |
| owner anchor (root change from release 3, recovery note from 5) | 4345 raw, 4905 sealed bytes (+2885 raw, +3249 sealed) |
| root change note | 908 raw bytes, two signatures (512 hex chars) |
| release 5 package | 6786 raw, 7650 sealed bytes (same as REAL-751 and REAL-752) |

Key datums change on each run (fresh keys). Sizes do not change.

| Test | Result |
| --- | --- |
| owner anchor: release 1 by alice0, release 5 by alice1 (note signed by s1, s2) | both verify; release 5 by alice0: `key of alice is not active at release 5 (key from release 1)` |
| change signed by one old root (r1) | `root change 0 has 1 of 2 required root signatures` |
| forged second signer (r1 signs, a forger signs as r2) | `bad root signature from r2 in root change 0`, then 1 of 2 required |
| edited old-name list (`old` says r1, r2) | `root change 0 names old roots r1,r2, active set is r1,r2,r3` |
| unknown signer r9 | `unknown root signer r9 in root change 0`, then 1 of 2 required |
| new set with threshold 4 of 3 keys | `root change 0 has a bad new root set` |
| recovery note from release 5 signed by the old roots r1, r2 | `root r1 is not active at release 5 ...`, `root r2 ...`, then `recovery note for alice has 0 of 2 required root signatures` |
| second change from release 6 signed by r1, r2 | both named as not active at release 6; 0 of 2 required |
| second change from release 6 signed by s1, s2 | no problem; the set from release 6 is t1 |
| second change with release 3 (not after the first) | `root change 1 has release 3 after 3` |
| stolen quorum (r1, r2) changes the roots to the thief's key and signs release 5 | local check passes against the thief's key datum; against the stored key datum: `key anchor datum differs from the stored one` |
| one bit flipped in the sealed owner anchor or release package | both repaired (545 and 850 blocks) |

| Claim | Label | Reason |
| --- | --- | --- |
| A quorum of the old roots can change the root set | `exact` | the change verifies; release 1 and release 5 verify |
| One old root cannot change the set | `exact` | 1 of 2 required |
| An old root cannot act after the change | `exact` | its signature is named and does not count at release 5 and 6 |
| A change from the new roots is accepted | `exact` | the second change from release 6 verifies |
| A stolen quorum is harmless | `no` | it builds a full anchor; only the stored key datum catches it |
| The first trust in the roots | `rhyme` | unchanged from REAL-751 and REAL-752 |
| The signer is alice the person | `rhyme` | unchanged from REAL-748 |

Cost: the old set, the new set (three keys each) and two signatures per
change. The owner anchor grows by 2885 raw and 3249 sealed bytes, most of it
the six public keys. A release package does not change: root signatures and
changes live in the key anchor. A quorum of the old roots can rewrite the
set, so the stored key datum stays the final check.

## REAL-755: rebuild the table generator and check its output

`tools/generator_identity.py` closes rank 1 of the idea map. REAL-753 found
that `src/ecc64_tables.h` says it is generated, but `tools/gen_tables.py`
printed only two lines. This tool follows the repair.

`tools/gen_tables.py` now computes the four tables from the SPEC.md
equations and prints the whole header. For each data bit it builds the
72-bit codeword: the data bit at its position, the check bits for each set
bit of the position, and the overall parity bit. Each table entry is the XOR
of the contributions of the set bits of one nibble, so the code stays
linear. The script has a `--check` mode that compares its output with
`src/ecc64_tables.h` and exits 1 on a difference.

| Check | Result |
| --- | --- |
| generator output against `src/ecc64_tables.h` | equal byte for byte: 16731 bytes, one datum `b16f26b1...` |
| four tables against an independent SPEC.md recompute | 1088 entries, 0 mismatches |
| one edited entry in the header text | 1 mismatch, named: `ecc64_enc_lo[1][0] has 0x1, want 0x0` |
| an inserted comment line | 1088 entries still equal; text and datum differ, so the datum is the check on the file |
| generator with the overall parity bit removed | 128 mismatches: the check also sees a broken spec |
| two runs of the generator | equal text and equal datum |
| `python3 tools/gen_tables.py --check` | exit 0 |

| Claim | Label | Reason |
| --- | --- | --- |
| `tools/gen_tables.py` prints the four tables | `exact` | the output parses as four tables of the stated shape |
| The header equals the generator output | `exact` | 16731 bytes, one datum |
| The tables equal the SPEC.md equations | `exact` | 1088 of 1088 entries from an independent recompute |
| An edited file is caught | `exact` | an edited value and an edited comment line both fail |
| The generator is right for every possible table | `rhyme` | it is checked against the SPEC.md text only |
| The build uses the new header | `rhyme` | no compiler was run here |

Cost: the generator is 136 lines and prints 16731 bytes. It needs no
library outside the Python standard library. The table check reuses
`c_audit_identity.py` for the independent recompute, and `c_audit_identity.py`
now reports that the generator matches the header.

## REAL-756: build the C code and test the binary

`tools/compiled_identity.py` closes the first open limit of the map. REAL-755
made the table generator print the header exactly, but no compiler ran. This
tool compiles `src/ecc.c` with a small harness and tests the binary. The
build goes to a temporary directory; no file in the repository is written.

| Step | Result |
| --- | --- |
| header against the generator | equal, 16731 bytes |
| build | `cc -O2 -std=c99 -Wall -Wextra`, harness plus `src/ecc.c` |
| four compiled table hashes (FNV-1a of the table bytes) | all four equal the header and the generator |
| 4352 blocks (256 single nibble, 4096 splitmix64) | 9-byte codewords equal the Python binding 4352 of 4352 |
| one flipped bit in each block, position `i mod 72` | value returned, `corrected = 1`, and position `bit + 1`: 4352 of 4352 |
| two flipped bits in each block | refused 4352 of 4352 |
| all 2556 pairs on the zero codeword | refused 2556 of 2556 |
| `SPEC.md` (9691 bytes) through the raw buffer API | encoded bytes equal the binding; decoded bytes equal the binding and hold the file; bad index 0 |
| a copy of the header with one edited entry | the compiled `ecc64_enc_lo` hash differs, so a build sees a header that does not match the generator |

The table hash is needed because an edit can pass an XOR sum: the XOR of all
entries of each table is zero. The hash of the bytes changes for any single
edited entry.

| Claim | Label | Reason |
| --- | --- | --- |
| The compiled binary encodes like the spec map | `exact` on 4352 blocks | every codeword equals the binding |
| The compiled binary repairs one flipped bit | `exact` on 4352 blocks | value, flag and position all match |
| The compiled binary refuses two flipped bits | `exact` on 4352 blocks and 2556 zero pairs | every case refused |
| The binary holds the generated header | `exact` | four table hashes equal the header |
| A build catches a header that differs from the generator | `exact` | one edited entry gives a different table hash |
| The binary equals the spec for all 2^64 blocks | `rhyme` | a sample of 4352 blocks was measured |
| The binary has no undefined behaviour in every build | `rhyme` | one compiler, one machine, no sanitizer |

Cost: two builds, about 0.2 s each, and about 2 s for the tests. The tool
needs a C compiler (`cc` or `gcc`). If neither is present, it stops with a
clear message.

## REAL-757: separate failure domain for the outside datum

`tools/outside_domain_identity.py` closes the "separate failure domain for
the outside datum" idea from the map. The outside datum (the anchor) must
not share a failure domain with the tree. This tool labels every link in
the 5-node triple lineage by domain and shows what survives when one domain
fails while the other stays intact.

| Domain | Links or claims | Count |
| --- | --- | --- |
| tree (independent) | parent links that verify from the record alone | 6 |
| outside (dependent) | count, root, shape header (nodes, edges, 5 parents), anchor datum | 10 |

| Case | Tree domain | Outside domain |
| --- | --- | --- |
| clean (outside datum present) | none | none |
| outside datum absent | none | skipped; 10 claims unverified |
| drop one parent link at the merge node, outside datum present | silent (node check) | parent count, child count, edge count, root |
| one hex char changed in the stored outside datum, tree intact | none | stored datum differs from rebuilt |
| one bit flipped in each sealed byte range | repaired if 1 bit | repaired if 1 bit; ranges are disjoint |

The two sealed byte ranges are disjoint: the tree sealed file is 5607 bytes
and the outside sealed file is 207 bytes. A fault in one does not edit the
other. The tree links (6 parent links) verify without the outside datum.
The outside claims (10) are named only when the outside datum is present.

| Claim | Label | Reason |
| --- | --- | --- |
| Tree links verify without the outside datum | `exact` | 6 of 6 parent links checked |
| Outside claims are named when the outside datum is present | `exact` | count, root, shape, and anchor datum checked |
| A dropped parent link is silent to the tree check | `exact` | node check returns none |
| A tampered outside datum is caught by the stored datum | `exact` | stored datum differs |
| The two domains are disjoint byte ranges | `exact` | sealed files differ and sizes differ |
| The outside datum survives a fault in the tree | `rhyme` | only the stored datum catches a tree fault, and only if it is kept elsewhere |
| The outside datum itself is correct | `no` | no tool proves the first trust in the roots |

Cost: about 0.1 s. No compiler or network is needed.

## REAL-758: base choice node for a criss-cross merge

`tools/base_choice_identity.py` closes the criss-cross gap (REAL-741): a
criss-cross has two lowest common ancestors, and two bases give two
different merge results. Today nothing records which base was chosen.
This tool adds a base choice node that names the chosen base and the
resulting merged system.

| Case | Result |
| --- | --- |
| bases | a criss-cross has two lowest common ancestors: A1 and B1 |
| base A1 | three-way merge gives c = b"charlie-3" |
| base B1 | three-way merge gives c = b"charlie-2" |
| results | the two merged systems differ |
| choice node | stores base id, choice, basis, and the merged record |
| node check | passes on a clean base choice lineage |
| base change | changing the base field passes the node check alone |
| outside datum | a changed base with a new datum gives a new sealed datum |
| fault | one bit flipped in the sealed lineage repairs |

The node is exact for its own record. The record says what was chosen,
not that the choice was right. A base is a decision, like a tie.

## REAL-759: several branch tips under one anchor

`tools/tip_anchor_identity.py` seals several branch tips under one outside
anchor. A real history has more than one current tip. Each tip carries its
own sealed lineage from the root. One outside record seals the sorted set of
tip datums, and its datum names the set.

| Case | Result |
| --- | --- |
| tips | two branch tips TA and TB, each a node with no child |
| lineage | each tip has a sealed lineage from the root (root, branch, tip) |
| node check | the full history verifies clean |
| anchor | one record seals the sorted set of tip datums |
| drop | removing one tip changes the anchor datum; the tip lineage still verifies |
| swap | replacing one tip datum changes the anchor datum |
| fault | one bit flipped in the sealed anchor repairs |
| limit | the anchor names the set, not that each tip is honest |

The anchor names the set. A dropped or swapped tip changes the anchor
 datum. A tip that was never in the set is not named.

## REAL-760: checkpoint at every step

`tools/checkpoint_identity.py` measures the cost of a checkpoint at every
step. On an 8-node lineage, sealing one file for the whole lineage is the
baseline. Sealing a checkpoint for every prefix costs 348.33% extra sealed
bytes, because each checkpoint re-seals its whole prefix. That is a full
re-seal, not a delta. Dropping the last checkpoint leaves a one-node gap
that only the final anchor covers. Each checkpoint is exact for its prefix,
and a 1-bit flip in a checkpoint repairs.

| Case | Result |
| --- | --- |
| baseline | one sealed file for the whole 8-node lineage |
| every | one checkpoint per prefix (8 checkpoints) |
| cost | 348.33% extra sealed bytes over the baseline |
| note | full re-seal of each prefix, not a delta |
| loss | dropping the last checkpoint leaves a one-node gap |
| fault | one bit flipped in a checkpoint repairs |
| limit | cost is a measured byte count, not a proof of safety |

## REAL-761: Merkle path for a parent, child, or range

`tools/merkle_path_identity.py` builds a binary Merkle tree over 8 leaves
and records three proofs against one root:

| Case | Result |
| --- | --- |
| tree | 8 leaves, 4 levels, one root |
| parent | proof for one leaf: 3 siblings, 96 bytes, verifies |
| child | proof for one internal node: 2 siblings, 64 bytes, verifies |
| range | proof for 4 leaves: 10 sibling entries dedup vs 12 individual, 320 vs 384 bytes, saves 64 bytes |
| fault | one sibling replaced with zeros fails verification |
| limit | a proof shows membership, not order beyond the tree shape |

Each proof recomputes the root. Sharing siblings across a range lowers
the byte cost.

## REAL-762: archive the pruned prefix under its own anchor

`tools/archive_prefix_identity.py` archives the pruned prefix of a line
under its own sealed file and anchor. On an 8-node lineage, pruning the
first 3 nodes leaves 5 active nodes. The prefix verifies alone. The active
line has one dangling parent (its first node's parent is in the archive).
Prefix + active rebuild the full lineage and its datum. Losing the archive
loses the prefix check. The archive + active cost 9486 sealed bytes vs
9459 for the full line. A 1-bit flip in the archive repairs.

| Case | Result |
| --- | --- |
| full | one sealed file for the whole 8-node lineage (9459 bytes) |
| prune | drop the first 3 nodes; 5 active nodes remain |
| archive | the pruned prefix sealed on its own (verifies alone) |
| active | the remaining nodes sealed on their own (one dangling parent) |
| rebuild | prefix + active reconstruct the full lineage and datum |
| loss | archive lost -> prefix unverified |
| cost | archive + active = 9486 bytes vs 9459 full |
| fault | one bit flipped in the archive repairs |

## REAL-763: two structures from the same decisions (tree + chain)

`tools/two_structure_identity.py` seals two structures from one set of
decisions. A tree records parents. A chain records order. Both carry the
same set of node datums. The tree checks parents; the chain checks order.
Each checks one thing. The cost is about double. Dropping a parent link
changes the tree datum only; dropping an order entry changes the chain
datum only. A 1-bit flip in the tree repairs.

| Case | Result |
| --- | --- |
| set | 8 node datums shared by both structures |
| tree | sealed record of nodes with parent links |
| chain | sealed record of the same datums in order |
| same | both carry the same set of datums |
| cost | tree bytes + chain bytes (about double) |
| tree cut | dropping one parent link changes the tree datum only |
| chain cut | dropping one order entry changes the chain datum only |
| fault | one bit flipped in the sealed tree repairs |
| limit | each structure checks one thing; neither checks the other |

## REAL-764: policy check for why beside the record

`tools/policy_check_identity.py` checks a rule on the stored basis, stored
beside the record. A record says what was chosen. A policy beside it says
why. The policy is not inside the record, so it does not change the node
datum. It proves the rule, not that the choice was right. Policy passes
for bases B and new, fails for A (under a rule that forbids A). A basis
change keeps the node exact but fails the policy. The outside datum still
catches a changed record.

| Case | Result |
| --- | --- |
| record | node is exact for its own record |
| basis | where each chosen value came from: A, B, or new |
| policy | a rule on the basis, stored beside the record |
| pass | bases B and new pass; basis A fails |
| rhyme | policy proves the rule, not that the choice was right |
| anchor | outside datum catches a changed record or basis |

## REAL-765: generalize the merge to N branches

`tools/n_branch_merge_identity.py` uses one rule for N sides. Union of all
keys; a name conflicts if two sides disagree. The basis names the subset of
sides a chosen value came from, or "new". On N from 2 to 6, conflict count grows with the sides. For N=3 there are 3 conflicts (s0..s2) and decision size 3.
The merge node records the chosen system and its basis. The node is exact
for its record. A 1-bit flip in the sealed lineage repairs.

| Case | Result |
| --- | --- |
| sides | N branch systems, each with N shared s_j and a unique x_i |
| rule | union of all keys; conflict if values differ |
| conflict | names with more than one distinct value |
| decision | one choice per conflict; size = conflict count |
| basis | subset of side indices, or "new" |
| growth | conflict count and decision size as N grows 2 to 6 |
| node | merge node records chosen system and basis |
| fault | one bit flipped in the sealed lineage repairs |

## REAL-766: redundant copies with a vote

`tools/redundant_vote_identity.py` stores N copies of one sealed lineage.
Each copy is repaired on its own. The copies then vote on the repaired
result. A majority wins. On 3 copies (exact, 1-bit flip, changed
component) the vote is 2 of 3 and is accepted. With 2 changed copies there
is no majority. Cost is about 3x. A 1-bit flip in one copy repairs. A
shared fault fools every copy.

| Case | Result |
| --- | --- |
| truth | one sealed lineage file (reference) |
| copies | 3 sealed copies (exact, 1-bit flip, changed component) |
| repair | each copy decoded and checked against its datum |
| vote | 2 of 3 agree -> accepted |
| refuse | 2 changed copies -> no majority |
| cost | 3 copies = 3x bytes vs 1 |
| fault | 1-bit flip in one copy repairs |
| limit | assumes independent faults; a shared fault fools every copy |

## REAL-767: Merkle prefix multi-proof for outside claims

`tools/merkle_prefix_identity.py` builds a Merkle tree over 8 outside
claims and records a multi-proof for a prefix of them. A prefix of 4
claims uses deduplicated sibling entries and saves 160 bytes over 4
individual proofs. A prefix of 6 dedups further. Every claim in the prefix
verifies against the root. A zeroed sibling fails. The proof shows
membership, not that each claim is true.

| Case | Result |
| --- | --- |
| claims | 8 outside claims, one leaf each |
| tree | binary Merkle tree, one root |
| prefix 4 | deduplicated proof, saves 160 bytes vs individual |
| prefix 6 | further deduplication |
| verify | every claim in the prefix recomputes the root |
| fault | one zeroed sibling fails |
| limit | shows membership, not truth of each claim |

## REAL-768: reason string beside the policy check

`tools/reason_string_identity.py` stores a human-readable reason string
beside the policy check. The reason is not in the record, so it does not
change the node datum. It is checked for presence and for a minimum length
(8 chars). A missing or short reason fails. Changing the reason does not
change the node datum. The reason explains the rule; it does not prove the
choice was right.

| Case | Result |
| --- | --- |
| policy | rule on the stored basis, stored beside the record |
| reason | human-readable string beside the policy |
| present | missing or empty reason fails |
| length | reason shorter than 8 chars fails |
| rhyme | reason explains the rule, not the choice |
| anchor | outside datum catches a changed record |

## REAL-769: rotation walk end to end

`tools/rotation_walk_identity.py` walks a full key rotation chain in one
pass. It builds releases 1..4, finds the active key per release, verifies
each release signature, and checks rotation and revocation notes. A clean
chain passes all 4 releases. A release signed by a revoked key fails. A
forged root anchor passes locally but fails against the stored key datum.
One flip in the sealed key anchor repairs.

| Case | Result |
| --- | --- |
| chain | releases 1..4, alice rotates at release 3 |
| walk | active key, signature, notes, revocations per release |
| clean | all 4 releases pass |
| revoked | release 3 by the old key fails |
| forged root | passes locally, fails against stored datum |
| fault | one flip in the sealed key anchor repairs |

## REAL-770: cost meter for repairs

`tools/cost_meter_identity.py` records three cost parts per repair: bytes
read, bytes written, and calls made. On an 8-node lineage, a full rebuild
costs 13792 units, while a path repair of one node costs 6896 units. The
path method is cheaper. A 1-bit flip in the sealed lineage repairs. Cost
is estimated, not measured on real hardware.

| Case | Result |
| --- | --- |
| lineage | 8 nodes, one sealed datum |
| full | rebuild all nodes: 13792 units |
| path | rebuild one node and its path: 6896 units |
| compare | path cheaper than full |
| fault | one bit flipped in the sealed lineage repairs |
| limit | cost is estimated, not measured |

## REAL-771: quiet window for noise

`tools/quiet_window_identity.py` collapses repeated identical observations
of the same problem inside one time window into one entry with a repeat
count. On a 9-observation stream the rows fall from 9 to 4 (56%
reduction). Distinct problem classes are preserved. A window of 1 second
collapses nothing. An empty or single observation is handled.

| Case | Result |
| --- | --- |
| stream | 9 observations, window 30 s |
| collapse | repeats inside the window collapse |
| reduction | 9 rows -> 4 rows (56%) |
| fidelity | distinct problem classes preserved |
| small window | no collapse |
| edge | empty and single handled |

## REAL-772: interruption counter for human touches

`tools/interruption_counter_identity.py` counts human touches per closed
case and tags each extra touch by cause. On a sample of 5 low-risk cases,
80% have at most one human touch. Extra touches are tagged (missing info,
approval, review, sign-off). Empty cases and missing causes are handled.

| Case | Result |
| --- | --- |
| cases | 6 cases, 5 low risk |
| count | human touches per case |
| extra | touches after the first, tagged by cause |
| tags | missing info, approval, review, sign-off |
| low-risk | 80% have at most one human touch |
| edge | empty and missing cause handled |

## REAL-773: cost-noise ranker for open items

`tools/cost_noise_rank_identity.py` scores open repair items as estimated
cost divided by actionable signals. A high score means the item costs a lot
and says little. On a 5-item sample the top 3 items cover 75% of rows.
An item with zero signals scores infinity and ranks first. Empty lists and
single items are handled.

| Case | Result |
| --- | --- |
| items | 5 open items |
| score | cost / actionable signals |
| rank | highest score first |
| coverage | top 3 cover 75% of rows |
| zero signals | scores infinity, ranks first |
| edge | empty and single handled |

## REAL-774: fix-lifetime tracker

`tools/fix_lifetime_identity.py` reports days from receipt to recurrence per
problem class. On a 7-repair sample, class A holds 25 days on average, B 30
days, C 97 days. Two repairs relapse inside 30 days. Open repairs are
excluded from the mean. Empty input is handled.

| Case | Result |
| --- | --- |
| repairs | 7 repairs, 3 classes |
| days held | recurrence minus receipt |
| mean | average per class (open excluded) |
| relapse | recurrence inside 30 days |
| result | A=25 days, B=30 days, C=97 days; 2 relapses |
| edge | open and empty handled |

## REAL-775: forge quote for identity documents

`tools/forge_quote_identity.py` tabulates advertised and produced prices
for forged identity documents from public studies. Ten quotes across four
sources (AIC 2019, Home Affairs pilot, Europol, Lee & Holt). Cheapest is
$20 (falsified bank statement); priciest is $30,000 (legitimately issued
with fraud details). Each row carries source, year and a quoted/produced
flag. Rows filter by document, kind and source.

| Case | Result |
| --- | --- |
| quotes | 10 rows, 4 sources |
| cheapest | $20 falsified bank statement (AIC 2019) |
| priciest | $30,000 legitimately issued (Home Affairs) |
| filter | by document, kind, source |
| limit | estimates from dated studies, not live markets |

## REAL-776: timestamp binding for claims

`tools/timestamp_bind_identity.py` checks that the signing time sits inside
the signed bytes. A time outside the signature can be stripped, swapped or
re-stamped. Two claims agree or disagree on time. A freshness nonce stops
replay of a signing request.

| Case | Result |
| --- | --- |
| inside signature | verify holds; tampering time breaks it |
| outside signature | verify holds; tampering time does not break it |
| agree | two claims share one signing time |
| disagree | two claims with different signing times |
| nonce | first use allowed; replay rejected |

## REAL-777: key custody for signing keys

`tools/key_custody_identity.py` models key holders. A key is issued to a
holder, can be revoked, and is live only if issued and not revoked. A
signature verifies only if the key is live and held by the expected party.
Revoked keys cannot sign and do not verify.

| Case | Result |
| --- | --- |
| issue | new key bound to a holder |
| revoke | key becomes not live |
| live | issued and not revoked |
| sign | None if the key is not live |
| verify | live key and right holder only |

## REAL-778: coercion scope for signature checks

`tools/coercion_scope_identity.py` lists attacks a signature cannot see:
coerced signer, staged scene, photo of a photo, sub-sensor tampering and
a compromised signing service. Three attacks are in scope (stolen key,
replay, backdated timestamp). The tool states the assurance level plainly.

| Case | Result |
| --- | --- |
| in scope | 3 attacks signature can detect |
| out of scope | 5 attacks signature cannot detect |
| check | each in-scope attack names a control |
| honest | a signature proves origin and integrity only |

## REAL-779: evidence sub-record for claims

`tools/evidence_subrecord_identity.py` adds an evidence object to a claim.
Evidence carries a type (required), an optional source id, and check
details (check_id and time). A claim with evidence is distinguishable from
one without.

| Case | Result |
| --- | --- |
| make | evidence with type, id, checks |
| valid | type must be one of four known types |
| attach | refused if evidence is invalid |
| has | true only if evidence is present and valid |

## REAL-780: provenance envelope for claims

`tools/provenance_envelope_identity.py` wraps a claim with attestor, key
id, signature, action/captured/written times, and an optional delegation
chain. The envelope is valid only if attestor, key and signature are
present. Times must be in non-decreasing order.

| Case | Result |
| --- | --- |
| envelope | attestor, key, sig, times, delegation |
| valid | requires attestor, key, sig, claim |
| delegation | optional list of credential refs |
| time order | action <= captured <= written |

## REAL-781: lifecycle audit for status changes

`tools/lifecycle_audit_identity.py` records each status transition with a
reason code, an actor, and a hash chain (seq, prev_hash, hash). The chain
is valid only if every entry links to the previous one. A missing seq is
reported as a gap. Tampering breaks the chain.

| Case | Result |
| --- | --- |
| append | linked entry with seq and hash |
| chain_ok | true only if all links hold |
| has_gap | true if a seq is missing |
| tamper | changing a field breaks chain_ok |

## REAL-782: rollback raid on repaired state

`tools/rollback_raid_identity.py` models a state log with timestamps and
hashes. An in-place edit (backdate) breaks the chain. A compensation
entry keeps the chain valid. Repair should be a new entry, not an edit.

| Case | Result |
| --- | --- |
| append | new state linked to previous |
| backdate | rewrite in place breaks chain |
| compensate | new entry keeps chain valid |
| chain_ok | recomputes hashes and links |

## REAL-783: takedown map for identity removal

`tools/takedown_map_identity.py` maps actors to the actions they may take
on an identity: suppress, revoke, erase. Only the court may erase in this
model. The attacker has no powers. Suppression is not revocation.

| Case | Result |
| --- | --- |
| permissions | per actor set of actions |
| attacker | no powers |
| court | suppress, revoke, erase |
| erase | requires court authority |

## REAL-784: wait time for identity repair

`tools/wait_time_identity.py` sums human minutes across repair steps and
compares the total to a patience window. It finds the longest step and
can drop steps below a threshold.

| Case | Result |
| --- | --- |
| total | sum of step minutes |
| within | total <= window |
| longest | step with most minutes |
| reduce | drop steps under threshold |

## REAL-785: UID coverage for replay rows and tool calls

`tools/uid_coverage_identity.py` audits a fixture for unbound replay rows,
duplicate occurrence UIDs and tool calls with no UID. It reports coverage
and orphan row UIDs.

| Case | Result |
| --- | --- |
| unbound | rows with no occurrence uid |
| duplicate | uids used by more than one row |
| missing | tool calls with no uid |
| coverage | fraction of rows that are bound |

## REAL-786: commit-proof lint

`tools/commit_proof_lint_identity.py` lints a proof object for required
fields: version, digest, descriptor, binding. It checks version against
known values and digest format (64 hex chars).

| Case | Result |
| --- | --- |
| required | version, digest, descriptor, binding |
| version | must be 1 or 2 |
| digest | 64 hex chars |
| valid | lint returns no errors |

## REAL-787: rotation lineage for session chains

`tools/rotation_lineage_identity.py` audits sessions for missing parents,
placeholder ids and DAG coverage from the root. A session with no parent
is a root; rotated sessions keep a rotated_from link.

| Case | Result |
| --- | --- |
| roots | sessions with no parent |
| orphans | sessions whose parent is missing |
| placeholders | sessions with empty id |
| coverage | fraction reachable from root |

## REAL-788: replay drift between UID and tuple matching

`tools/replay_drift_identity.py` compares UID matching and identity-tuple
matching on a fixture. It reports matched, missing, extra and drift rows.
Rewritten rows cause the two methods to disagree.

| Case | Result |
| --- | --- |
| by_uid | match by occurrence uid |
| by_tuple | match by (value, time) |
| drift | rows where methods disagree |
| counts | matched, missing, extra |

## REAL-789: ledger integrity auditor

`tools/ledger_integrity_identity.py` audits a ledger for broken links and
bad digests. Each entry links to the previous one and carries a SHA-256
digest of id, prev_hash and payload.

| Case | Result |
| --- | --- |
| link_ok | entry.prev_hash == previous.hash |
| digest_ok | entry.hash == recomputed digest |
| audit | list of problems (empty if valid) |
| valid | audit returns no problems |

## REAL-790: event chain auditor

`tools/event_chain_identity.py` audits an event chain for duplicate ids,
non-contiguous sequences, broken links and bad digests.

| Case | Result |
| --- | --- |
| duplicate id | same id twice |
| sequence | must be contiguous |
| link | prev_hash must match previous hash |
| digest | hash must match recomputed digest |

## REAL-791: DID document linter

`tools/did_lint_identity.py` lints a DID document for required fields: id
(must start with did:) and verificationMethod (list of objects with id,
type, controller and a public key).

| Case | Result |
| --- | --- |
| required | id and verificationMethod |
| id | must start with did: |
| vm | list of objects with id, type, controller, key |
| valid | lint returns no errors |

## REAL-792: key lifecycle and rotation policy

`tools/key_lifecycle_identity.py` checks key states and transitions:
pending, active, rotated, revoked, expired. It flags an active key past
its rotation window and a rotated key missing its rotation day.

| Case | Result |
| --- | --- |
| states | pending, active, rotated, revoked, expired |
| transitions | allowed if in TRANSITIONS |
| stale | active key older than window |
| audit | list of problems (empty if valid) |

## REAL-793: canonical serialization for ledger entries

`tools/canonical_serial_identity.py` canonicalizes a dict with sorted keys
and compact separators, then hashes it. Two dicts with the same content
yield the same digest. List order is preserved.

| Case | Result |
| --- | --- |
| canonical | sorted keys, no spaces |
| digest | sha256 of canonical string |
| equal | same digest for same content |
| list order | preserved, not sorted |

## REAL-794: bundle audit for proofs and keys

`tools/bundle_audit_identity.py` audits an exported bundle of proofs and
keys. It reports missing key references, duplicate proof ids and
revocation-time anomalies.

| Case | Result |
| --- | --- |
| missing key ref | proof references unknown key |
| duplicate proof | same proof id twice |
| revocation | proof time after key revoked |
| created | proof time before key created |

## REAL-795: frontier lineage audit

`tools/frontier_lineage_identity.py` audits a frontier set for missing
owners, orphan entries, orphan children and duplicate frontier ids.

| Case | Result |
| --- | --- |
| owner | every frontier needs an owner |
| entry | every entry needs a known frontier |
| child | every child needs a known parent |
| duplicate | no duplicate frontier ids |

## REAL-796: commit-proof verifier

`tools/commit_proof_verify_identity.py` verifies a commit proof: digest
matches payload, occurrence count within limit, version compatible.
Legacy versions are flagged.

| Case | Result |
| --- | --- |
| digest_ok | digest == sha256(payload) |
| count_ok | occurrence_count <= 10 |
| version_ok | version in compatible set |
| legacy | version 3 is legacy |

## REAL-797: UID binding audit

`tools/uid_binding_identity.py` audits bindings for inconsistent UIDs
(same entity, different UID) and content fallback (no UID but content).
It also flags duplicate bindings.

| Case | Result |
| --- | --- |
| inconsistent | entity bound to more than one UID |
| fallback | binding with no UID but content |
| duplicate | same binding twice |
| valid | audit returns no problems |

## REAL-798: rollover carry-over for commits

`tools/rollover_carry_identity.py` compares parent and child commit sets on
rollover. It reports carried, unadopted and extra commits, and supports
reset and empty child.

| Case | Result |
| --- | --- |
| carried | commits in both parent and child |
| unadopted | commits in parent not in child |
| extra | commits in child not in parent |
| reset | clears commits and adopted set |

## REAL-799: UID ingest audit

`tools/uid_ingest_identity.py` audits UID ingest invariants: consume once,
preserve the fresh tail, hold the frontier.

| Case | Result |
| --- | --- |
| consume once | no double consume |
| fresh tail | last entries not consumed |
| frontier | frontier entries not consumed |
| valid | audit returns no problems |

## REAL-800: append-only audit

`tools/append_only_identity.py` audits a ledger for append-only property:
strictly increasing seqs, no gaps or duplicates, valid links and matching
digests.

| Case | Result |
| --- | --- |
| seq | strictly increasing by 1 |
| duplicate | no duplicate seqs |
| gap | no missing seqs |
| link/digest | valid links and matching digests |

## REAL-801: signed ledger audit

`tools/signed_ledger_identity.py` audits a signed ledger: links, digests,
duplicate seqs and signatures (via a shared secret per key).

| Case | Result |
| --- | --- |
| link | prev_hash matches previous hash |
| digest | hash matches recomputed digest |
| signature | sig matches recomputed signature |
| unknown key | key_id not in keys |

## REAL-802: key rotation simulator

`tools/key_rotation_sim_identity.py` simulates create, rotate and revoke
over time. A key is valid at T if created <= T < revoked_at. Rotation
revokes the old key and adds a new one.

| Case | Result |
| --- | --- |
| valid_at | created <= T < revoked_at |
| rotate | old key revoked, new key added |
| revoke | sets revoked_at = T |
| valid_keys | list of keys valid at T |

## REAL-803: round-trip canonical check

`tools/roundtrip_canonical_identity.py` checks that a canonical export
survives a round trip: parse and digest must match. It also detects
tampered and truncated bytes.

| Case | Result |
| --- | --- |
| roundtrip | parse and digest match |
| tampered | changed bytes fail digest or parse |
| truncated | incomplete bytes fail to parse |
| empty | empty object round trips |

## REAL-804: ECC fuzz vectors

`tools/ecc_fuzz_identity.py` builds adversarial vectors for keys and
signatures: bad hex, wrong length, empty and boundary. It does not
implement ECC; it only produces inputs for a consumer.

| Case | Result |
| --- | --- |
| bad_hex | odd length and non-hex |
| wrong_length | too short and too long |
| empty | empty string and None |
| boundary | all zero and all ff |

## REAL-805: shadow triage for UID vs content

`tools/shadow_triage_identity.py` groups UID/content mismatches and
reports gate metrics: total, mismatches, agreement rate.

| Case | Result |
| --- | --- |
| mismatch | uid_result != content_result |
| groups | mismatches grouped by result pair |
| metrics | total, mismatches, agreement rate |
| gate | agreement must reach threshold |

## REAL-806: inventory drift checker

`tools/inventory_drift_identity.py` audits an inventory of rules for
duplicate, missing and extra ids, stale anchors and category total
mismatches.

| Case | Result |
| --- | --- |
| duplicate | same id twice |
| missing/extra | id not in expected set |
| stale anchor | source is empty or None |
| category total | count mismatch per category |

## REAL-807: replay differential harness

`tools/replay_diff_identity.py` compares UID and legacy planner outputs.
It reports missing, duplicate, mismatched and extra decisions.

| Case | Result |
| --- | --- |
| missing | legacy decision absent in uid |
| duplicate | same id twice in uid |
| mismatch | different result for same id |
| extra | uid decision absent in legacy |

## REAL-808: store lineage auditor

`tools/store_lineage_identity.py` audits a store's lineage graph for
cycles, orphan parents, uncovered nodes and duplicate ids.

| Case | Result |
| --- | --- |
| cycle | a path that returns to its start |
| orphan parent | parent id does not exist |
| uncovered | node not reachable from a root |
| duplicate | same id twice |

## REAL-809: Merkle snapshot and proof

`tools/merkle_snapshot_identity.py` builds a Merkle tree from leaf data,
computes the root and produces an inclusion proof for one leaf. It
verifies that a leaf is in the tree.

| Case | Result |
| --- | --- |
| root | top of the tree |
| proof | list of sibling hashes and sides |
| verify | recompute root from leaf + proof |
| tampered | wrong leaf fails verify |

## REAL-810: replay cursor audit

`tools/replay_cursor_identity.py` audits replay entries for missing UIDs,
non-monotonic cursors and duplicate cursors.

| Case | Result |
| --- | --- |
| unbound | entry with no uid |
| monotonic | cursors strictly increasing |
| duplicate | same cursor twice |
| valid | audit returns no problems |

## REAL-811: ledger replay

`tools/ledger_replay_identity.py` replays add/remove entries in seq order
and checks the final state digest.

| Case | Result |
| --- | --- |
| replay | apply entries in seq order |
| digest | sha256 of canonical state |
| verify | replayed digest == expected |
| remove | missing key is no-op |

## REAL-812: key timeline audit

`tools/key_timeline_identity.py` audits key lifecycle events for valid
order: register, then rotate, then revoke. It flags missing registration,
bad order, duplicates, unknown kinds and non-increasing times.

| Case | Result |
| --- | --- |
| register | must be first event for a key |
| order | register < rotate < revoke |
| duplicate | same key+kind twice |
| time | non-decreasing per key |

## REAL-813: key reference audit

`tools/key_ref_identity.py` audits ledger entries that reference keys:
unknown keys, revoked keys used after revocation, and duplicate entry ids.

| Case | Result |
| --- | --- |
| unknown key | key_id not in keys |
| revoked used | entry time >= revoked_at |
| duplicate | same entry id twice |
| valid | audit returns no problems |

## REAL-814: public key fingerprint

`tools/pubkey_fingerprint_identity.py` lints a public key for hex format
and allowed length (32 or 64 bytes) and computes a SHA-256 fingerprint.

| Case | Result |
| --- | --- |
| hex | valid hex string |
| length | 32 or 64 bytes |
| fingerprint | sha256 of decoded bytes |
| valid | lint returns no problems |

## REAL-815: snapshot manifest

`tools/snapshot_manifest_identity.py` exports a snapshot with a canonical
body and SHA-256 checksum. Import verifies the manifest and round-trips
the body.

| Case | Result |
| --- | --- |
| export | canonical body + checksum |
| verify | checksum matches body |
| import | returns body if valid |
| roundtrip | import(export(obj)) == obj |

## REAL-816: legacy census

`tools/legacy_census_identity.py` counts records by kind (native-recovery,
pre-v4, v4) and reports whether it is safe to retire legacy readers.

| Case | Result |
| --- | --- |
| census | counts per kind |
| safe | no native-recovery and no pre-v4 |
| unknown kind | counted but does not block safety |
| empty | safe |

## REAL-817: proof timeline audit

`tools/proof_timeline_identity.py` audits proofs against key validity over
time: unknown keys, proofs after revocation, proofs before key creation,
bad signature format, duplicate proof ids.

| Case | Result |
| --- | --- |
| unknown key | key_id not in keys |
| revocation | proof time >= revoked_at |
| created | proof time < created |
| sig format | must be 64 hex chars |

## REAL-818: schema audit

`tools/schema_audit_identity.py` audits records against a schema of
required fields and expected types.

| Case | Result |
| --- | --- |
| missing | required field absent |
| wrong type | field type mismatch |
| not a dict | record is not a dict |
| extra | extra fields allowed |

## REAL-819: reference integrity

`tools/ref_integrity_identity.py` audits cross-record references: every
reference must resolve, no self-references, no duplicate ids.

| Case | Result |
| --- | --- |
| dangling | reference does not resolve |
| self ref | record references itself |
| duplicate | same id twice |
| valid | audit returns no problems |

## REAL-820: hash link audit

`tools/hash_link_audit_identity.py` audits hash-chained events for broken
links, hash mismatches, duplicate ids and forks.

| Case | Result |
| --- | --- |
| hash mismatch | hash does not match payload |
| broken link | prev_hash != prior hash |
| duplicate | same id twice |
| fork | two events share prev_hash |

## REAL-821: EC point validation

`tools/ec_point_identity.py` validates a point on secp256k1: coordinates
in range and on curve y^2 = x^3 + 7 (mod p). Infinity is optional.

| Case | Result |
| --- | --- |
| on curve | y^2 == x^3 + 7 (mod p) |
| range | 0 <= x, y < p |
| type | coordinates are ints |
| infinity | allowed only if requested |

## REAL-822: order audit

`tools/order_audit_identity.py` audits event order: strictly increasing
sequence numbers, non-decreasing timestamps, gap and duplicate detection.

| Case | Result |
| --- | --- |
| seq gap | missing sequence number |
| duplicate seq | same seq twice |
| duplicate id | same id twice |
| time regression | timestamp decreased |

## REAL-823: lifecycle anomaly

`tools/lifecycle_anomaly_identity.py` detects impossible key lifecycle
sequences: missing register, event before register, use or rotate after
revoke, duplicate register or revoke, unknown kind.

| Case | Result |
| --- | --- |
| missing register | no register event |
| before register | event precedes register |
| after revoke | use or rotate after revoke |
| duplicate | duplicate register or revoke |

## REAL-824: revocation impact

`tools/revocation_impact_identity.py` lists records that reference a
revoked key and counts them. Evidence is not modified.

| Case | Result |
| --- | --- |
| impact | records referencing revoked key |
| count | number of affected records |
| unknown key | not included |
| empty | no impact |

## REAL-825: ledger consistency

`tools/ledger_consistency_identity.py` audits ledger records for store id,
session and conversation ownership, and lineage links.

| Case | Result |
| --- | --- |
| store id | must be present |
| session | session maps to one conversation |
| lineage | parent must exist |
| self lineage | record cannot be its own parent |

## REAL-826: snapshot audit

`tools/snapshot_audit_identity.py` audits snapshot records for UID format,
duplicate UIDs and bindings, and required metadata keys.

| Case | Result |
| --- | --- |
| bad uid | uid not 32 hex chars |
| duplicate uid | same uid twice |
| duplicate binding | same binding twice |
| missing meta | required key absent |

## REAL-827: continuity audit

`tools/continuity_audit_identity.py` audits chain continuity: consecutive
sequence numbers, links between events, no gaps or duplicates.

| Case | Result |
| --- | --- |
| seq gap | missing sequence number |
| broken continuity | prev_id != prior id |
| duplicate id | same id twice |
| duplicate seq | same seq twice |

## REAL-828: invariant audit

`tools/invariant_audit_identity.py` audits ledger invariants: unique ids,
required fields, parent links, and lifecycle ordering.

| Case | Result |
| --- | --- |
| duplicate id | same id twice |
| missing field | required field absent |
| broken parent | parent does not exist |
| revoke w/o register | revoke before any register |

## REAL-829: tamper audit

`tools/tamper_audit_identity.py` detects tampered, removed or inserted
events by recomputing hashes and checking sequence continuity.

| Case | Result |
| --- | --- |
| tampered hash | hash does not match payload |
| removed/inserted | broken link between events |
| seq gap/extra | non-consecutive sequence |
| bad genesis | first event prev_hash wrong |

## REAL-830: JSONL chain audit

`tools/jsonl_chain_identity.py` parses JSONL text and audits ordering,
hash links, duplicate ids and tampering.

| Case | Result |
| --- | --- |
| parse error | invalid JSON line |
| hash mismatch | hash does not match payload |
| broken link | prev_hash != prior hash |
| duplicate id | same id twice |

## REAL-831: scalar range

`tools/scalar_range_identity.py` validates a private scalar on secp256k1:
must be an integer with 1 <= d < n (curve order).

| Case | Result |
| --- | --- |
| valid | 1 <= d < n |
| too small | d < 1 |
| too large | d >= n |
| type | must be int, not bool |

## REAL-832: state machine

`tools/state_machine_identity.py` validates key lifecycle transitions:
unregistered -> registered -> active -> revoked.

| Case | Result |
| --- | --- |
| invalid transition | event not allowed in current state |
| use before activate | use in registered state |
| rotate before activate | rotate in registered state |
| post-revoke action | any action in revoked state |

## REAL-833: history audit

`tools/history_audit_identity.py` audits that revocation is the final
event in a key's history. No operation may follow a revocation.

| Case | Result |
| --- | --- |
| event after revoke | operation follows revocation |
| revoke not last | revocation is not final |
| multiple revokes | more than one revocation |
| no revoke | allowed |

## REAL-834: Merkle proof

`tools/merkle_proof_identity.py` verifies an inclusion proof by
recomputing the Merkle root from a leaf and a proof path.

| Case | Result |
| --- | --- |
| verify | computed root == expected root |
| tampered leaf | root mismatch |
| tampered sibling | root mismatch |
| empty path | leaf is root |

## REAL-835: append audit

`tools/append_audit_identity.py` validates an append-only extension: the
old prefix must be unchanged and new events must have strictly
increasing sequence numbers greater than the old tail.

| Case | Result |
| --- | --- |
| old prefix changed | prefix modified |
| new seq not greater | tail starts too low |
| tail seq gap | missing sequence in tail |
| tail not increasing | tail out of order |

## REAL-836: fixture runner

`tools/fixture_runner_identity.py` runs named ledger fixtures and reports
pass/fail counts.

| Case | Result |
| --- | --- |
| run | execute all fixtures |
| report | pass/fail per fixture |
| counts | passed / total |
| empty | zero fixtures |

## REAL-837: replay diff harness

`tools/replay_diff_harness_identity.py` compares expected and actual event
lists and reports added, removed and changed events by id.

| Case | Result |
| --- | --- |
| added | events in actual not expected |
| removed | events in expected not actual |
| changed | same id, different content |
| identical | no differences |

## REAL-838: evidence bundle

`tools/evidence_bundle_identity.py` audits exported proof items for
required fields, key existence, timestamps and signature format.

| Case | Result |
| --- | --- |
| missing | required field absent |
| unknown key | key_id not in keys |
| created | item before key created |
| revocation | item after revocation |

## REAL-839: malformed fixture

`tools/malformed_fixture_identity.py` generates valid and malformed
ledger records for parser and audit testing.

| Case | Result |
| --- | --- |
| valid | well-formed records |
| missing field | record lacks required field |
| bad type | field has wrong type |
| duplicate id | same id twice |

## REAL-840: rotation timeline

`tools/rotation_timeline_identity.py` builds key active intervals and
flags overlapping intervals for the same identity.

| Case | Result |
| --- | --- |
| overlap | two keys active at same time |
| adjacent | half-open intervals may touch |
| revoked before created | invalid interval |
| different identity | no overlap check |

## REAL-841: UID coverage audit

`tools/uid_coverage_audit_identity.py` audits records for UID presence and
uniqueness. Reports coverage fraction.

| Case | Result |
| --- | --- |
| missing uid | record has no uid |
| duplicate uid | same uid twice |
| coverage | fraction with uid |
| empty | full coverage |

## REAL-842: Merkle root

`tools/merkle_root_identity.py` builds a Merkle tree from leaf hashes and
returns the root. Odd levels duplicate the last node.

| Case | Result |
| --- | --- |
| single | leaf is root |
| two | hash of pair |
| odd count | duplicate last node |
| empty | None |

## REAL-843: snapshot diff

`tools/snapshot_diff_identity.py` compares two snapshots and reports
added, removed and changed entries.

| Case | Result |
| --- | --- |
| added | entries in new not old |
| removed | entries in old not new |
| changed | same key, different value |
| identical | no differences |

## REAL-844: checkpoint audit

`tools/checkpoint_audit_identity.py` verifies a checkpoint's sequence
number and Merkle root against the events.

| Case | Result |
| --- | --- |
| root mismatch | computed root != checkpoint root |
| count mismatch | event count != seq |
| missing seq | checkpoint lacks seq |
| missing root | checkpoint lacks root |

## REAL-845: erasure rank

`tools/erasure_rank_identity.py` audits erasure patterns for a linear
code: a set of surviving columns is recoverable iff the submatrix of the
generator matrix on those columns has full rank.

| Case | Result |
| --- | --- |
| recoverable | surviving columns have rank k |
| FAIL | surviving columns are dependent |
| too few | fewer than k survivors |

## REAL-846: repair-set diversity

`tools/repair_set_diversity_identity.py` audits local repair groups: a
group is diverse when no two nodes share a failure domain; symbols with
fewer than the required diverse groups are flagged.

| Case | Result |
| --- | --- |
| diverse | group has no shared failure domain |
| invalid | group shares a failure domain |
| flagged | diverse count below minimum |

## REAL-847: repair-window provenance

`tools/repair_window_provenance_audit_identity.py` audits repair input
windows: the actual source ESIs must equal the declared contiguous
window; gaps, stale symbols, count, and order mismatches are flagged.

| Case | Result |
| --- | --- |
| ok | inputs equal the window |
| gap | missing ESI in window |
| stale | extra ESI outside window |
| count mismatch | input count != declared |
| order mismatch | same set, wrong order |

## REAL-848: identity alias confusable audit

`tools/identity_alias_confusable_audit_identity.py` audits identity
handles for visual confusability: handles that share a confusable
skeleton (look-alike characters) or mix character scripts are flagged.
Confusable handles are not merged; each stays its own identity.

| Case | Result |
| --- | --- |
| confusable | handles share a skeleton but differ in bytes |
| mixed script | handle uses more than one script |
| ok | no confusable or mixed-script handles |

## REAL-849: identity number-theory payload scan

`tools/identity_number_theory_payload_scan_identity.py` reads an identity
identifier as an integer and scans for candidate hidden payloads: low bits,
residues modulo small primes, and digits in other bases (including a
letter view). A candidate is a hint, not proof: coincidence is possible.
No identity is collapsed; the raw value stays the identity key.

| Case | Result |
| --- | --- |
| low bits | last n bits of the value |
| residue | value mod m |
| base-N | digits of the value in a base |
| ascii runs | printable runs inside a representation |
| ok | no alignment, divisibility, or text markers |

## REAL-850: issuer-subject namespace audit

`tools/issuer_subject_namespace_audit_identity.py` audits federated
identity records for keying mistakes: a federated identity is keyed by
the (issuer, subject) pair, not by email alone. Missing issuer/subject,
subject collisions across issuers, and email reuse across distinct
identities are flagged. Identity stays the raw (iss, sub) pair.

| Case | Result |
| --- | --- |
| record key | (iss, sub), or None if missing |
| sub collision | same sub across different issuers |
| email reuse | email mapped to more than one identity |
| email-only | record keyed by email alone |
| ok | no keying mistakes |

## REAL-851: JWT algorithm policy audit

`tools/jwt_algorithm_policy_identity.py` audits a JWT verifier policy and
token headers. A valid signature is not enough: the verifier must accept
only approved algorithms, refuse `none`, and bind each key to its
algorithm. It flags empty or wildcard allow lists, `none` acceptance,
unknown or missing `kid`, algorithm not allowed, key/algorithm mismatch,
and one key bound to several algorithms.

| Case | Result |
| --- | --- |
| none | `none` accepted by policy |
| wildcard | wildcard algorithm allowed |
| mismatch | key is for one algorithm, token uses another |
| several | one key bound to several algorithms |
| ok | token alg matches allowed list and key binding |

## REAL-852: OIDC nonce policy audit

`tools/oidc_nonce_policy_identity.py` audits OIDC login flow records. A
nonce must exist, be stored with the session, be checked on return, and
never be reused. The tool flags missing, unstored, reused, and
unvalidated nonces, and a nonce shared across flows.

| Case | Result |
| --- | --- |
| missing | flow has no nonce |
| stored | nonce not stored with session |
| used | nonce already used |
| validated | nonce not checked on return |
| reused | same nonce in two flows |
| ok | fresh, stored, validated, one-time nonce |

## REAL-853: DPoP proof policy audit

`tools/dpop_proof_policy_identity.py` audits a DPoP proof against the
request it accompanies. It requires `jti`, `htm`, `htu`, and `iat`, and
flags method or URL mismatch, stale or future proof time, replay of a
seen `jti`, and a missing required server nonce.

| Case | Result |
| --- | --- |
| missing | jti, htm, htu, or iat absent |
| mismatch | htm or htu differs from the request |
| stale | proof older than allowed age |
| future | proof time ahead of now |
| replay | jti already seen |
| ok | proof matches method, URL, time, and nonce rule |

## REAL-854: identity-token time-claim audit

`tools/identity_token_time_policy_identity.py` audits token `exp` and
`iat` (and optional `nbf`) against a verifier policy. It flags missing
claims, `exp` not after `iat`, too long lifetimes, expired or future
tokens, not-yet-valid tokens, and clock skew above the policy limit.

| Case | Result |
| --- | --- |
| exp/iat | missing claim or wrong order |
| lifetime | token lifetime above policy |
| expired | token past expiry beyond skew |
| future | issue time or nbf ahead of now |
| skew | configured clock skew too wide |
| ok | claims fit the time policy |

## REAL-855: identity map consistency audit

`tools/identity_map_consistency_identity.py` checks that the tools
folder, identity map, matrix, stated count, and README commands agree.
It flags a map tool with no file, a row count mismatch, a wrong stated
count, and a missing README row or command.

| Case | Result |
| --- | --- |
| count | stated count differs from map rows |
| matrix | problem rows and matrix rows differ |
| file | map tool has no file in tools/ |
| README row | map tool has no README table row |
| command | map tool has no README command |
| ok | map, matrix, count, and README agree |

## REAL-856: combined identity audit pipeline

`tools/combined_identity_audit_pipeline_identity.py` runs thirteen
identity audits on one sample record: issuer-subject, JWT algorithm,
OIDC nonce, DPoP proof, token time, OIDC redirect URI, OIDC state,
PKCE, ID token binding, refresh token rotation, back-channel logout,
anchor problem severity, and OIDC scope and consent. It returns each
tool result together and lists the failed tools.

| Case | Result |
| --- | --- |
| issuer-subject | identity keying problems |
| jwt | algorithm policy problems |
| oidc-nonce | login nonce problems |
| dpop | proof claim and replay problems |
| token-time | expiry and clock problems |
| oidc-redirect | redirect URI exact-match problems |
| oidc-state | login state binding problems |
| pkce | PKCE code binding problems |
| id-token | ID token claim binding problems |
| refresh | refresh token rotation problems |
| backchannel-logout | back-channel logout problems |
| anchor-severity | anchor problem severity problems |
| scope-consent | OIDC scope and consent problems |
| ok | all audits pass on one record |

## REAL-857: OIDC redirect URI policy audit

`tools/oidc_redirect_uri_policy_identity.py` checks that an OIDC client
registers exact redirect URIs and that a request URI equals one of them.
It flags a wildcard, a fragment, userinfo, a non-loopback plain http URL,
a case-only difference, and an unregistered URI. Loopback http can be
allowed by policy.

| Case | Result |
| --- | --- |
| exact | URI equals one registered value |
| unregistered | prefix, suffix, or host change |
| wildcard | `*` in a registered or request URI |
| shape | fragment, userinfo, or missing host |
| scheme | plain http on a non-loopback host, or other scheme |
| policy | no registered URI, duplicate, or empty registered URI |
| ok | URI and policy pass every check |

## REAL-858: OIDC state parameter policy audit

`tools/oidc_state_policy_identity.py` checks that an OIDC login state
is long enough, stored with the session, used once, validated on the
response, and bound to the redirect URI that was sent. It flags a
missing or short state, an unstored or reused state, an unvalidated
state, an unbound state, and a redirect URI that differs from the
bound URI.

| Case | Result |
| --- | --- |
| state | state string at least 16 characters |
| storage | stored, one-time, and validated |
| binding | state tied to the sent redirect URI |
| reuse | same state seen in two flows |
| shape | missing state, empty flow, or non-dict flow |
| ok | every flow passes all checks |

## REAL-859: OIDC PKCE policy audit

`tools/oidc_pkce_policy_identity.py` checks the PKCE values of a login
flow. The challenge must exist, use `S256`, have the right shape, be
stored with the flow, be validated when the code is redeemed, and never
be reused across flows. The verifier must have the right shape, and its
SHA-256 must equal the stored challenge. The self-test holds the RFC
7636 Appendix B vector.

| Case | Result |
| --- | --- |
| challenge | missing, or shape outside 43 to 128 unreserved characters |
| method | missing method, `plain`, or an unknown method |
| verifier | missing, bad shape, or a hash that differs |
| storage | challenge not stored, not validated, or code redeemed |
| reuse | same challenge in two flows |
| shape | non-dict flow |
| ok | every flow passes all checks |

## REAL-860: ID token binding audit

`tools/id_token_binding_identity.py` audits ID token claim sets against
the client that requested them. The issuer must equal the policy issuer
byte for byte. The audience list must hold the client id, and a token
with several audiences must name an `azp` equal to the client id. When
the policy stores a nonce, the token must echo it exactly. Identity stays
the raw (iss, sub) pair, never an email.

| Case | Result |
| --- | --- |
| issuer | missing issuer or any difference from the policy issuer |
| audience | missing aud, bad type, or client id not in the list |
| azp | missing with several audiences, or not equal to client id |
| nonce | missing echo or a different value |
| pair | raw (iss, sub) pair; missing issuer or subject flagged |
| policy | non-dict policy or missing issuer or client id |
| shape | non-dict token |
| ok | every token matches the client policy |

## REAL-861: Refresh token rotation and reuse audit

`tools/refresh_token_rotation_reuse_identity.py` audits a list of refresh
token events in time order. A token must rotate: each use issues a new
successor, the old token is revoked, and a reused token revokes its whole
family. It flags a reused token, a missing successor, a successor equal to
its parent or reused, an expired token, a token not bound to its sender,
a family that does not match the chain, and a family used after a reuse.

| Case | Result |
| --- | --- |
| rotation | successor present for every token |
| successor | not equal to parent and not reused |
| expiry | token used before expires_at |
| sender | bound when the policy requires it |
| family | matches the chain that issued the token |
| reuse | reused token revokes its family |
| shape | non-dict event, missing token or family |
| ok | every event passes all checks |

## REAL-862: Back-channel logout audit

`tools/oidc_backchannel_logout_identity.py` audits back-channel logout
tokens. Each token must name the issuer and audience, identify the
subject and session, carry the back-channel logout event, have no nonce,
and be fresh. The RP must find the session and terminate it.

| Case | Result |
| --- | --- |
| issuer | missing issuer or any difference from the policy issuer |
| audience | missing aud or client id not in the list |
| subject | missing sub or sid |
| event | missing events or back-channel event |
| nonce | nonce must be absent |
| iat | missing, future, or stale |
| session | not found or not terminated |
| policy | non-dict policy or missing issuer or client id |
| shape | non-dict logout |
| ok | every logout passes all checks |

## REAL-863: Fixture corpus for the identity audits

`tools/fixture_corpus_identity.py` holds 26 fixtures, one good and one
bad case for each identity audit. Every fixture states its expected
outcome, so an audit that flips a result fails here. The corpus locks
the audit set after the protocol audits (PKCE, refresh, logout) and
the anchor problem severity audit.

| Case | Result |
| --- | --- |
| fixture | named case with expected outcome |
| run | execute all, report pass/fail counts |
| count | 24 fixtures, all pass |
| scope | issuer, jwt, nonce, dpop, time, redirect, state, pkce, id-token, refresh, logout, anchor |

## REAL-864: Anchor problem severity audit

`tools/anchor_problem_severity_identity.py` audits the severity carried by
each named anchor problem. Every problem must have a valid id, kind, and
severity from the allowed set. Ids must be unique, and the list must be
in triage order (most severe first) unless order is disabled.

| Case | Result |
| --- | --- |
| id | missing or empty id |
| kind | missing or empty kind |
| severity | missing or not in the allowed set |
| duplicate | repeated id |
| order | not most severe first |
| policy | non-dict policy or bad allowed list |
| shape | non-dict problem or non-list input |
| ok | every problem passes all checks |

## USRT-REAL-865: Wire back-channel logout and anchor severity into the combined pipeline and fixture corpus

This follow-up closes the gap between the audit set and its two lock
points. Back-channel logout (REAL-862) and anchor problem severity
(REAL-864) were added as audits but were missing from the combined
pipeline and the fixture corpus, so the "locked audit set" claim was
false.

`tools/combined_identity_audit_pipeline_identity.py` now runs twelve
audits: it imports the back-channel logout and anchor severity tools,
calls them on `logouts`/`logout_policy` and `anchor_problems`/
`anchor_policy` fields in the sample record, and its self-test checks
single failures for both. `tools/fixture_corpus_identity.py` now holds
24 fixtures: it adds one good and one bad case for anchor problem
severity, and its count assertions and report text read 24.

| Item | Result |
| --- | --- |
| combined pipeline | twelve audits, including back-channel logout and anchor severity |
| fixture corpus | 24 fixtures, including anchor problem severity |
| map rows 856, 863 | counts updated to twelve and twenty-four |
| README | combined pipeline row updated to twelve audits |
| checks | both selftests pass; map consistency ok: True |


## USRT-REAL-867: Wire scope and consent into the combined pipeline and fixture corpus

This follow-up adds the scope and consent audit (REAL-866) to the two
lock points. The audit was added but was missing from the combined
pipeline and the fixture corpus.

`tools/combined_identity_audit_pipeline_identity.py` now runs thirteen
audits: it imports the scope and consent tool, calls it on
`scope_grants`/`scope_policy` fields in the sample record, and its
self-test checks a single failure. `tools/fixture_corpus_identity.py`
now holds 26 fixtures: it adds one good and one bad case for scope and
consent, and its count assertions and report text read 26.

| Item | Result |
| --- | --- |
| combined pipeline | thirteen audits, including scope and consent |
| fixture corpus | 26 fixtures, including scope and consent |
| map rows 856, 863 | counts updated to thirteen and twenty-six |
| README | combined pipeline row updated to thirteen audits |
| checks | both selftests pass; map consistency ok: True |
## REAL-866: OIDC scope and consent policy audit

`tools/oidc_scope_consent_policy_identity.py` audits authorization
grants. Requested scopes must be in the allowed set. Consented scopes
must be a subset of requested scopes. Granted scopes must be a subset of
consented scopes, so no scope is granted without consent. Consent must
be recorded. Sensitive scopes need explicit consent. A change in scopes
needs fresh consent. Duplicate scopes are flagged.

| Case | Result |
| --- | --- |
| requested | not a list of strings |
| consented | not a list of strings |
| granted | not a list of strings |
| allowed | requested scope not in the allowed set |
| consented | consented scope not requested |
| granted | granted scope not consented (escalation) |
| recorded | consent not recorded |
| sensitive | sensitive scope lacks explicit consent |
| re-consent | scope change without re-consent |
| duplicate | repeated scope entry |
| policy | non-dict policy or bad scope list |
| shape | non-dict grant |
| ok | every grant passes all checks |

## REAL-868: Policy table check audit

`tools/policy_table_check_identity.py` checks identity policy tables
for emptiness, wildcards, and sane ranges. It covers JWT algorithm,
redirect URI, token time, scope, refresh, back-channel logout, and
anchor severity tables. Empty allowed lists, wildcard entries, and
non-positive ranges are flagged.

| Case | Result |
| --- | --- |
| jwt | empty or wildcard allowed; bad key map |
| redirect | empty or wildcard registered URIs; bad flag |
| time | non-positive lifetime or negative skew |
| scope | empty or wildcard allowed scopes; sensitive not allowed |
| refresh | non-bool flags |
| logout | empty issuer or client id; non-positive max age |
| anchor | empty or wildcard allowed severities |
| kind | missing or unknown kind |
| shape | non-dict table or non-list input |
| ok | every table passes all checks |

## REAL-869: TLS channel binding audit

`tools/tls_channel_binding_identity.py` checks that a token's cnf
(confirmation) claim binds it to a key (jkt) or a certificate
(x5t#S256), that the presented value matches, and that the channel is
TLS. It also checks that the binding type is consistent with the
thumbprint kind.

| Case | Result |
| --- | --- |
| cnf | missing cnf or no thumbprint |
| presented | missing or mismatched thumbprint |
| channel | non-TLS channel |
| type | disallowed or inconsistent binding type |
| policy | non-dict policy or bad allowed types |
| shape | non-dict binding |
| ok | every binding passes all checks |

## REAL-871: RP-initiated logout and session management audit

`tools/oidc_rp_initiated_logout_identity.py` checks that an RP-initiated
logout request names the client, uses a registered post-logout redirect
URI, carries a valid id_token_hint, and echoes state. It also checks that
session state matches between RP and OP, that the session is found and
terminated, and that a front-channel notification ends the RP session.

| Case | Result |
| --- | --- |
| client | missing or mismatched client_id |
| redirect | unregistered post-logout redirect URI |
| hint | missing, bad, or expired id_token_hint |
| state | bad or empty state |
| session_state | mismatch between RP and OP |
| session | session not found or not terminated |
| front-channel | RP session not terminated after notification |
| policy | non-dict policy or missing issuer/client_id |
| shape | non-dict session |
| ok | every session passes all checks |

## REAL-872: Audience restriction for resource servers audit

`tools/oidc_audience_restriction_identity.py` checks that an access token
carries a non-wildcard audience, that the audience is allowed, that the
intended resource is in the audience, that no foreign resource server is
in the audience, and that the token is not expired.

| Case | Result |
| --- | --- |
| aud | missing or empty audience |
| wildcard | wildcard audience (*) |
| allowed | audience not in allowed list |
| resource | resource not in audience |
| server | unknown resource server |
| cross | audience for another server |
| expired | expired token |
| iss | missing issuer |
| exp | missing or bad exp |
| policy | non-dict policy or bad lists |
| shape | non-dict token |
| ok | every token passes all checks |

## REAL-879: H perspective audit

`tools/h_perspective_audit_identity.py` audits the H (human and time)
column of the identity map matrix and lists rows where H is not exact.

| Case | Result |
| --- | --- |
| gap | a row whose H cell is not exact |
| exact | a row whose H cell is exact (omitted) |
| counts | totals of exact, rhyme, untested H cells |
| matrix | only 9-pipe matrix rows are scanned |
| empty | empty input yields no gaps |
| ok | True only when every H cell is exact |

## REAL-878: Fixture corpus completeness audit

`tools/fixture_corpus_completeness_audit_identity.py` audits a list of
fixture names: each audit needs one good and one bad case, no duplicates,
and every name must end in ' good' or ' bad'.

| Case | Result |
| --- | --- |
| duplicate | same fixture name twice |
| suffix | name missing good/bad suffix |
| missing good | audit has no good case |
| missing bad | audit has no bad case |
| not a string | invalid fixture name |
| empty | empty list passes |
| ok | True only when all pairs present |

## REAL-877: PKCE and state combined binding audit

`tools/pkce_state_combined_binding_identity.py` audits that PKCE (S256)
and the state parameter are both present, correct, and bound to the same
transaction, with callback validation and downgrade protection.

| Case | Result |
| --- | --- |
| not S256 | PKCE method is not S256 |
| mismatch | code_challenge does not match verifier |
| missing | code_verifier or code_challenge missing |
| state | state missing or too short |
| verifier bound | verifier not bound to session |
| state bound | state not bound to session |
| validated | state not validated at callback |
| consumed | state not consumed (single-use) |
| downgrade | PKCE downgrade not protected |
| combined | PKCE and state not bound together |
| ok | True only when all rules hold |

## REAL-876: Client auth method audit

`tools/client_auth_method_audit_identity.py` audits client authentication
method use: one method per request, registered for the client, public
clients not authenticated, confidential clients authenticated.

| Case | Result |
| --- | --- |
| multiple | more than one method in one request |
| unregistered | method not registered for the client |
| unknown | method not in the standard set |
| public | public client authenticated |
| no auth | confidential client uses no auth |
| none combined | none combined with another method |
| ok | True only when all rules hold |

## REAL-875: Open question recurrence counter audit

`tools/open_question_recurrence_counter_identity.py` counts how often each
open question recurs in a list and reports the ones that appear more than
once. Questions may be strings or dicts with id/text.

| Case | Result |
| --- | --- |
| recurs | a question appearing more than once |
| counts | number of occurrences per question |
| total | number of questions in the list |
| distinct | number of unique questions |
| not a list | input validation |
| empty | empty list yields no recurrence |
| ok | True only when no question recurs |

## REAL-874: Anchor diff report audit

`tools/anchor_diff_report_identity.py` compares two lists of anchors
(each with an id and a value) and reports added, removed, and changed
anchors between versions.

| Case | Result |
| --- | --- |
| added | anchor present only in the new version |
| removed | anchor present only in the old version |
| changed | same id, different value |
| unchanged | same id and value (omitted) |
| not a list | input validation |
| empty | empty both versions yields no drift |
| ok | True only when no drift |

## REAL-873: Perspective gap finder audit

`tools/perspective_gap_finder_identity.py` scans the identity map matrix
(section 3) and lists every cell that is not `exact`. It reports untested
(`-`) and weak (`rhyme`) cells by row and perspective, with counts.

| Case | Result |
| --- | --- |
| gap | a cell that is `-` or `rhyme` |
| exact | a cell that is `exact` (omitted) |
| summary | counts of rows, exact, rhyme, untested |
| matrix | only 9-pipe matrix rows are scanned |
| empty | empty input yields no gaps |
| ok | True only when every cell is exact |

## The identity map

`docs/identity-map.md` organizes REAL-724 to REAL-863 along three axes:
problem, perspective, and possibility. It has one row per problem, a coverage
matrix over seven perspectives (record, links, outside datum, cost, noise,
adversary, human and time), one table of built tools, and one table of open
ideas mapped to the problem they close. Use it to pick the next question and
to check a new tool from all seven perspectives.

## USRT-REAL-870: Wire TLS channel binding into the combined pipeline and fixture corpus

This follow-up adds the TLS channel binding audit (REAL-869) to the two
lock points. The audit was added but was missing from the combined
pipeline and the fixture corpus.

`tools/combined_identity_audit_pipeline_identity.py` now runs fourteen
audits: it imports the TLS channel binding tool, calls it on
`tls_bindings`/`tls_policy` fields in the sample record, and its
self-test checks a single failure. `tools/fixture_corpus_identity.py`
now holds 28 fixtures: it adds one good and one bad case for TLS
channel binding, and its count assertions and report text read 28.

| Item | Result |
| --- | --- |
| combined pipeline | fourteen audits, including TLS channel binding |
| fixture corpus | 28 fixtures, including TLS channel binding |
| map rows 856, 863 | counts updated to fourteen and twenty-eight |
| README | combined pipeline row updated to fourteen audits |
| checks | both selftests pass; map consistency ok: True |
