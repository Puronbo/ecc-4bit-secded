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
- This is a scaled **Lee distance** on the cyclic group `Z_2^64`, not the
  Hamming distance. The two differ. Between `0` and `2^64 − 1` the Hamming
  distance is 64 but the circular difference is 1. Between `0` and `2^63` the
  Hamming distance is 1 but the circular difference is `2^63`. Use Hamming
  distance for bit-flip errors; the circle shows a different error model.

Properties:

- `δ = 0` exactly when `c = d`. That is the unique zero.
- The arc carries `π` at every scale `r`. The zero does not move:
  `0 · r = 0` for all `r`. So zero error is scale-invariant. This holds in
  every metric: `δ = 0` exactly when the two words are equal, and a positive
  scale factor keeps that zero set. It is homogeneity, not a new theorem.
- Keep `π` as a symbol and use integers for the counts. Do not use floats.
  Then the zero test is exact.
- Repair error is `E = d_H(decoded, d)`. For one bit flip, `E = 0` always.
  For two bit flips, the decoder detects and refuses, so `E` is never reported
  as zero.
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

## Swarm review (five parallel research passes)

The five passes were quantum foundations, quantum error correction (QEC) and
post-selection, coding-theory metrics, AI weights and checkers, and prior art.
The result does not break the note. It sharpens it and adds references.

### 1. Prior art

- No indexed paper, preprint, or blog post was found that links quantum
  immortality to error-correcting codes, nearest-codeword decoding, or
  syndrome post-selection. The link appears to be new, or at least not
  published.
- The closest technical work is post-selected QEC, which discards likely-failure
  shots and improves conditional logical fidelity at an abort-rate cost
  (Aliferis–Gottesman–Preskill, `quant-ph/0703264`; `arXiv:2410.07598`).
  That is conditioning on syndrome data, not observer survival.
- Aaronson's `PostBQP = PP` (`quant-ph/0408132`) is about post-selection as a
  computational resource. It gives no survival probability.
- The quantum-immortality debate itself: Tegmark (`quant-ph/9709032`), the
  rebuttal by Mallah (`arXiv:0902.0187`), critiques by Papineau, Wallace, and
  Adlam (`arXiv:2409.05259`), and a recent cost analysis (Synthese, 2025).
- Verdict: the note's labels hold. The bridge is a `reformulation`. Quantum
  suicide is a `rhyme` and, under the Born rule, a `false friend`.

### 2. QEC is not post-selection

- Standard QEC measures the syndrome, accepts **every** outcome, and applies a
  conditional correction. No branches are thrown away.
- Genuine post-selection appears in error **detection**: the `[[4,2,2]]` code
  must discard shots where an error occurred (Science Advances, 2017).
- A post-selected probability is defined only if the accepted event has
  nonzero probability: `p = Tr[P R E S(ρ)] > 0`. Conditioning on a
  probability-zero event is undefined.
- The toy model assumes the Born rule that it would need to derive. It also
  uses channel error rates, while quantum-suicide weights are amplitude
  squared. QEC is amplitude-independent (Knill–Laflamme). The two
  "probabilities" are not the same functional.
- The toy model proves only arithmetic: if "survival" is *defined* as
  "the syndrome is decodable", then `P(survive) = P(repair)`. It does not
  prove quantum immortality, and it cannot, because the number it gives is
  the small `(1−p)^n + n p (1−p)^(n−1)`.

### 3. The metric is Lee, not Hamming

- The circle construction is a scaled Lee metric on `Z_2^64`, the standard
  circular metric. The map is the regular `2^64`-gon. `π` and `r` are unit
  normalizations; all comparisons depend on the integer circular difference.
- It is **misaligned** with bit-flip noise. Example: `0` and `2^64 − 1` are
  one step apart on the circle but 64 bit flips apart. Example: `0` and
  `2^63` are one bit flip apart but half a circle apart.
- The scale-invariance claim is homogeneity: `δ_2^k = 2^k · δ_1`. The metrics
  at different radii are similar, so they share the zero set and the nearest
  neighbours. That is true but trivial.
- A chordal distance `2r sin(πΔ/2^64)` is also a strictly increasing function
  of `Δ`. It changes no ordering.
- Conclusion: the geometry is a presentation, not new information. Keep
  Hamming distance for bit-flip repair and use the circle only as a drawing
  of the Lee model.

### 4. AI side: numbers and failure modes

- Weight protection is real and measurable. Incidents: Meta reported 6 of 419
  interruptions from silent data corruption (SDC) in a 54-day Llama 3 run.
  AEGIS found 18 SDC incidents on 13 GPUs in 35M GPU-hours (OSDI). ByteDance
  found 23 SDC-defective GPUs; only 25% were caught at burn-in (OSDI). Summit
  logged 295 double-bit errors (ACM). GPUHammer caused 56–80% accuracy drops
  with 8 bit flips (USENIX Security 2025).
- Best-of-N is retry, not repair: success is `1 − (1 − p)^N` with a perfect
  verifier. The accepted sample is drawn from a tilted distribution. With a
  noisy verifier, large `N` causes reward hacking (ICML 2025); at 25% label
  noise, best-of-N degrades beyond `N ≈ 16` (NAACL 2025).
- Formal checkers are exact only for the checked property. Tests pass but the
  intent fails: HumanEval+ cut pass@k by 19–29%; an audit overturned 26.8% of
  passing SWE-bench patches. VERINA: 72.6% code correctness, 52.3% spec
  soundness, 4.9% proof success. VerifyThisBench: 34.3% verifier acceptance,
  1.95% human-verified intent. "Verified but vacuous": 99.1% Dafny
  acceptance, 1.9% bound to a spec predicate.
- So direction 3 of the earlier list stays `exact` only for the formal
  property. A passing test is not a proof of intent.

### 5. What to do next

1. **Keep the labels.** Add the references above to the note and to
   `README.md` only when the note is published.
2. **State the toy model as a definition.** Write "survival := decodable
   syndrome". Then the equality is exact and provable, and it no longer claims
   anything about quantum suicide.
3. **Drop the "Hamming" wording in the metric.** Use "scaled Lee distance",
   and say why it does not match bit flips.
4. **Protect checkpoints with `64rawlen`.** This is the one `exact` AI use:
   encode a weight file, flip bits, decode, and compare the hash to the
   stored datum. The repo already has the tools.
5. **Measure best-of-N as selection.** Run a small experiment: fixed model,
   pass/fail checker, `N = 1…64`, plot pass rate and distribution shift. Label
   it `exact` for the measured scorer only.
6. **Do not claim a quantum result.** No theorem was found, and the measure
   problem is still open.
