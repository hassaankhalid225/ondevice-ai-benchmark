# 0014 · Energy measurement method for Phase 2

- **Status:** proposed (final choice per device after the energy probe)
- **Date:** 2026-11-22
- **Deciders:** Hassaan Khalid
- **Affects:** `protocol-adaptive.yaml` (`energy`), `result-schema.json` 1.2 (energy fields), `scripts/adb/`, `experiments/EXP-003-adaptive.md`, paper-phase2 §Evaluation/§Threats

## Context
Phase 2 promises energy results on 4–6 devices. Phase 1 planned a charge-counter proxy but never
collected it (all sessions were tethered). No external power monitor is available. Energy must be
comparable between controllers on the same device; cross-device absolute comparisons are secondary.

## Options considered
1. **External power monitor** (e.g. a bench monitor powering the phone through battery terminals).
   Accurate, high sampling rate. Not available; needs battery bypass that many modern phones do not
   allow without disassembly; does not scale to 4–6 borrowed devices.
2. **Fuel gauge: `BATTERY_PROPERTY_CHARGE_COUNTER` (µAh).** Available on most devices; coarse
   (resolution and update interval vary by vendor, often seconds); charge, not energy.
3. **Fuel gauge: `BATTERY_PROPERTY_CURRENT_NOW` (µA) × battery voltage (`EXTRA_VOLTAGE`, mV),
   integrated over time → mJ.** Closer to energy; sign convention, averaging filter and update
   interval vary by vendor; some devices return 0 or a constant.
4. **Software power models** (Batterystats / power_profile.xml estimates). Model-based estimates,
   not measurements; vendor profiles are often inaccurate. Rejected as primary.

## Decision
Fuel-gauge measurement, chosen per device after a probe:
- **Probe first** (`scripts/adb/energy_probe`): for each device record whether `CURRENT_NOW` and
  `CHARGE_COUNTER` are non-zero and change, their sign convention, effective update interval and
  resolution (sampling at 100 ms for 2 min idle and 2 min under load).
- **Primary:** option 3 (`energy_mj`, `energy_method: current_voltage`) where `CURRENT_NOW` updates at
  ≤ the protocol's required interval; **cross-check / fallback:** option 2 (`charge_uah_delta`,
  `energy_method: charge_counter`).
- Energy runs are **unplugged**, separate from latency runs, long enough to cover many fuel-gauge
  updates (duration in `protocol-adaptive.yaml`), with an idle-app baseline of the same length on the
  same device; reported as energy per inference above idle.
- No USB during energy runs. The app runs the scripted session autonomously and the data is pulled
  afterwards. Wireless ADB is not used during energy runs (it keeps Wi-Fi on).
- Same battery window (e.g. 50–90 %), screen brightness and airplane mode as the protocol.

## Limitations (to state in the paper)
- Whole-device measurement: includes screen, OS and other processes; only differences between
  controllers on the same device, under the same conditions, are interpreted.
- Fuel-gauge resolution, filtering and update interval are vendor-specific and coarse compared with a
  power monitor; short effects (single switches) cannot be resolved.
- Battery voltage, temperature and state of charge change the readings; mitigated by the battery
  window, alternating controller order, and repeated sessions.
- Devices whose counters fail the probe are reported as "energy not measured", not estimated.
- This is weaker evidence than an external monitor; it limits claims, and is the main reason IEEE IoT
  Journal is not the current target.

## Consequences
- Records gain `energy_mj`, `charge_uah_delta`, `energy_method`, `energy_sample_interval_ms`.
- An energy probe step is added to device registration (`docs/04-device-matrix.md`).
- Energy results are presented per device, as ratios between controllers, with CIs over sessions.
