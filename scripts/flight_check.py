#!/usr/bin/env python3
"""flight_check.py — flight-time estimate + thrust-to-weight ratio.

Optional spec section "flight":
  hover_current_a        hover draw in amps (pack-level), OR
  hover_power_w          hover draw in watts
  usable_ratio           usable fraction of pack energy (default 0.8)
  min_flight_time_min    optional declared minimum hover time
  max_thrust_per_motor_g max static thrust of ONE motor+prop, grams
  twr_warn_below         warn below this TWR (default 2.0)
  twr_fail_below         fail below this TWR (default 1.5)

Uses drone.mtom_g (all-up weight), battery.capacity_mah +
battery.cells (or battery.capacity_wh when declared) and the
length of the motors list.

Flight time is an ESTIMATE, not a promise: pack Wh = capacity_wh
when declared, else cells * 3.7 V (nominal LiPo) * capacity_mah /
1000; hover W = hover_power_w, else hover_current_a * cells *
3.7 V; minutes = Wh * usable_ratio / hover_W * 60. Hover only —
real flight (climbs, wind, throttle punches, an old pack) varies.

TWR = motors * max_thrust_per_motor_g / mtom_g. Below 2.0 the
craft has little control authority left in wind or recovery
(warning); below 1.5 it can barely climb out of its own descent
(error). 2:1 is the standard hard minimum for a controllable
multirotor (see config.json flight.source).

No "flight" section at all = NOTE + SKIP, exit 0 (the section is
optional). A present section with a missing hover input or a
missing max thrust is a WARNING UNKNOWN — never a silent pass.
Invalid / bool / non-positive numbers are errors; a bool is
never a number.

Exit codes: 0 = pass (or skip), 1 = fail, 2 = setup missing
(incl. base skill missing — the hard dependency).
Standard library only.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common
from common import (CREDIT, Report, check_base_or_exit, is_int, is_num,
                    load_config, load_spec)

NAME = "flight_check"
NOMINAL_CELL_V = 3.7


def positive(rep, flight, field):
    """Validate an optional positive-number flight field.

    Returns the value, or None when absent or invalid (invalid
    records an error). Bool is rejected by is_num.
    """
    v = flight.get(field)
    if v is None:
        return None
    if not is_num(v) or v <= 0:
        rep.error(f"flight.{field} must be a positive number, got {v!r}")
        return None
    return v


def main():
    ap = argparse.ArgumentParser(
        description="Estimate hover flight time and thrust-to-weight.")
    ap.add_argument("--spec", default=None, help="Drone spec JSON")
    ap.add_argument("--base-skill", default=None,
                    help="Path to ai-pcb-design-skill repo")
    args = ap.parse_args()
    check_base_or_exit(args.base_skill)

    spec_path = args.spec or str(HERE.parent / "examples"
                                  / "spec_5inch_freestyle.json")
    spec, code = load_spec(spec_path)
    if spec is None:
        return code
    cfg = load_config()
    if cfg is None:
        return 2
    rep = Report(NAME)
    defaults = cfg.get("flight") if isinstance(cfg.get("flight"), dict) \
        else {}

    def cfg_default(key, fallback):
        v = defaults.get(key)
        return v if is_num(v) and v > 0 else fallback

    flight = spec.get("flight")
    if flight is None:
        print("NOTE: no flight section in spec — flight-time and "
              "thrust-to-weight checks SKIP (declare a \"flight\" "
              "section to enable them).")
        print(f"Audit log: {NAME}=SKIP (no flight section), exit=0")
        return 0
    if not isinstance(flight, dict):
        rep.error(f"flight section must be an object, got {flight!r}")
        return rep.finish()

    hover_a = positive(rep, flight, "hover_current_a")
    hover_w_declared = positive(rep, flight, "hover_power_w")
    min_minutes = positive(rep, flight, "min_flight_time_min")
    thrust_g = positive(rep, flight, "max_thrust_per_motor_g")
    twr_warn = positive(rep, flight, "twr_warn_below") \
        or cfg_default("twr_warn_below", 2.0)
    twr_fail = positive(rep, flight, "twr_fail_below") \
        or cfg_default("twr_fail_below", 1.5)
    if twr_fail > twr_warn:
        rep.error(f"flight.twr_fail_below {twr_fail} is above "
                  f"twr_warn_below {twr_warn} — thresholds inverted, "
                  f"check the spec")
    usable = flight.get("usable_ratio")
    if usable is None:
        usable = cfg_default("usable_ratio", 0.8)
        usable_note = f"default {usable:.0%}"
    elif not is_num(usable) or not 0 < usable <= 1:
        rep.error(f"flight.usable_ratio must be a number in (0, 1], "
                  f"got {usable!r}")
        usable = None
        usable_note = "invalid"
    else:
        usable_note = f"declared {usable:.0%}"

    drone = spec.get("drone")
    mtom = drone.get("mtom_g") if isinstance(drone, dict) else None
    if mtom is None:
        rep.error("UNKNOWN: drone.mtom_g missing while a flight "
                  "section is declared — thrust-to-weight cannot be "
                  "checked without the all-up weight")
    elif not is_num(mtom) or mtom <= 0:
        rep.error(f"drone.mtom_g must be a positive number, got {mtom!r}")
        mtom = None

    battery = spec.get("battery")
    battery = battery if isinstance(battery, dict) else {}
    cells = battery.get("cells")
    capacity_mah = battery.get("capacity_mah")
    capacity_wh = battery.get("capacity_wh")
    if capacity_wh is not None and (not is_num(capacity_wh)
                                    or capacity_wh <= 0):
        rep.error(f"battery.capacity_wh must be a positive number, "
                  f"got {capacity_wh!r}")
        capacity_wh = None

    # --- flight-time estimate -------------------------------------
    if hover_a is None and hover_w_declared is None:
        if "hover_current_a" not in flight and "hover_power_w" not in flight:
            rep.warning("UNKNOWN: flight.hover_current_a / "
                        "flight.hover_power_w not declared — flight "
                        "time not checked")
    elif usable is not None:
        need_cells = capacity_wh is None or hover_w_declared is None
        cells_ok = is_int(cells) and 1 <= cells <= 12
        if need_cells and not cells_ok:
            rep.error(f"UNKNOWN: battery.cells must be an integer "
                      f"1-12 to estimate flight time, got {cells!r}")
        elif capacity_wh is None and (not is_num(capacity_mah)
                                      or capacity_mah <= 0):
            rep.error(f"UNKNOWN: battery.capacity_mah must be a "
                      f"positive number to estimate flight time, "
                      f"got {capacity_mah!r} (or declare "
                      f"battery.capacity_wh)")
        else:
            pack_wh = capacity_wh if capacity_wh is not None else \
                cells * NOMINAL_CELL_V * capacity_mah / 1000.0
            if hover_w_declared is not None:
                hover_w = hover_w_declared
                if hover_a is not None:
                    print("  NOTE: both hover_power_w and "
                          "hover_current_a declared — hover_power_w "
                          "takes precedence.")
            else:
                hover_w = hover_a * cells * NOMINAL_CELL_V
            minutes = pack_wh * usable / hover_w * 60.0
            print(f"  Flight time estimate: ~{minutes:.1f} min hover "
                  f"(pack {pack_wh:.1f} Wh, usable {usable_note} = "
                  f"{pack_wh * usable:.1f} Wh, hover {hover_w:.0f} W)")
            print(f"  Assumptions: nominal {NOMINAL_CELL_V} V/cell, "
                  f"usable {usable:.0%} of pack energy (landing with "
                  f"~20% left protects the LiPo), hover only — real "
                  f"flight varies with throttle, wind and pack age. "
                  f"An estimate, not a guarantee.")
            if min_minutes is not None and minutes < min_minutes:
                rep.error(f"estimated hover time {minutes:.1f} min is "
                          f"below the declared minimum "
                          f"{min_minutes} min — bigger pack, lighter "
                          f"craft, or lower the declared minimum")

    # --- thrust-to-weight ------------------------------------------
    if thrust_g is None:
        if "max_thrust_per_motor_g" not in flight:
            rep.warning("UNKNOWN: flight.max_thrust_per_motor_g not "
                        "declared — thrust-to-weight not checked")
    elif mtom is not None:
        motors = spec.get("motors")
        if not isinstance(motors, list) or not motors:
            rep.error("UNKNOWN: motors must be a non-empty list to "
                      "check thrust-to-weight")
        else:
            twr = len(motors) * thrust_g / mtom
            print(f"  Thrust-to-weight: {twr:.2f}:1 "
                  f"({len(motors)} motors x {thrust_g:.0f} g / "
                  f"{mtom:.0f} g MTOM)")
            if twr < twr_fail:
                rep.error(f"thrust-to-weight {twr:.2f}:1 is below "
                          f"{twr_fail}:1 — the craft can barely climb "
                          f"out of its own descent; stronger "
                          f"motor/prop or lower MTOM")
            elif twr < twr_warn:
                rep.warning(f"thrust-to-weight {twr:.2f}:1 is below "
                            f"{twr_warn}:1 — 2:1 is the hard minimum "
                            f"for a controllable hover with recovery "
                            f"margin in wind")

    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
