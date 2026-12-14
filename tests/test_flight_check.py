"""flight_check: hover-time estimate, TWR, UNKNOWNs, bool guards.

5-inch example: 6S 1300 mAh = 28.9 Wh, hover 18 A = ~400 W,
usable 80% -> ~3.5 min; TWR 4 x 1100 g / 780 g = 5.64:1.
"""
from conftest import (EXAMPLE_5IN, EXAMPLE_HEX, load_example, run_check,
                      write_spec)


def test_example_5inch_passes():
    r = run_check("flight_check.py", EXAMPLE_5IN)
    assert r.returncode == 0, r.stdout
    assert "Flight time estimate: ~3.5 min" in r.stdout
    assert "Thrust-to-weight: 5.64:1" in r.stdout
    assert "flight_check=PASS" in r.stdout


def test_example_hex_passes():
    r = run_check("flight_check.py", EXAMPLE_HEX)
    assert r.returncode == 0, r.stdout
    assert "Thrust-to-weight: 2.40:1" in r.stdout


def test_twr_fail(mutated):
    # 4 x 234 g / 780 g = 1.2:1, below the 1.5 fail line.
    p = mutated({"flight.max_thrust_per_motor_g": 234})
    r = run_check("flight_check.py", p)
    assert r.returncode == 1
    assert "thrust-to-weight 1.20:1 is below 1.5:1" in r.stdout


def test_twr_warn_below_2(mutated):
    # 4 x 350 g / 780 g = 1.79:1 — warning only, exit 0.
    p = mutated({"flight.max_thrust_per_motor_g": 350})
    r = run_check("flight_check.py", p)
    assert r.returncode == 0, r.stdout
    assert "WARNING" in r.stdout
    assert "below 2.0:1" in r.stdout


def test_flight_time_below_declared_min_fails(mutated):
    # Estimate ~3.5 min < declared 10 min minimum.
    p = mutated({"flight.min_flight_time_min": 10})
    r = run_check("flight_check.py", p)
    assert r.returncode == 1
    assert "below the declared minimum" in r.stdout


def test_hover_power_w_and_capacity_wh(mutated, tmp_path):
    spec = load_example()
    spec["flight"] = {"hover_power_w": 400, "min_flight_time_min": 3,
                      "max_thrust_per_motor_g": 1100}
    spec["battery"]["capacity_wh"] = 28.86
    p = write_spec(tmp_path, spec)
    r = run_check("flight_check.py", p)
    assert r.returncode == 0, r.stdout
    assert "~3.5 min" in r.stdout


def test_missing_hover_input_warns_unknown(mutated, tmp_path):
    spec = load_example()
    del spec["flight"]["hover_current_a"]
    p = write_spec(tmp_path, spec)
    r = run_check("flight_check.py", p)
    assert r.returncode == 0, r.stdout
    assert "WARNING: UNKNOWN" in r.stdout
    assert "flight time not checked" in r.stdout


def test_missing_max_thrust_warns_unknown(mutated, tmp_path):
    spec = load_example()
    del spec["flight"]["max_thrust_per_motor_g"]
    p = write_spec(tmp_path, spec)
    r = run_check("flight_check.py", p)
    assert r.returncode == 0, r.stdout
    assert "WARNING: UNKNOWN" in r.stdout
    assert "thrust-to-weight not checked" in r.stdout


def test_missing_mtom_is_error_unknown(mutated, tmp_path):
    spec = load_example()
    del spec["drone"]["mtom_g"]
    p = write_spec(tmp_path, spec)
    r = run_check("flight_check.py", p)
    assert r.returncode == 1
    assert "ERROR: UNKNOWN: drone.mtom_g missing" in r.stdout


def test_bool_hover_current_is_not_a_number(mutated):
    p = mutated({"flight.hover_current_a": True})
    r = run_check("flight_check.py", p)
    assert r.returncode == 1
    assert "must be a positive number" in r.stdout


def test_bool_usable_ratio_rejected(mutated):
    p = mutated({"flight.usable_ratio": True})
    r = run_check("flight_check.py", p)
    assert r.returncode == 1
    assert "usable_ratio must be a number in (0, 1]" in r.stdout


def test_usable_ratio_above_1_rejected(mutated):
    p = mutated({"flight.usable_ratio": 1.5})
    r = run_check("flight_check.py", p)
    assert r.returncode == 1
    assert "usable_ratio" in r.stdout


def test_absent_flight_section_skips(tmp_path):
    spec = load_example()
    del spec["flight"]
    p = write_spec(tmp_path, spec)
    r = run_check("flight_check.py", p)
    assert r.returncode == 0, r.stdout
    assert "NOTE:" in r.stdout
    assert "flight_check=SKIP" in r.stdout
