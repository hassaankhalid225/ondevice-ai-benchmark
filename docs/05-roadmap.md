# 05 · Roadmap

Target: arXiv preprint by **end of February 2027** (before Sakura Science FY2027 rounds and
the Sabancı PURE / USTC FuSEP application windows). Dates are targets; update when they slip.

| Phase | Goal | Exit criteria | Target |
|---|---|---|---|
| **0 · Setup** | Repo, plan, protocol, pipeline | This scaffold | 2026-11-09 ✅ |
| **1 · Literature** | 15–25 papers read, gap stated | `reading-list.md` ≥ 15 read, related-work draft in `paper/sections/02-related-work.tex` | 2026-11-23 |
| **2 · Harness apps** | Flutter + Android native apps, parity-checked | Both apps produce schema-valid JSONL; output digests match on all inputs; ADR on versions | 2026-12-14 |
| **2b · iOS (optional)** | Swift app | Same exit criteria on 1 iPhone | if device available |
| **3 · Pilot** | 1 device, 1 model, all delegates | `EXP-001` logged, pipeline produces figures, protocol issues fixed (ADR) | 2026-12-21 |
| **4 · Full collection** | All devices × configs × 8 sessions | `EXP-002…` logged, `make validate` clean | 2027-01-18 |
| **5 · Analysis** | Stats, figures, tables | `make compare figures` reproducible from `data/raw` | 2027-01-31 |
| **6 · Writing** | Full paper draft | All sections, no `\todo`, internal review | 2027-02-14 |
| **7 · Release** | arXiv + code release + conference submission | arXiv ID in README; repo tagged `v1.0.0` | 2027-02-28 |

## Risks
| Risk | Mitigation |
|---|---|
| Not enough devices | Borrow from classmates/family; low+mid+high minimum; document |
| GPU/NNAPI delegate fails on some devices | Record `unsupported`; it's a result in itself |
| `tflite_flutter` lags LiteRT versions | Pin versions, document in ADR, discuss as a threat to validity |
| Time conflict with FYP (SafarAI) and jobs | Fixed weekly slots; Phase 2 apps kept minimal |

---

# Phase 2 roadmap: self-adaptive extension

Phase 1 above is complete and frozen (`phase1-final`). Phase 2 milestones use the prefix `P2-M`
so they do not clash with the phase numbers in the table above. Dates are targets.

| Milestone | Goal | Exit criteria | Target |
|---|---|---|---|
| **P2-M0 · Scope & freeze** | Freeze Phase 1, write Phase 2 docs and ADRs | `phase1-final` tag; ADR-0011..0014 accepted | 2026-11-22 |
| **P2-M1 · Refined plan** | One-page plan to the co-author, built on the TAAS uncertainty-interaction roadmap | `docs/phase2/refined-plan.md` complete (no `[TO FILL AFTER READING]` slots left), email sent | **~2026-12-05** |
| **P2-M2 · Spec** | Adaptive protocol, schema 1.2, harness contract | `protocol-adaptive.yaml` v1.0.0; Phase 1 files still validate | 2026-12-07 |
| **P2-M3 · Loop & drift** | MAPE-K loop, native pre-processing path, drift detector, drift injection in the Flutter app | Unit tests pass; on-device parity test passes on ≥ 1 device; drift injection reproducible | 2026-12-31 |
| **P2-M4 · Devices** | 4–6 Android devices across entry/mid/high tiers registered; energy counters checked | `docs/04-device-matrix.md` rows filled; energy probe run per device | 2027-01-10 |
| **P2-M5 · Campaign** | Calibration sweep + controller × scenario sessions on all devices | `EXP-003` logged; all raw files validate | 2027-01-31 |
| **P2-M6 · Analysis** | Controller comparisons, drift and overhead metrics, figures/tables | `paper-phase2/figures` and `tables` regenerated from `data/raw` | 2027-02-14 |
| **P2-M7 · Writing** | Full journal draft (elsarticle) | All sections drafted, no `\todo` in Results | 2027-02-28 |
| **P2-M8 · Draft to co-author** | Full draft shared in Overleaf | Draft uploaded; author order confirmed | 2027-03-31 |

## Phase 2 risks
| Risk | Mitigation |
|---|---|
| Explicit XNNPACK thread options crash in `tflite_flutter` 0.12.1 (ABI mismatch seen 2026-11-21) | Fix or work around before P2-M3; if threads cannot be set on Flutter CPU, drop threads from the Flutter space and document (ADR) |
| Older LiteRT versions incompatible with the plugin's FFI bindings, so version drift cannot be injected | Inject thread-default drift and only ABI-compatible version swaps; document the limit |
| Battery fuel gauge missing or coarse on some devices | Probe each device first (ADR-0014); report energy only where the counter is usable |
| Not enough mid/high-tier devices | Borrow; minimum 4 devices across ≥ 2 tiers; state the limit |
| Co-author availability is limited | Async work: Overleaf notes and email; no blocking meetings planned |
