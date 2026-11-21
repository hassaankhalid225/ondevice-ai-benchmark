# 0015 · Phase 1 paper text corrections before public release (v0.3.1)

- **Status:** accepted (pending the author's read-through and compile)
- **Date:** 2026-11-22
- **Deciders:** Hassaan Khalid
- **Affects:** `paper/sections/{00,01,03,04,05,06,07}*.tex`, `paper/one-pager.md`. **No** change to `data/raw/`, `data/exclusions.yaml`, `protocol.yaml`, analysis code, or generated figures/tables. Protocol stays v0.3.0.

## Context
While building the Phase 2 knowledge base and the `phase1-macros` generator, the Phase 1 headline
numbers were recomputed from the frozen processed files (`data/processed/comparisons.csv`,
`summary.csv`), which regenerate identically from `data/raw`. Several sentences in the two-device paper
(tag `v0.3.0-multidevice`) did not match those files. Most were carried over from the single-device
(Hot 8, EXP-001) version and were not updated when the Smart 7 data was added. The paper has not yet been
posted to arXiv, and Zenodo v2 has not been created.

| Paper said | Processed data shows |
|---|---|
| GPU kernel "strict TOST equivalence across shared configurations (0.99–1.00)" | Equivalent in 5 of 8 GPU configs. Smart 7 EfficientDet-Lite0 GPU: FP32 R = 1.19 [1.16, 1.20], INT8 R = 1.15 [1.13, 1.17], both practical, p_Holm = 0.003. Hot 8 EfficientDet INT8 GPU inconclusive (R = 1.04, p_TOST = 0.177) |
| Decode "up to 10.5×" / "4.20–10.48×", p_Holm ∈ [0.008, 0.036] | 4.20–11.49× (max: Smart 7 MobileNetV3 INT8 CPU); native 8.40–24.56 ms; p_Holm ∈ [0.016, 0.050] (all < 0.05) |
| FFI marshalling "under 5 ms", 0.88–4.63 ms, MobileBERT 11.90–18.22× | Flutter 0.65–5.65 ms, native 0.08–1.47 ms; vision 1.68–3.52× (+0.36–1.91 ms); MobileBERT 11.90–43.47× |
| Smart 7 CPU "parity stabilizes (R = 0.98–1.15)" | R = 1.00–1.25; MobileNetV3 INT8 practical (1.25 [1.18, 1.32]) |
| Smart 7 "Android 12 Go Edition" | Device: `ro.config.low_ram` unset, MemTotal 3.73 GiB, no Search Lite / Gallery Go / Maps Go / YouTube Go; Assistant Go package present. Evidence does not support "Go Edition"; author to confirm in Settings |
| Methodology: Native "pins tensorflow-lite 2.16.1" (no device qualifier) | True for the Hot 8 only. The Smart 7 Native app linked LiteRT 1.4.0 (C 2.20.0), per ADR-0010 and record `runtime_version` |

## Options considered
1. **Leave the frozen text and publish an erratum later.** Keeps the tag untouched, but it would knowingly
   publish claims the data does not support.
2. **Correct the text before the first public release, as a documented patch release (v0.3.1).** Data and
   analysis are unchanged; only the prose is brought in line with the generated outputs.

## Decision
Option 2. Edit only the affected sentences, mark each edited block with
`% corrected 2026-11-22 (ADR-0015)`, add a scope note to the EXP-001 one-pager, and release as
`v0.3.1-multidevice` after the author's read-through and a successful compile. `v0.3.0-multidevice` /
`phase1-final` stay as historical tags. The Phase 2 freeze manifest is then re-based on the new tag.

## Consequences
- The headline message changes slightly: GPU kernel parity is "mostly" (5/8), not universal, which also
  strengthens the Phase 2 motivation (device-dependent behaviour).
- The Smart 7 EfficientDet GPU kernel gap is unexplained (same LiteRT build on both stacks). It is reported
  as observed, and the cause is left open.
- The abstract grows from about 174 to 186 words (by a script count); it is still under the 200-word target.
- Other numbers in the paper were not audited in this pass. A full number-by-number audit against the
  generated tables is recommended before arXiv.
