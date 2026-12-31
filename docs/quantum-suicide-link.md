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

## Zero-error metric

A zero-error metric needs a known datum to measure from. Define it on one
72-bit codeword block.

- The **datum** is the sent codeword `d`.
- Map each codeword `c` to a point on a circle of radius `r`:
  `θ(c) = 2π · v(c) / 2^64`, where `v(c)` is the 64-bit data value.
- The arc distance from the datum is
  `δ(c) = 2πr · |v(c) − v(d)| / 2^64`.
- In code units this is the Hamming distance `d_H(c, d) ∈ {0,…,72}`.

Properties:

- `δ = 0` exactly when `c = d`. That is the unique zero.
- The arc carries `π` at every scale `r`. The zero does not move:
  `0 · r = 0` for all `r`. So zero error is scale-invariant.
- Keep `π` as a symbol and use integers for the counts. Do not use floats.
  Then the zero test is exact.
- Repair error is `E = d_H(decoded, d)`. For one bit flip, `E = 0` always.
  For two bit flips in the same block, the decoder detects and refuses, so `E`
  is not reported as zero. Two flips in different blocks are one flip per
  block; each block repairs.
- `exact` — the metric and its zero on a protected block.

Limits:

- At `r = 0` the arc `2πr` vanishes for every angle. Everything collapses to
  one point. This is the trivial metric `d(x, y) = 0` for all `x, y`; it cannot
  tell words apart and cannot correct errors.
- A datum that is "nothing" can still be exact: the all-zero codeword. It is
  one word among many, with nonzero Hamming distance to the others.
  "All-zero" is not "all points".
- "Nothing is everything at all times" is a `rhyme` for the ground point of
  the geometry. It is not an `exact` datum. Error correction needs distinct
  points with nonzero distance between them.

## Quantum zero field — checked

The claim: a quantum field with all parameters zero is the ground state, and
that state equals 1 bit. This phrase has no standard meaning in quantum field
theory. It mixes three different things: theory parameters, a classical field
configuration, and a quantum state. This section separates them and labels
each part.

### The count — `exact`

- For a model with `k` real parameters, the point where all are zero is one
  point. The set of zero-parameter points has size `W = 1`.
- Information in a uniform choice among `W` distinguishable states is
  `log2(W)` bits. `log2(1) = 0` bits. One state is not a choice.
- Boltzmann entropy agrees for a nondegenerate ground state:
  `S = k_B ln W = 0` for `W = 1`. A `g`-fold degenerate ground state has
  `S = k_B ln g`.
- Zero-point energy does not change the count. An oscillator in its ground
  state has energy `½ħω`, but it is still one state. Energy is not a bit
  count. To claim 1 bit, you need a second distinguishable state.
  "Zero-point energy gives 1 bit" is a `false friend`: energy and information
  are different quantities. In QFT, zero-point energy also depends on normal
  ordering or renormalization.
- In QFT, zero couplings or masses give a free theory, not a zero field. For
  a free field, the vacuum has zero field expectation and nonzero
  fluctuations. Zero-point energy is nonzero before renormalization. Setting
  field values to zero gives a classical configuration, not the quantum
  vacuum. So "all parameters zero" is a classical idealization. Label:
  `exact` inside the classical zero-parameter model; `false friend` as a
  literal quantum state.

### Where 1 bit can come from — `exact` only for the amended model

A bit is a choice between two distinguishable states. Three ways to add a
second state:

1. **Presence flag.** "Field absent" and "field present at zero" are two
   states. The choice is 1 bit. The bit lives in the presence flag, not in
   the zero values. Example: an array plus a flag "field defined".
2. **One excitation.** For one mode, vacuum `|0⟩` and one quantum `|1⟩` are
   two chosen states. The pair carries 1 bit. A bosonic mode has infinitely
   many states, and QFT has infinitely many modes, so the bit is in the
   two-state restriction.
3. **Degenerate vacuum.** Two distinct zero-field states, such as a spin-1/2
   with zero field, give 1 bit only if the label is readable and the states
   do not mix. A complex order parameter with a continuous phase is not a
   bit. Many degenerate vacua are symmetric superpositions in finite volume.
   Label: `rhyme`, or `exact` only in an explicit two-state toy model.

In all three cases the number is `log2(2) = 1`. Naming the second state does
not reformulate the original claim. It changes the claim by adding a degree
of freedom. "All parameters zero → 1 bit" is a `false friend` as stated.
"Two distinguishable states carry 1 bit" is `exact`. Label: `exact` for the
amended two-state model; `false friend` for the original claim.

### The zero codeword here — codec facts `exact`, tested

The codec has no zero field. It has a zero codeword. "Zero field" here is a
`rhyme`.

- 4-bit mode: `encode(0) = 0x00` (one byte). `decode(0x00)` returns data 0
  with no correction.
- 64-bit mode: `encode64(0)` is nine zero bytes.
- The closest other codeword is 4 bits away. In 4-bit mode there are 14 such
  words (for example `0x87`). In 64-bit mode, the codeword for data bits 0
  and 1 has weight 4. So the minimum distance from zero is 4.
- The ball of radius 1 around zero holds 9 words in 4-bit mode (1 clean + 8
  single flips) and 73 words in 64-bit mode (1 clean + 72 single flips) per
  72-bit block. Every such word repairs to zero. Two flips in the same block
  are detected and not repaired. Two flips in different blocks are one flip
  per block, so each block repairs.
- So the zero word is one normal word among `2^4` (4-bit) or `2^64`
  (64-bit). It is a valid datum, not "no data". "All-zero" is not "all
  points".

### Zero in the circle metric — `exact`

- With radius `r > 0`, `δ(c) = 0` only for the datum `c = d`. That is the
  unique zero.
