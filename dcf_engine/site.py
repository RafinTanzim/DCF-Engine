"""Write docs/data.js, the numbers behind the interactive page.

    python -m dcf_engine.site data/square_pharma

The page repeats the valuation in JavaScript (docs/model.js). The Python
results are stored next to the inputs so the tests can compare the two.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

from .analysis import run_scenarios
from .inputs import Company, load_company
from .model import value

DOCS = Path(__file__).resolve().parents[1] / "docs"


def site_data(c: Company) -> dict:
    v = value(c)
    return {
        "company": c.company,
        "ticker": c.ticker,
        "price": c.share_price,
        "priceDate": f"{c.valuation_date.day} {c.valuation_date:%B %Y}",
        "shares": c.shares_outstanding,
        "lastRevenue": c.history[-1].revenue,
        "lastNwc": c.history[-1].nwc,
        "wacc": v.capital.wacc,
        "terminalGrowth": c.terminal_growth,
        "terminalRonic": c.terminal_ronic,
        "counted": [y.counted for y in v.years],
        "yearsAway": [y.years_away for y in v.years],
        "forecast": [asdict(y) for y in c.forecast],
        "assets": sum(a for _, a in c.bridge if a > 0),
        "claims": sum(a for _, a in c.bridge if a < 0),
        "scenarios": [asdict(s) for s in c.scenarios],
        "python": {name: x.value_per_share for name, x in run_scenarios(c)},
    }


def render(c: Company) -> str:
    return ("// Made by: python -m dcf_engine.site. Do not edit by hand.\n"
            "const DATA = " + json.dumps(site_data(c), indent=1) + ";\n"
            "if (typeof module !== \"undefined\") module.exports = DATA;\n")


if __name__ == "__main__":
    target = DOCS / "data.js"
    target.write_text(render(load_company(sys.argv[1])), encoding="utf-8")
    print(f"Wrote {target}")
