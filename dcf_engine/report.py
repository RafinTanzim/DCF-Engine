"""Write the results as Markdown, CSV and (if matplotlib is installed) charts."""

from __future__ import annotations

import csv
from pathlib import Path

from .analysis import grid, priced_in, run_scenarios
from .inputs import Company
from .model import Valuation, value

WACC_STEPS = [-0.02, -0.01, 0.0, 0.01, 0.02]
G_STEPS = [-0.01, -0.005, 0.0, 0.005, 0.01]
GROWTH_STEPS = [-0.04, -0.02, 0.0, 0.02]
MARGIN_STEPS = [-0.05, -0.025, 0.0, 0.025]


def _pct(x: float, places: int = 1) -> str:
    return f"{x:.{places}%}"


def _table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|---|" + "---:|" * (len(header) - 1)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])


def summary(c: Company) -> str:
    v = value(c)
    k = v.capital
    cur = c.currency
    s = [f"# {c.company} ({c.ticker})", ""]
    s += [f"Valued on {c.valuation_date:%d %B %Y}. Money in {cur} {c.unit} unless marked per share.", ""]
    s += [_table(["Result", "Value"], [
        ["**Value per share**", f"**{cur} {v.value_per_share:,.0f}**"],
        ["Share price", f"{cur} {c.share_price:,.2f}"],
        ["Difference", f"{v.upside:+.0%}"],
        ["Discount rate (WACC)", _pct(k.wacc, 2)],
        ["Terminal value as a share of enterprise value", f"{v.terminal_share:.0%}"],
    ]), ""]

    s += ["## Scenarios", "", _table(
        ["Scenario", "WACC", "Terminal growth", f"Value per share ({cur})", "Against price"],
        [[n, _pct(x.capital.wacc), _pct(x.company.terminal_growth),
          f"{x.value_per_share:,.0f}", f"{x.upside:+.0%}"] for n, x in run_scenarios(c)]), ""]

    s += ["## From operations to value per share", "", _table(["Item", f"{cur} {c.unit}", "Per share"], [
        [n, f"{a:,.0f}", f"{a / c.shares_outstanding:,.1f}"] for n, a in [
            ("Present value of the forecast", v.pv_forecast),
            ("Present value of the terminal value", v.pv_terminal),
            ("**Enterprise value**", v.enterprise_value),
            *c.bridge,
            ("**Equity value**", v.equity_value),
        ]]), ""]

    s += ["## Forecast", "", _table(
        ["Year", "Revenue", "EBIT", "Operating profit after tax", "Depreciation", "Capex", "Change in working capital", "Free cash flow", "Present value"],
        [[f"FY{y.fiscal_year % 100:02d}"] + [f"{x:,.0f}" for x in (
            y.revenue, y.ebit, y.nopat, y.depreciation, y.capex, y.change_in_nwc, y.fcff, y.present_value)]
         for y in v.years]), ""]
    if v.years[0].counted < 1:
        s += [f"Only {v.years[0].counted:.0%} of the first year is counted in present value, "
              "because cash earned before the balance sheet date is already in the bridge.", ""]

    s += ["## Sensitivity: value per share", "", "Discount rate (down) and terminal growth (across):", ""]
    g1 = grid(c, "wacc_shift", WACC_STEPS, "terminal_growth_shift", G_STEPS)
    s += [_table(["WACC"] + [_pct(c.terminal_growth + g) for g in G_STEPS],
                 [[_pct(k.wacc + w)] + [f"{x:,.0f}" for x in r] for w, r in zip(WACC_STEPS, g1)]), ""]
    s += ["Yearly revenue growth (down) and EBIT margin (across), as changes from the base case:", ""]
    g2 = grid(c, "growth_shift", GROWTH_STEPS, "margin_shift", MARGIN_STEPS)
    s += [_table(["Growth"] + [f"{m:+.1%}" for m in MARGIN_STEPS],
                 [[f"{g:+.1%}"] + [f"{x:,.0f}" for x in r] for g, r in zip(GROWTH_STEPS, g2)]), ""]

    s += ["## What the share price assumes", "",
          "Each line changes one assumption, and nothing else, until the model equals the share price.", ""]
    p = priced_in(c)
    names = {"growth_shift": "Revenue growth, every year", "margin_shift": "EBIT margin, every year",
             "wacc_shift": "Discount rate"}
    s += [_table(["Assumption", "Change needed (percentage points)"],
                 [[names[n], "no answer in range" if x is None else f"{x * 100:+.1f}"] for n, x in p.items()]), ""]
    return "\n".join(s)


