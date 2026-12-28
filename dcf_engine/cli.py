from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analysis import run_scenarios
from .inputs import InputError, load_company
from .model import value
from .report import write_all


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dcf_engine", description="Value a company from a folder of CSV files.")
    parser.add_argument("folder", help="company folder, for example data/square_pharma")
    parser.add_argument("-o", "--output", help="where to write results (default: output/<folder name>)")
    args = parser.parse_args(argv)
    try:
        c = load_company(args.folder)
        v = value(c)
        scenarios = run_scenarios(c)
        files = write_all(c, args.output or Path("output") / Path(args.folder).resolve().name)
    except InputError as e:
        print(f"Input problem: {e}", file=sys.stderr)
        return 2
    print(f"{c.company} on {c.valuation_date}")
    print(f"  Value per share  {c.currency} {v.value_per_share:,.0f}")
    print(f"  Share price      {c.currency} {c.share_price:,.2f} ({v.upside:+.0%})")
    print(f"  WACC             {v.capital.wacc:.2%}")
    for name, x in scenarios:
        print(f"  {name:<16} {c.currency} {x.value_per_share:,.0f}")
    print("Wrote " + ", ".join(str(f) for f in files))
    return 0
