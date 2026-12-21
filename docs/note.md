# Zero error is a decision, not a distance

A distance can say "near". It cannot say "exact" unless a datum is stored
and the comparison is byte-for-byte. This note collects the measurements
behind that claim, made on a real error-correcting code and a real checker.

## The code

One 72-bit block: 8 data bytes plus 1 parity byte. Minimum distance exactly 4.
It corrects one error and detects two.

| Errors in one block | Patterns | Repaired | Refused | Wrong |
| --- | --- | --- | --- | --- |
| 1 | 72 (all) | 72 | 0 | 0 |
| 2 | 2,556 (all) | 0 | 2,556 | 0 |
| 3 | 59,640 (all) | 0 | 14,336 | 45,304 |
| 4 | 1,028,790 (all) | 0 | 1,017,464 | 11,326 |

On a 16-byte datum (27 sealed bytes), all 1,656,360 three-bit patterns
give 373,248 exact, 1,192,488 refused, 90,624 wrong (5.47%). The code
does not promise to detect three errors, and it does not.

## Why the sidecar record

A three-bit error can look like a one-bit error to the decoder, so the
decoder flips the wrong bit and says "corrected". The SHA-256 record over
the decoded datum turns every "wrong" into "MISMATCH". The record is not a
nicety; it is the only thing that keeps the zero at that rate.

The record must be a sidecar. An in-band hash over the sealed bytes
refuses the single-bit repairs the code just made. The datum must be over
the decoded data, so that a repair counts as zero.

## The checker

A checker is an exact negative and a weak positive. Measured on the Python
compiler with 4,000 one-bit mutants per file:

| Checker | Passes | Same program | New program |
| --- | --- | --- | --- |
| C1 syntax only | 1,933 | 12 | 1,921 |
| C2 syntax + datum | 11 | 11 | 0 |
| C3 datum, line-blind | 12 | 12 | 0 |

The negative is exact for all three. The positive is exact only where a
datum is stored. A green compile is not a green program.

## The contract

A checker whose datum is program output is exact for the watched inputs
and blind outside them. The watched input set is part of the datum. A
contract that watches 4 of 28 inputs leaves 86% of the space unmeasured.

## The honest limit

The ledger says "the stored bytes came back". It does not say "the answer
is right". For model output there is no stored datum, so the ledger cannot
open. That gap is not a geometry problem. It is a missing datum.

## Reproduce

All measurements are reproducible with the tools in `tools/`. Each has a
`selftest` command. See `tools/README.md`.
