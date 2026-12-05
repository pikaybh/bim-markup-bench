"""Prospective precision and historical-budget sensitivity; no network."""
from decimal import Decimal
from math import sqrt, ceil

OLD_RESERVE_PER_SLOT = Decimal("0.0615")
OLD_ACCOUNTED_PER_33 = Decimal("1.377")
CONTINGENCY = Decimal("1.25")


def halfwidth(families, tasks, q, rho):
    if families < 2 or tasks < 1 or not 0 <= q <= 1 or not 0 <= rho <= 1:
        raise ValueError("Invalid planning assumptions")
    return 1.96 * sqrt(q * (1 + (tasks - 1) * rho) / (families * tasks))


def budget(families, tasks, arms, repeats):
    if min(families, tasks, arms, repeats) < 1:
        raise ValueError("Invalid design")
    slots = families * tasks * arms * repeats
    reserve = OLD_RESERVE_PER_SLOT * slots
    empirical = OLD_ACCOUNTED_PER_33 * slots / 33
    return slots, empirical, reserve, reserve * CONTINGENCY


def required_families(tasks, q, rho, target):
    if tasks < 1 or not 0 <= q <= 1 or not 0 <= rho <= 1 or not 0 < target < 1:
        raise ValueError("Invalid precision assumptions")
    return ceil((1.96 ** 2) * q * (1 + (tasks - 1) * rho) / (tasks * target ** 2))


def main():
    assert abs(halfwidth(24, 3, .4, .2) - .172855) < .00001
    assert budget(24, 3, 2, 2)[0] == 288
    assert budget(24, 3, 2, 2)[-1] == Decimal("22.14000")
    assert required_families(3, .4, .2, .1) == 72
    assert abs(halfwidth(24, 3, 1, 1) - 1.96 / sqrt(24)) < 1e-12
    for f in (12, 24, 48, 72, 128):
        slots, emp, res, cap = budget(f, 3, 2, 2)
        print(f"{f:3d} families {slots:4d} slots: moderate={100*halfwidth(f,3,.4,.2):.2f}pp; worst={100*halfwidth(f,3,1,1):.2f}pp; historical USD={emp:.3f}; reserve USD={res:.3f}; reserve+25% USD={cap:.3f}")
    print("10pp precision: family count sensitivity (q, rho, count)")
    for q in (.2, .4, .6, 1.0):
        for rho in (0.0, .2, .5, 1.0):
            print(q, rho, required_families(3, q, rho, .1))
    print("No confirmed N, model, approved budget, or launch.")


if __name__ == "__main__":
    main()
