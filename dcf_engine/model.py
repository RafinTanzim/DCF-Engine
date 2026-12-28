"""The valuation itself: cost of capital, forecast, discounting, bridge."""

from __future__ import annotations

from dataclasses import dataclass

from .inputs import Company, InputError, one_year_after


@dataclass(frozen=True)
class CostOfCapital:
    risk_free: float
    cost_of_equity: float
    after_tax_cost_of_debt: float
    wacc: float


@dataclass(frozen=True)
class Year:
    fiscal_year: int
    revenue: float
    ebit: float
    nopat: float
    depreciation: float
    capex: float
    nwc: float
    change_in_nwc: float
    fcff: float
    counted: float      # share of the year that falls after the balance sheet date
    years_away: float   # valuation date to the middle of the counted period
    present_value: float


@dataclass(frozen=True)
class Valuation:
    company: Company
    capital: CostOfCapital
    years: tuple[Year, ...]
    terminal_fcff: float
    terminal_value: float
    pv_forecast: float
    pv_terminal: float
    enterprise_value: float
    bridge_total: float
    equity_value: float
    value_per_share: float

    @property
    def upside(self) -> float:
        return self.value_per_share / self.company.share_price - 1

    @property
    def terminal_share(self) -> float:
        return self.pv_terminal / self.enterprise_value


def cost_of_capital(c: Company) -> CostOfCapital:
    """CAPM in local currency.

    A government bond yield in a country that could default already contains a
    default spread, and a country equity risk premium counts that risk again.
    The spread is therefore taken out of the yield to get the risk-free rate.
    """
    risk_free = c.government_yield - c.sovereign_default_spread
    equity = risk_free + c.beta * c.equity_risk_premium
    debt = c.pre_tax_cost_of_debt * (1 - c.marginal_tax_rate)
    wacc = (1 - c.debt_weight) * equity + c.debt_weight * debt + c.wacc_shift
    return CostOfCapital(risk_free, equity, debt, wacc)


def forecast(c: Company, wacc: float) -> tuple[Year, ...]:
    """Project free cash flow to the firm and discount it mid-period.

    Only cash flow after the balance sheet date is counted, because earlier
    cash is already in the bridge.
    """
    out = []
    revenue, nwc = c.history[-1].revenue, c.history[-1].nwc
    first_end = one_year_after(c.fiscal_year_end)
    counted_first = (first_end - c.balance_sheet_date).days / (first_end - c.fiscal_year_end).days
    to_first_end = (first_end - c.valuation_date).days / 365

    for i, a in enumerate(c.forecast):
        revenue *= 1 + a.revenue_growth
        ebit = revenue * a.ebit_margin
        nopat = ebit * (1 - a.tax_rate)
        depreciation = revenue * a.depreciation_pct
        capex = revenue * a.capex_pct
        new_nwc = revenue * a.nwc_pct
        change, nwc = new_nwc - nwc, new_nwc
        fcff = nopat + depreciation - capex - change
        counted = counted_first if i == 0 else 1.0
        # Cash earned between the balance sheet and valuation dates is not
        # compounded forward, so the time can never be negative.
        away = max(0.0, to_first_end + i - counted / 2)
        out.append(Year(
            a.fiscal_year, revenue, ebit, nopat, depreciation, capex, nwc, change,
            fcff, counted, away, fcff * counted / (1 + wacc) ** away,
        ))
    return tuple(out)


def value(c: Company) -> Valuation:
    """Run the full DCF for one company."""
    capital = cost_of_capital(c)
    wacc, g = capital.wacc, c.terminal_growth
    if wacc <= g:
        raise InputError(f"WACC ({wacc:.2%}) must be above terminal growth ({g:.2%})")
    if c.terminal_ronic <= g:
        raise InputError("terminal_ronic must be above terminal_growth")

    years = forecast(c, wacc)
    last = years[-1]
    # Growth has to be paid for: the terminal year reinvests g / RONIC of profit.
    terminal_fcff = last.nopat * (1 + g) * (1 - g / c.terminal_ronic)
    terminal_value = terminal_fcff / (wacc - g)
    # Later cash also arrives mid-year, hence the same timing as the last year.
    pv_terminal = terminal_value / (1 + wacc) ** last.years_away

    pv_forecast = sum(y.present_value for y in years)
    ev = pv_forecast + pv_terminal
    bridge = sum(amount for _, amount in c.bridge)
    equity = ev + bridge
    return Valuation(
        c, capital, years, terminal_fcff, terminal_value, pv_forecast, pv_terminal,
        ev, bridge, equity, equity / c.shares_outstanding,
    )