- At `r = 0`, `δ = 0` for every word. Every angle collapses to one point.
  There is no second distinguishable point, so the count is again
  `log2(1) = 0` bits. This is a `reformulation` of the count above.
- At `r > 0` there is a unique zero but no second state. So the circle has a
  zero point and still carries no bit.

### Checks in this repo — `exact` for tested code facts

- `bindings/python/test_ecc.py` checks the zero vectors `(0x00, 0x00)` and
  the all-zero 64-bit block: clean decode and every single-bit repair. It
  also rejects double-bit errors within one block.
- For 4-bit mode, the test checks that all 15 nonzero codewords have weight
  at least 4, with 14 of weight 4. For 64-bit mode, it checks one weight-4
  neighbor, `encode64(3)`. The minimum distance 4 for 64-bit mode comes from
  the code construction in `SPEC.md`.
- The same file checks the repair formula by simulation at one point
  (`p = 0.01`) for one `64rawlen` zero block:
  `P = (1−p)^n + n·p·(1−p)^(n−1)`. The formula is exact for at most one flip
  per block.

Verdict: "all parameters zero → 1 bit" is a `false friend` as stated. One
zero state carries `log2(1) = 0` bits. With a second named distinguishable
state, the amended two-state model is `exact` and carries 1 bit. The zero
field itself carries zero bits.

## Trial model mapping

How the same framework applies to an AI model, such as this coding agent or
another model.

### The mapping

- Context window and weights are the **received word**. Noise is truncation,
  quantization, bit rot and adversarial input.
- Training and evaluation filters are **post-selection** on "this output is
  valid". This has the same shape as ECC repair and quantum suicide.
- The model is the **decoder**. But it has no true codeword to return to. It
  has only a learned prior.

### Ranked by exactness

1. **Protect model weights with this codec** — `exact`. `64rawlen` corrects
   1 bit and detects 2 per 72-bit block. A checksum verifies. The datum is the
   stored file, so zero error can be measured and proved. This is a real,
   testable use on any model.
2. **Decoding and loss math** — `exact`. Greedy or sampling decode and
   cross-entropy are defined operations.
3. **Best-of-N or filter post-selection** — `exact` given an explicit scorer.
   The output distribution shifts; this is measurable.
4. **"The model self-corrects like SECDED"** — `reformulation` at best. There
   is no guaranteed distance bound and no unique nearest answer.
5. **"The model persists like quantum suicide"** — `rhyme` / `false friend`.
   There are no branches, no Born measure and no observer survival.
   Post-selection on accepted outputs is not world survival.

### What would make more of it exact

- Name the channel (bit flips in stored weights), the decoder (this codec),
  and the constraint. Then the guarantee is a theorem.
- Model outputs have no stored datum. The intended answer is not kept. So
  "distance from the datum" is undefined there, and zero error cannot be
  decided. That is the real gap, not the geometry.
- The geometry makes the zero sharp. It does not create a datum where none
  exists.

## Further exploration

Five directions that extend the metric and the model mapping. Each has a label.

### 1. The zero is a fixed point across scales — `exact`

Use radius `r_k = 2^k` for scale `k`. On each circle the distance is
`δ_k(c) = 2π·r_k·Δ/2^64`. Here `Δ` is the circular difference:
`Δ = min(|v(c) − v(d)|, 2^64 − |v(c) − v(d)|)`.
The wrap term matters. Without it, a codeword opposite the datum shows the
maximum distance. `δ_k(c) = 0` gives `Δ = 0`, for every `k`. So the datum is the
same single point at all scales. That is what "scale-invariant zero" means.

### 2. Zero error after repair is decidable — `exact`

SECDED has minimum distance 4. Balls of radius 1 around each codeword do not
overlap. For a received word `r` and nearest codeword `c`:

- `d_H(r, c) = 0` → no error, `E = 0`.
- `d_H(r, c) = 1` → repaired, `E = 0` against the datum.
- `d_H(r, c) = 2` → detected, no repair reported. `E` is never claimed as zero.

The metric makes "zero error" a statement you can test.

### 3. Where a model does have a datum — `exact` for formal checks

The datum for model output is not the intended answer; that answer is not
stored. A datum exists when a formal checker exists: a JSON schema, unit
tests, a compiler, or a proof checker. Then the error is the count of failed
checks, and zero is decidable. Label: `exact` for those checks only. Label:
`reformulation` for "the model self-corrects", because the learned prior is not
a distance bound.

### 4. The measure problem in the toy model — `exact` for the toy

Post-selection needs a measure. For a filter with an explicit scorer, the
measure is the scorer's output distribution. It is normalizable and
computable. Then `P(pass)` is the sum of scores of passing outputs. That
solves the measure problem for the toy model. It does not touch the quantum
branch measure. Label: `exact` for the toy, `rhyme` for applying it to quantum
suicide.

### 5. Testable predictions in this repo — `exact`

The codec can check the formulas directly:

- Flip 1 bit in a `64rawlen` block: decode returns the datum, `E = 0`.
- Flip 2 bits in one block: decode detects and refuses.
- Flip each bit with probability `p`: measured repair rate matches
  `P = (1−p)^n + n·p·(1−p)^(n−1)`.

These checks are in `bindings/python/test_ecc.py`. They turn the metric and the
probability claim into checked facts.

### Open questions

- Is there a natural datum for a model's latent state, such as a fixed
  checkpoint? Then bit rot in storage is a channel with a true datum.
  Inference noise is not, because it is part of the calculation, not a copy
  error.
- Can multi-scale `π` geometry add anything beyond Hamming distance? It is
  Hamming distance times a scale factor. So the geometry is a presentation,
  not new information.
