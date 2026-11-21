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

### Full audit (second pass, same day)
Every number in Sections III–VII, the abstract and the contributions was then checked against
`comparisons.csv`, `summary.csv`, raw-record counts, `models/manifest.yaml` and the model files.
Further corrections:

| Paper said | Data shows / correction |
|---|---|
| Table IV and its text: 24,020 raw / 23,180 retained / 283 files | Two-device totals: 47,156 raw (571 files), 840 excluded (Hot 8 only), 46,316 retained = 38,400 measured + 7,680 warm-up + 40 baseline (Hot 8 only) + 192 unsupported + 4 errors |
| Digest parity "500/500" (unscoped) | 500/500 on each device (1,000/1,000) |
| n_N ∈ {5,7,8} (unscoped) | Hot 8 only; n_N = 8 on the Smart 7 |
| RQ2 Holm family M = 50, "18 stronger rejections" | M = 100 when both devices are pooled; 68 |
| Idle PSS p_Holm = 0.003; cold start p_Holm = 0.005 | 0.006; 0.010 (Hot 8 only, now stated) |
| Default CPU: MobileBERT p_Holm = 0.003, EfficientDet p_Holm = 0.042 | 0.005; **0.065**: EfficientDet FP32 CPU is practically but no longer statistically significant |
| Hot 8 GPU host-CPU p_Holm ≤ 0.012 | ≤ 0.022 |
| Smart 7 host CPU "96.15–102.94 % Native, R = 0.96–1.05" | CPU delegate 94.59–102.94 %, R = 0.96–1.06; MobileBERT GPU 1.16–1.18× (not mentioned before) |
| Non-kernel shares, Spearman ρ = −0.39 / p = 0.260, INT8 effects, shader warm-up 1.63–4.20 s, break-even 32→114, idle baseline, incremental PSS, 82 % of MobileBERT gap | Hot 8 values, now labelled; Smart 7 values added (ρ = −0.44, p = 0.053 pooled; GPU warm-up 0.22–0.52 s; 92 % of +6.03 ms; INT8 speeds MobileBERT GPU by ~9 %) |
| CPU model load "≥ 5 MB → 3.74–11.71×" | True for 3 of 4 ≥ 5 MB models on the Hot 8 (not MobileBERT INT8); on the Smart 7 only MobileBERT FP32 (4.83×) |
| Model-load table and figure captions: "on Infinix Hot 8" | The generated table and figure contain both devices |
| Decision matrix: Flutter PSS 108–200 MiB; GPU warm-up 1.6–4.2 s | 108–215 MiB; 0.2–4.2 s |
| Smart 7 RAM 3.6 GB | 3.7 GB (MemTotal 3,910,324 kB) |
| Bimodal Hot 8 INT8 range 71.0–77.8 ms | 71.0–77.7 ms |

Verified as correct: model sizes and SHA-256 prefixes, the 54.74 MB total, the GPU TOST p-values, the
E2E ratios, PSS ranges, NNAPI session medians, the Hot 8 break-even counts, thermal status `none` on all
records, and timer residuals ≤ 0.001 ms on both devices. The literature-derived numbers in Related Work
(cited papers) were not part of this audit.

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
- The abstract grows from about 174 to 190 words (by a script count); it is still under the 200-word target.
- One CPU result (EfficientDet FP32 on the Hot 8) loses Holm significance in the two-device family. The
  text now says so explicitly.
- The compiled PDF is still 12 pages, with 0 overfull boxes and no undefined references or citations.
