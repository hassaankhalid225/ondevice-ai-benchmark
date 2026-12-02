# 04 · Device Matrix

Register every device here **before** collecting data on it. `device_id` is used in file
paths and in every record.

| device_id | Tier | Model | SoC | RAM | OS / API | Owner / source | Status |
|---|---|---|---|---|---|---|---|
| `dev-infinix-x650c` | low | Infinix X650C (Hot 8) | MediaTek Helio P22 (MT6765) | 3.7 GB | Android 9 (API 28) | Hassaan Khalid | EXP-001 complete (N=8) |
| `dev-infinix-x6515` | low | Infinix X6515 (Smart 7) | MediaTek Helio A22 (MT6761) | 3.7 GB | Android 12 (API 31) | Hassaan Khalid | EXP-002 complete (N=8) |
| _dev-xxx-yyy_ | mid | | | | | | planned |
| _dev-xxx-yyy_ | high | | | | | | planned |
| _dev-apple-iphoneXX_ | iOS (optional) | | | | | | planned |

## Phase 2 device plan (EXP-003, 4–6 devices; P2-M4)
Fill each row with `python scripts/adb/register_device.py --out experiments/devices/<device_id>.json`
(it prints the row and the `benchmark-spec/devices.yaml` entry). Do not invent models; leave TODO until the
device is in hand. Run `python scripts/adb/energy.py probe` and record the result in the "Energy" column.

| device_id (as in records) | Tier | Model | SoC | RAM | OS / API | Owner / source / dates | Energy probe | Status |
|---|---|---|---|---|---|---|---|---|
| `dev-infinix-mobility-limited-infinix-x650c` | entry | Infinix Hot 8 | Helio P22 (MT6765) | 3.7 GB | Android 9 (API 28) | Hassaan Khalid | probe 2026-12-02 (charging, 60 s): `current_now` updates ~1.27 s, step 300 µA; `voltage_now`, `charge_counter` static; no thermal status below API 29 | Phase 1 device, reuse |
| `dev-infinix-x6515` | entry | Infinix Smart 7 | Helio A22 (MT6761) | 3.73 GB | Android 12 (API 31) | Hassaan Khalid | smoke test 2026-11-22: sysfs current/voltage update ~0.21 s; charge_counter static over 30 s | Phase 1 device, reuse |
| TODO | mid | TODO | TODO | TODO | TODO | TODO | TODO | planned |
| TODO | mid | TODO | TODO | TODO | TODO | TODO | TODO | planned |
| TODO | high | TODO | TODO | TODO | TODO | TODO | TODO | planned |
| TODO (optional 6th) | mid/high | TODO | TODO | TODO | TODO | TODO | TODO | optional |

Phase 2 rule: the `device_id` key is the slug the apps write into records (`Build.MANUFACTURER` +
`Build.MODEL`), not a shortened name, so registry, knowledge base and records always match.

> **Runtime slug note (ADR-0009):** On `dev-infinix-x650c`, Android's `Build.MANUFACTURER` + `Build.MODEL` normalization emits `dev-infinix-mobility-limited-infinix-x650c` inside raw JSONL files; `benchkit` figures/tables shorten this display label to `infinix-x650c`.

## Tier guidance
- **Low:** ≤ 4 GB RAM, entry SoC (e.g. Helio G/Unisoc/Snapdragon 4-series), the common
  phone in Pakistan, so it's highly relevant for the paper's practical message.
- **Mid:** 6–8 GB RAM, Snapdragon 6/7-series, Dimensity 7000-series.
- **High:** flagship SoC (Snapdragon 8-series, Dimensity 9000-series, Tensor).

## How to register a device
1. Pick `device_id` = `dev-<brand>-<model>` (lowercase, hyphens).
2. Collect: `adb shell getprop ro.product.model`, `ro.soc.model`, `ro.build.version.release`,
   `ro.build.version.sdk`, total RAM (`adb shell cat /proc/meminfo | head -1`).
3. Add a row above and set status `ready`.
4. Borrowed devices: note the owner and dates available. Factory-reset is not required, but
   uninstall heavy background apps or note them.
