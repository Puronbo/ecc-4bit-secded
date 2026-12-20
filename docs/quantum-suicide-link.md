# Quantum suicide and SECDED repair: the link, ranked

This note links the quantum-suicide thought experiment to the error-correcting
code in this repository. It combines the link, the exact parts, the parts that
are not exact, and the path to make more of it exact. Items are ranked from
highest to lowest possible to make exact.

## The bridge

- **Quantum suicide** (Tegmark): a measurement kills the observer in one
  outcome and spares them in the other. Under many-worlds both branches happen.
  The observer always finds themselves in the surviving branch. This is
  **post-selection**: conditioning on "I am here".
- **ECC repair**: a received word has bit errors. The decoder picks the nearest
  valid codeword. This is also **post-selection**: conditioning on "this word is
  a valid codeword".
- The shared shape is: keep only the outcomes that satisfy a constraint. That is
  a **reformulation**, not a physical identity.

## Ranked from highest to lowest exactness

1. **SECDED bounds** — exact and tested. The 4-bit code is extended Hamming
   [8,4] with distance 4: correct 1 bit, detect 2. The 64-bit code obeys the
   same SECDED bound. See `SPEC.md`.
2. **Syndrome decoding** — exact and deterministic. The syndrome is `H·r`.
   Zero means valid; a match to a column means a one-bit error at that
   position; otherwise the error is detected but not corrected. The mapping is
   exact.
3. **Repair probability over a bit-flip channel** — exact formula. For a
   single-error-correcting code of length `n` and bit-error rate `p`:
   `P(repair) = (1-p)^n + n·p·(1-p)^(n-1)`.
4. **Header integrity (CRC-32)** — exact within the CRC-32 collision limit. The
   hash verifies, it does not correct.
5. **Toy quantum model** — exact only as a defined model: encode a qubit with a
   one-error code, let decoherence act as a bit-flip channel, then the
   survival probability equals `P(repair)` above. This is precise and testable,
   but it is a toy, not quantum suicide.
6. **Survival probability with an explicit measure** — conditional only. It is
   blocked by the measure problem: there is no canonical measure over branches.
   The audit flags this as "anthropic / measure problem — no canonical measure
   on the space of charts" (`audit/The-Fold/the-fold-problems.md`).
7. **Real quantum-suicide protection** — not exact. It is a rhyme / false
   friend. Many-worlds has no true codeword to return to, branches are weighted
   by the Born rule and not by distance, and post-selection on survival does
   not change the physical probability for an observer who has not yet run the
   experiment. No result here supports quantum immortality or gives a
   prediction from the analogy.

## Labels used by the project

- `exact` — a proved or provable statement.
- `reformulation` — the same statement in other words.
- `rhyme` — a resemblance that is not a theorem.
- `false friend` — a resemblance that breaks under test.

The bridge between quantum suicide and SECDED repair is a `reformulation`.
Quantum-suicide protection is a `rhyme` and, under the Born rule, a
`false friend`.

## What would make more of it exact

- State the quantum side as an explicit channel plus a measure, then compute
  the survival probability. That makes a theorem instead of a metaphor.
- The open piece is the measure over branches. Until a measure is fixed, "the
  observer survives" has no exact probability.
