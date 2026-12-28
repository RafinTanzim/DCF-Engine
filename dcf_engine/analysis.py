"""Questions asked of the finished model: what if, and what is priced in?"""

from __future__ import annotations

from typing import Callable

from .inputs import Company, Scenario
from .model import Valuation, value


def shifted(c: Company, **shifts: float) -> Valuation:
    return value(c.with_scenario(Scenario("shift", **shifts)))


def run_scenarios(c: Company) -> list[tuple[str, Valuation]]:
    return [(s.scenario, value(c.with_scenario(s))) for s in c.scenarios]


def grid(c: Company, row: str, rows: list[float], col: str, cols: list[float]) -> list[list[float]]:
    """Value per share for every pair of shifts."""
    return [[shifted(c, **{row: r, col: k}).value_per_share for k in cols] for r in rows]


def solve(f: Callable[[float], float], target: float, low: float, high: float) -> float | None:
    """Find x with f(x) = target by bisection, or None if it is out of range."""
    a, b = f(low) - target, f(high) - target
    if a * b > 0:
        return None
    for _ in range(100):
        mid = (low + high) / 2
        m = f(mid) - target
        if a * m <= 0:
            high = mid
        else:
            low, a = mid, m
    return (low + high) / 2


def priced_in(c: Company) -> dict[str, float | None]:
    """Reverse DCF: change one assumption until the model equals the share price."""
    def per_share(name: str) -> Callable[[float], float]:
        return lambda x: shifted(c, **{name: x}).value_per_share

    base = value(c).capital.wacc
    lowest = c.terminal_growth - base + 0.005
    return {
        "growth_shift": solve(per_share("growth_shift"), c.share_price, -0.40, 0.40),
        "margin_shift": solve(per_share("margin_shift"), c.share_price, -0.60, 0.60),
        "wacc_shift": solve(per_share("wacc_shift"), c.share_price, lowest, 1.0),
    }
