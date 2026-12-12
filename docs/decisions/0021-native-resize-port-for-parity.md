# 0021 · Native pre-processing resize: exact port of the Dart `copyResize` (parity fix)

- **Status:** accepted under delegation (2026-12-12). The author asked the agent to do the remaining work; the author
  still has to read this ADR. Parity must be re-checked on a device before any campaign data (EXP-003 §10.3).
- **Date:** 2026-12-12
- **Deciders:** Hassaan Khalid (delegated to the AI agent; review pending)
- **Affects:** `apps/flutter_bench` (Android native pre-processing path `AdaptiveChannels.kt`, new
  `DartLinearResize.kt` and its JVM test, Dart golden test, parity integration test comment),
  `benchmark-spec/harness-contract.md` §3 (Phase 1 deviation note) and §7.2, EXP-003 §10.3. No protocol value
  changes (2.0.0 draft); the parity tolerance stays provisional (4 levels) until frozen.

## Context
The first dev device test with the official Phase 2 models (2026-12-12, Smart 7, EXP-003 §10.3) failed the
Dart-vs-native pre-processing parity test (harness-contract §7.2):

| model / precision | max \|dart − native\| | digest mismatches (of 50) |
|---|---|---|
| `mobilenetv3_large_imagenet` fp32 | 220 | 11 |
| `mobilenetv3_large_imagenet` int8 | 220 | 22 |
| `efficientdet_lite0_coco` int8 | 152 | 17 |
| `mobilenetv3_large` stand-in fp32 / int8 | 0.28 (≈ 72/255) / 72 | 0 / 0 |
| `efficientdet_lite0` stand-in fp32 / int8 | 0.0157 (4/255) / 0.0157 | 0 / 0 |

Cause, from the code:
- Dart path: `image` package 4.12.0 `decodeImage` → `copyResize(linear)`. For the uint8 fast path
  (`_resize_bytes.dart`, `_resizeLinear`) the source position of output pixel x is `x · (W_src / W_dst)`
  (no half-pixel offset), interpolated from the 2 × 2 neighbours in double precision and truncated to 8 bits.
- Native path: `BitmapFactory.decodeByteArray` → `Bitmap.createScaledBitmap(filter = true)`. Skia samples at pixel
  centres, `(x + 0.5) · (W_src / W_dst) − 0.5`.
- At the Phase 2 downscale (about 640 → 224, factor ≈ 2.9) the two grids are offset by almost one source pixel, so
  every edge lands in a different place. The Phase 1 stand-ins hid this: their outputs are constant (no digest can
  differ) and the Phase 1 inputs are already 320 × 320, so the 320-pixel detector did no resize (only the decoders
  differ: 4/255) while the 224-pixel classifier did (72/255).

Desk check in the container (scratchpad scripts, not committed; the 50 inputs fetched and SHA-256-verified against
`models/inputs-phase2.yaml`):
- A Python port of `_resizeLinear` reproduces the Dart output exactly (max diff 0, 100 tensors: 50 inputs × 224 and
  320).
- A half-pixel-centre bilinear on libjpeg-turbo-decoded pixels (Pillow; Android's `BitmapFactory` also uses
  libjpeg-turbo) differs from the Dart output by up to 228 (224 px) and 143 (320 px), close to the device's 220 / 152.
  So the sampling grid explains the failure.
- `copyResize` applied to the libjpeg-turbo-decoded pixels differs from the Dart output by at most **3** levels (both
  sizes), mean ≈ 0.5: that is the decoder difference alone (full-resolution decoded pixels differ by ≤ 4).
- The Kotlin port (`DartLinearResize.kt`), compiled and run on the JVM on the Dart-decoded pixels, gives the Dart
  output **bit for bit** (max diff 0, 100 tensors).

## Options considered
1. **Port the Dart resize to Kotlin** (`DartLinearResize`). The `image` package is pure Dart, pinned in
   `pubspec.lock` and readable, so the port can be exact and is testable on the JVM. Cost: the native path no longer
   uses Skia's scaler, so it is not the "idiomatic Android" resize; it is the same algorithm as the Dart path written
   in Kotlin. Decoding (the larger share of pre-processing time) stays native (libjpeg-turbo).
2. **Make the Dart path match Skia.** Skia's bilinear is internal (fixed-point, version-dependent across Android
   releases); an exact Dart copy cannot be guaranteed across devices. Rejected.
3. **Keep both and widen the tolerance.** A 220-level difference is not "the same input": 11–22 of 50 model outputs
   changed. RQ1 configurations mix both paths (`cpudef_*_dart` vs `cpu*_native`, ADR-0019 item 3), so latency would
   be compared across different work and different answers. Rejected.
4. **Remove the decoder difference too** (lossless PNG copies of the inputs, or native decoding of a raw RGB buffer).
   Makes tensors identical by construction but changes the decode workload away from the JPEG pipeline a real app
   runs, and departs from ADR-0019 item 2 (original files, not re-encoded). Kept only as the fallback below.

## Decision
Option 1. The native path decodes with `BitmapFactory` (ARGB_8888), reads the pixels and resizes with
`DartLinearResize.resize`, an exact port of `copyResize(..., Interpolation.linear)` from `image` 4.12.0, then applies
the same element rule as the Dart path (`float01` v / 255 computed in double then stored as float, `int8c` v − 128,
`float255` v, `uint8` v). Two tests share one golden so that a change on either side is caught: the Dart test
`test/adaptive/resize_parity_golden_test.dart` and the JVM test `android/app/src/test/.../DartLinearResizeTest.kt`
(same synthetic 37 × 29 pattern, same SHA-256 for 11 × 11 and 50 × 50).

The parity acceptance rule is unchanged (harness-contract §7.2): max tensor difference ≤ the provisional tolerance of
4 levels, and identical `output_digest` for all 50 inputs, for every vision model and precision in the campaign.

**If parity still fails** after this change (a digest differs because of the decoders alone, or the device decoder
differs from libjpeg-turbo by more than 4 levels): record the failing inputs and the values in EXP-003, do not start
the campaign, and bring the case to the author. The fallback is option 4 (a decision that needs its own ADR because it
changes ADR-0019 item 2).

## Consequences
- The native path's resize is no longer the `android_native_bench` (Phase 1) algorithm. Phase 2 compares Dart and
  native *pre-processing paths* as two configurations of one Flutter app, where functional equivalence matters more
  than using Skia; the paper must say that the native path decodes natively and resizes with a Kotlin port of the Dart
  algorithm, so it measures channel and decoder cost rather than Skia's scaler.
- **Phase 1 implication (for the author; Phase 1 is frozen at `phase1-final`, nothing was changed).** The Phase 1
  contract said both apps' resizes were "bilinear, algorithmically identical". They were both 2 × 2 bilinear with the
  same amount of work per output pixel, but with different sampling grids, so their pixels differed for the 224-pixel
  classifier. No Phase 1 result depends on the pixel values (the stand-in models give constant outputs, so output
  digests could not differ), but the pre-processing stage timed two slightly different routines. Harness-contract §3 now notes
  this; whether the Phase 1 paper needs an erratum or a threat sentence is the author's call.
- `copyResize(linear)` does no low-pass filtering before a ≈ 2.9× downscale, so it aliases fine detail. That affects
  both paths equally and is what a typical Flutter developer gets; model accuracy is not an RQ1 measure.
- If the `image` package is upgraded, the Dart golden test fails first; the port must be re-checked before data.
- Next device step: re-run the parity integration test (EXP-003 §10.3, step 3) and log max diff and digest mismatches.
