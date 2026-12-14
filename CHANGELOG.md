# Changelog

## v0.1.0 — 2026-12-13

- **New validator `flight_check.py`** (minor bump — substantive
  new check): hover flight-time estimate from the optional
  `flight` spec section (`hover_current_a` OR `hover_power_w`,
  `usable_ratio` default 0.8, optional `min_flight_time_min`
  FAIL) and thrust-to-weight = motors x
  `max_thrust_per_motor_g` / `drone.mtom_g` (FAIL below 1.5:1,
  WARN below 2.0:1 — 2:1 is the hard minimum for a controllable
  hover; defaults + source note in `scripts/config.json`).
  Pack Wh = `battery.capacity_wh` when declared, else
  cells x 3.7 V nominal x capacity_mah / 1000. Assumptions are
  printed with every estimate (hover only, ~20 % reserve
  protects the LiPo, real flight varies).
- Section absent = NOTE + SKIP exit 0; missing hover input or
  max thrust = WARNING UNKNOWN (never silent); missing
  `drone.mtom_g` with a flight section = ERROR UNKNOWN;
  bool/non-positive numbers are errors.
- Both examples carry a good `flight` section and PASS via
  run_all (5-inch ~3.5 min, TWR 5.64:1; hexacopter ~21.9 min,
  TWR 2.40:1 — added there too so both examples exercise the
  check instead of skipping it). Schema documents the `flight`
  fields; spec template includes the section.
- Tests 65 → 78, all green. `compatibility.json`: checks list
  gains `scripts/flight_check.py`, tested with base v1.4.0
  (minimum stays >= 1.2.1).

## v0.0.3 — 2026-12-13

- **ESC margin rule in `power_check.py`**: ESC continuous rating
  must be at least 1.2x the motor max current (20–30 % headroom
  rule, `esc_margin_min` in config). A 30 A motor on a 32 A ESC
  used to pass silently; now it FAILs.
- **Burst rating checked**: `esc.burst_current_a` below the
  continuous rating is a spec error (was never read before).
- **Battery connector vs motor total**: warning over the
  connector continuous rating, error over 2x (XT30 on a 120 A
  build FAILs). Battery C-rating headroom warning above 90 %.
- Tests 60 → 65, all green against base v1.3.0. The 5-inch
  example now PASSes with 2 honest warnings (XT60 at 120 A
  theoretical max, 92 % of battery C-rating).

## v0.0.2 — 2026-12-13

- `.gitignore` for `__pycache__` / `.pytest_cache`.
- `compatibility.json`: tested with base skill v1.3.0 (minimum stays
  >= 1.2.1). No validator behaviour change; 60 tests still pass.

## v0.0.1 — 2026-11-27 (first release)

- 18 modules: Flight Controller, ESC, PDB, BMS, GPS/GNSS, IMU, VTX/VRX, Telemetry, AIO PCB, Firmware, EMI/EMC, Thermal Design, Mechanical Design, Safety System, Camera System, Sensor System, Connector System, Thermal System.
- 4 validators + require_base (exit 2 without the base skill) + run_all; 2 example specs (5-inch freestyle quad, industrial inspection hexacopter), both PASS.
- Quality rules: maturity levels (conceptual / simulated / physically verified), automatic ERC/DRC/DFM when tools are available, full error/warning/unverified log, hardware revisions with backward compatibility, professional verification for safety-critical hardware.
- Output formats: .kicad_pcb, .kicad_sch, .kicad_pro, .step, .stl, .gbr, .drl, .csv (BOM), .json, .yaml, .md, .pdf, .spice, .zip.
- Workflows: pin-by-pin check before handover; multi-pass placement + batch routing with continuous DRC, goal 0 DRC errors.
- pytest suite (unit, integration, regression, negative), CI on Python 3.10–3.13 (no 3.9 — EOL, no setup-python on ubuntu 26.04).
- Simulation policy: the skill generates inputs and calls the tool; a missing tool is BLOCKED / NOT_RUN, never a fake PASS.
