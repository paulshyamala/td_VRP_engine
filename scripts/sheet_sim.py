"""The Excel payoff sheet, column for column, in Python.

Mirrors the Excel formulas exactly (D alive, E coupon, F called,
G redemption) and checks six paths against EXPECTED: TD's four examples
plus two tests of our own. tests/test_note.py checks note.py against the same paths.

No dependencies. Run from the repo root:
    python3 scripts/sheet_sim.py
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "tests" / "fixtures" / "td_example_paths.csv"

# path -> (total coupons, total redemption, grand total, coupons paid, call month)
EXPECTED = {
    "ex1":           (0.00,     66425.87,  66425.87,  0,  None),
    "ex2":           (27300.00, 100000.00, 127300.00, 39, None),
    "ex3":           (8400.00,  100000.00, 108400.00, 12, 12),
    "ex4":           (58800.00, 100000.00, 158800.00, 84, None),
    "dip_recover":   (44100.00, 100000.00, 144100.00, 63, None),
    "on_the_line":   (58800.00, 100000.00, 158800.00, 84, None),
}


def sheet(path, I0=4198.56, P=100000, rate=0.007, first_call=12):
    """path: {k: closing level}. Missing months count as 0, like blank cells."""
    barrier, call_level = 0.75 * I0, 1.05 * I0          # B4, B5: computed, never typed
    coupons = redemption = paid = 0
    call_month = None
    alive_prev = called_prev = None
    for k in range(1, 85):
        level = path.get(k, 0.0)                                       # B
        alive = 1 if k == 1 else (0 if called_prev == 1 else alive_prev)  # D
        coupon = P * rate if (alive and level >= barrier) else 0          # E
        called = 1 if (alive and k >= first_call and level >= call_level) else 0  # F
        if called:                                                        # G
            redeem = P
        elif alive and k == 84:
            redeem = P if level >= barrier else max(P * level / I0, P / 100)
        else:
            redeem = 0
        coupons += coupon
        redemption += redeem
        paid += coupon > 0
        if called:
            call_month = k
        alive_prev, called_prev = alive, called
    return (round(coupons, 2), round(redemption, 2),
            round(coupons + redemption, 2), paid, call_month)


def load_paths():
    paths = {f"ex{i}": {} for i in range(1, 5)}
    with open(CSV) as f:
        for rec in csv.DictReader(f):
            for name in paths:
                if rec[name]:
                    paths[name][int(rec["k"])] = float(rec[name])
    # Dip and recover: below the barrier in months 20-40, ends at 3,500.
    paths["dip_recover"] = {k: 3000.0 if 20 <= k <= 40 else 3500.0 for k in range(1, 85)}
    # Exactly on the line: month 30 closes at 0.75 * 4198.56 = 3148.92.
    paths["on_the_line"] = {k: 3500.0 for k in range(1, 85)}
    paths["on_the_line"][30] = 3148.92
    return paths


def main():
    bad = 0
    for name, path in load_paths().items():
        got = sheet(path)
        ok = got == EXPECTED[name]
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name:12} {got}" + ("" if ok else f"  expected {EXPECTED[name]}"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
