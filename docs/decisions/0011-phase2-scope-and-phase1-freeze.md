# 0011 · Phase 2 scope (self-adaptive extension) and freezing Phase 1

- **Status:** accepted
- **Date:** 2026-11-22
- **Deciders:** Hassaan Khalid
- **Affects:** whole repo layout; new `benchmark-spec/protocol-adaptive.yaml` (v1.0.0); `result-schema.json` 1.1 → 1.2 (backward compatible); new `paper-phase2/`; docs 00/01/05/PROGRESS

## Context
Phase 1 (two-device Flutter vs native benchmark, protocol v0.3.0, 46,316 retained records, IEEE
paper in `paper/`) is finished. A follow-up journal paper will turn the static decision matrix into a
self-adaptive mechanism (whole-pipeline adaptation; dependency drift as runtime uncertainty), with a
prospective co-author (TBD, pending confirmation). The follow-up needs new configurations
(threads 1/2/4, native pre-processing path), new controllers and scenarios, new record fields
(adaptation events, drift, energy) and new devices.

Constraints:
- Every Phase 1 number must stay traceable exactly as published (CLAUDE.md rules 1–3).
- Data from different protocol versions is never pooled (rule 6).
- Phase 1 data is itself not homogeneous in runtime: the Hot 8 native app linked TFLite 2.16.1,
  the Smart 7 native app linked LiteRT 2.20.0 (ADR-0010), both under protocol v0.3.0. The Flutter
  exporter writes a hard-coded `runtime_version: "2.20.0"` (not read from the library).
- The EXP-002 controlled arms `matched_1t`, `matched_4t`, `mmap_4t` (ADR-0010) were never run.

## Options considered
1. **Bump `protocol.yaml` to v1.0.0 and extend in place.** One protocol file; but it edits a
   frozen Phase 1 artifact and makes `git diff` of Phase 1 inputs non-empty.
2. **Separate `protocol-adaptive.yaml` (v1.0.0) next to the frozen `protocol.yaml` (v0.3.0).**
   Phase 1 inputs stay byte-identical; the analysis pipeline selects the protocol by the
   `protocol_version` in each record. Two files to keep consistent where they share values.
3. **Separate repository for Phase 2.** Cleanest isolation, but duplicates apps and pipeline.

## Decision
Option 2.
- Phase 1 is frozen at tag `phase1-final` (= `v0.3.0-multidevice`, commit `afaa30a`). SHA-256 of all
  tracked files under `data/raw/`, `data/processed/`, `paper/`, plus `protocol.yaml` and
  `data/exclusions.yaml`, are stored in `docs/phase2/phase1-freeze.sha256` and re-checked at the
  end of every Phase 2 session.
- Phase 2 uses `benchmark-spec/protocol-adaptive.yaml`, `version: "1.0.0"` (major bump: data is
  not comparable with v0.x). Records carry `protocol_version: "1.0.0"`.
- `result-schema.json` moves to schema 1.2: `schema_version` accepts `"1.1"` and `"1.2"`; all new
  fields are optional; every Phase 1 raw file must still validate (enforced by a test).
- Phase 2 raw data goes under `data/raw/phase2/<campaign>/<device_id>/`; processed outputs under
  `data/processed/phase2/`; paper under `paper-phase2/` (elsarticle). `paper/` is not touched.
- IDs: research questions `RQ-A1..`, hypotheses `H-A1..`, milestones `P2-M*`, experiments from
  `EXP-003`. Work happens on branch `phase2-adaptive`.
- The unrun ADR-0010 arms are not run as Phase 1 work. Their questions (threads, matched runtime)
  are covered by the Phase 2 calibration sweep under protocol v1.0.0, reported as Phase 2 data.
- The co-author is named in internal docs only as "TBD (Prof. Jialong Li, pending confirmation)"
  until the author order is confirmed; no author list contains the name before then.

## Consequences
- Phase 1 stays reproducible from its tag; reviewers can diff it against Phase 2.
- `benchkit` must route by `protocol_version` and refuse to pool v0.3.0 with v1.0.0 records.
- Phase 1 data can still inform Phase 2 as a *prior* (knowledge base), never as Phase 2 results.
- Knowledge-base entries derived from Phase 1 must be keyed by device, platform and the runtime
  actually linked (2.16.1 vs 2.20.0), not by device tier alone.
