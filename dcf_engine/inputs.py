"""Load and check the CSV files that describe one company.

A company is a folder with five files:

    historicals.csv   reported figures, one row per fiscal year
    assumptions.csv   single numbers: dates, cost of capital, terminal value
    forecast.csv      yearly operating assumptions
    bridge.csv        items between enterprise value and equity value
    scenarios.csv     shifts applied to the base case

Percentages are written as decimals: 0.08 means 8%.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path


class InputError(ValueError):
    """The input files are missing something or do not make sense."""


HISTORY_COLUMNS = (
    "fiscal_year", "revenue", "ebit", "depreciation", "capex",
    "receivables", "inventory", "payables",
)
FORECAST_COLUMNS = (
    "fiscal_year", "revenue_growth", "ebit_margin", "tax_rate",
    "depreciation_pct", "capex_pct", "nwc_pct",
)
SCENARIO_COLUMNS = (
    "scenario", "growth_shift", "margin_shift", "capex_shift",
    "wacc_shift", "terminal_growth_shift",
)
TEXT_KEYS = ("company", "ticker", "currency", "unit")
DATE_KEYS = ("fiscal_year_end", "balance_sheet_date", "valuation_date")
NUMBER_KEYS = (
    "share_price", "shares_outstanding", "government_yield",
    "sovereign_default_spread", "equity_risk_premium", "beta",
    "pre_tax_cost_of_debt", "marginal_tax_rate", "debt_weight",
    "terminal_growth", "terminal_ronic",
)


@dataclass(frozen=True)
class HistoryYear:
    fiscal_year: int
    revenue: float
    ebit: float
    depreciation: float
    capex: float
    receivables: float
    inventory: float
    payables: float

    @property
    def nwc(self) -> float:
        return self.receivables + self.inventory - self.payables


@dataclass(frozen=True)
class ForecastYear:
    fiscal_year: int
    revenue_growth: float
    ebit_margin: float
    tax_rate: float
    depreciation_pct: float
    capex_pct: float
    nwc_pct: float


@dataclass(frozen=True)
class Scenario:
    scenario: str
    growth_shift: float = 0.0
    margin_shift: float = 0.0
    capex_shift: float = 0.0
    wacc_shift: float = 0.0
    terminal_growth_shift: float = 0.0


@dataclass(frozen=True)
class Company:
    company: str
    ticker: str
    currency: str
    unit: str
    fiscal_year_end: date
    balance_sheet_date: date
    valuation_date: date
    share_price: float
    shares_outstanding: float
    government_yield: float
    sovereign_default_spread: float
    equity_risk_premium: float
    beta: float
    pre_tax_cost_of_debt: float
    marginal_tax_rate: float
    debt_weight: float
    terminal_growth: float
    terminal_ronic: float
    history: tuple[HistoryYear, ...]
    forecast: tuple[ForecastYear, ...]
    bridge: tuple[tuple[str, float], ...]
    scenarios: tuple[Scenario, ...]
    wacc_shift: float = 0.0

    def with_scenario(self, s: Scenario) -> "Company":
        """Return a copy with one scenario's shifts applied."""
        years = tuple(
            replace(
                y,
                revenue_growth=y.revenue_growth + s.growth_shift,
                ebit_margin=y.ebit_margin + s.margin_shift,
                capex_pct=y.capex_pct + s.capex_shift,
            )
            for y in self.forecast
        )
        return replace(
            self,
            forecast=years,
            wacc_shift=self.wacc_shift + s.wacc_shift,
            terminal_growth=self.terminal_growth + s.terminal_growth_shift,
        )


def one_year_after(d: date) -> date:
    try:
        return d.replace(year=d.year + 1)
    except ValueError:  # 29 February
        return d.replace(year=d.year + 1, day=28)


def _rows(path: Path, columns: tuple[str, ...]) -> list[dict[str, str]]:
    if not path.is_file():
        raise InputError(f"Missing file: {path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        if missing:
            raise InputError(f"{path.name} is missing: {', '.join(missing)}")
        rows = [r for r in reader if any((v or "").strip() for v in r.values() if isinstance(v, str))]
    if not rows:
        raise InputError(f"{path.name} has no rows")
    return rows


def _number(text: str | None, where: str) -> float:
    try:
        return float((text or "").replace(",", "").strip())
    except ValueError:
        raise InputError(f"{where}: '{text}' is not a number") from None


def _table(path: Path, columns: tuple[str, ...], cls):
    out = []
    for line, row in enumerate(_rows(path, columns), start=2):
        values = {}
        for c in columns:
            if c == "scenario":
                values[c] = row[c].strip()
            elif c == "fiscal_year":
                values[c] = int(_number(row[c], f"{path.name} line {line}, {c}"))
            else:
                values[c] = _number(row[c], f"{path.name} line {line}, {c}")
        out.append(cls(**values))
    return tuple(out)


def load_company(folder: str | Path) -> Company:
    """Read a company folder, check it, and return a Company."""
    folder = Path(folder)
    raw = {r["key"].strip(): r["value"].strip()
           for r in _rows(folder / "assumptions.csv", ("key", "value"))}
    missing = [k for k in TEXT_KEYS + DATE_KEYS + NUMBER_KEYS if not raw.get(k)]
    if missing:
        raise InputError(f"assumptions.csv is missing: {', '.join(missing)}")

    dates = {}
    for k in DATE_KEYS:
        try:
            dates[k] = date.fromisoformat(raw[k])
        except ValueError:
            raise InputError(f"assumptions.csv, {k}: use YYYY-MM-DD") from None

    company = Company(
        **{k: raw[k] for k in TEXT_KEYS},
        **dates,
        **{k: _number(raw[k], f"assumptions.csv, {k}") for k in NUMBER_KEYS},
        history=_table(folder / "historicals.csv", HISTORY_COLUMNS, HistoryYear),
        forecast=_table(folder / "forecast.csv", FORECAST_COLUMNS, ForecastYear),
        bridge=tuple(
            (r["item"].strip(), _number(r["amount"], f"bridge.csv, {r['item']}"))
            for r in _rows(folder / "bridge.csv", ("item", "amount"))
        ),
        scenarios=_table(folder / "scenarios.csv", SCENARIO_COLUMNS, Scenario),
    )
    check(company)
    return company


def check(c: Company) -> None:
    """Stop on inputs that would give a meaningless answer."""
    years = [h.fiscal_year for h in c.history] + [f.fiscal_year for f in c.forecast]
    if years != list(range(years[0], years[0] + len(years))):
        raise InputError("Fiscal years must run in order with no gaps, history then forecast")
    if c.history[-1].fiscal_year != c.fiscal_year_end.year:
        raise InputError("fiscal_year_end must be the end of the last historical year")
    first_end = one_year_after(c.fiscal_year_end)
    if not c.fiscal_year_end <= c.balance_sheet_date < first_end:
        raise InputError("balance_sheet_date must fall in the first forecast year")
    if not c.balance_sheet_date <= c.valuation_date < first_end:
        raise InputError("valuation_date must be on or after balance_sheet_date, in the first forecast year")
    if c.shares_outstanding <= 0 or c.share_price <= 0:
        raise InputError("shares_outstanding and share_price must be above zero")
    if not 0 <= c.debt_weight < 1:
        raise InputError("debt_weight must be between 0 and 1")
    if any(not 0 <= f.tax_rate < 1 for f in c.forecast):
        raise InputError("tax_rate must be between 0 and 1")
    if c.terminal_ronic <= c.terminal_growth:
        raise InputError("terminal_ronic must be above terminal_growth")