def write_forecast(v: Valuation, path: Path) -> None:
    fields = ["fiscal_year", "revenue", "ebit", "nopat", "depreciation", "capex", "nwc",
              "change_in_nwc", "fcff", "counted", "years_away", "present_value"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields)
        for y in v.years:
            w.writerow([y.fiscal_year] + [round(getattr(y, k), 4) for k in fields[1:]])


def write_charts(c: Company, folder: Path) -> list[Path]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return []
    ink, muted, blue, light = "#1f2933", "#66727f", "#1f5fa8", "#a9c4e4"
    plt.rcParams.update({"font.size": 11, "text.color": ink, "axes.labelcolor": muted,
                         "xtick.color": ink, "ytick.color": ink, "axes.edgecolor": "#c8d0d8"})
    v, files = value(c), []

    fig, ax = plt.subplots(figsize=(8, 3.2), layout="constrained")
    results = run_scenarios(c)[::-1]
    for i, (name, x) in enumerate(results):
        ax.barh(i, x.value_per_share, color=blue if name.lower() == "base" else light, height=0.55)
        ax.text(x.value_per_share + 4, i, f"{x.value_per_share:,.0f}", va="center", fontweight="bold")
    ax.axvline(c.share_price, color="#b4451f", lw=1.6)
    ax.text(c.share_price, len(results) - 0.42, f"Share price {c.share_price:,.0f}",
            color="#b4451f", ha="center", va="bottom")
    ax.set_yticks(range(len(results)), [n for n, _ in results])
    ax.set_xlim(0, max(x.value_per_share for _, x in results) * 1.12)
    ax.set_xlabel(f"Value per share ({c.currency})")
    ax.set_title(f"{c.company}: value per share by scenario", loc="left", pad=32, fontweight="bold")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    files.append(folder / "scenarios.png")
    fig.savefig(files[-1], dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
    past = [(h.fiscal_year, h.revenue) for h in c.history]
    ahead = [(y.fiscal_year, y.revenue) for y in v.years]
    ax.bar([a for a, _ in past], [b / 1000 for _, b in past], color=muted, width=0.65, label="Revenue, reported")
    ax.bar([a for a, _ in ahead], [b / 1000 for _, b in ahead], color=light, width=0.65, label="Revenue, forecast")
    ax.plot([y.fiscal_year for y in v.years], [y.fcff / 1000 for y in v.years], color=blue, marker="o",
            lw=2, ms=5, label="Free cash flow, forecast")
    years = [a for a, _ in past + ahead]
    ax.set_xticks(years, [f"FY{y % 100:02d}" for y in years], fontsize=9)
    ax.set_ylabel(f"{c.currency} billion" if c.unit == "million" else f"{c.currency} thousand {c.unit}")
    ax.set_title("Revenue and free cash flow", loc="left", fontweight="bold")
    ax.legend(frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    files.append(folder / "forecast.png")
    fig.savefig(files[-1], dpi=150)
    plt.close(fig)
    return files


def write_all(c: Company, folder: str | Path) -> list[Path]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "valuation.md").write_text(summary(c), encoding="utf-8")
    write_forecast(value(c), folder / "forecast.csv")
    return [folder / "valuation.md", folder / "forecast.csv", *write_charts(c, folder)]
