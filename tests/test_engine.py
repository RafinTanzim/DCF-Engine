from dataclasses import replace
from datetime import date
from pathlib import Path
import shutil

import pytest

from dcf_engine import InputError, load_company, value
from dcf_engine.analysis import priced_in, run_scenarios, shifted
from dcf_engine.cli import main

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def steady():
    return load_company(DATA / "template")


@pytest.fixture
def square():
    return load_company(DATA / "square_pharma")


def test_steady_company_matches_the_perpetuity_formula(steady):
    """Constant growth at a constant return must equal one closed-form line.

    Next year: profit after tax 1000 x 1.05 x 20% x 75% = 157.5. It reinvests
    5% / 25% = 20% of that, so free cash flow is 126. WACC is 10% - 4% + 9% = 15%.
    Cash arrives mid-year.
    """
    v = value(steady)
    assert v.capital.wacc == pytest.approx(0.15)
    assert v.years[0].fcff == pytest.approx(126)
    expected = 126 / (0.15 - 0.05) * 1.15 ** 0.5
    assert v.enterprise_value == pytest.approx(expected)
    assert v.value_per_share == pytest.approx((expected + 50 - 30) / 100)


def test_length_of_forecast_does_not_change_a_steady_company(steady):
    short = replace(steady, forecast=steady.forecast[:2])
    assert value(short).enterprise_value == pytest.approx(value(steady).enterprise_value)


def test_wacc_mixes_debt_and_equity(steady):
    c = replace(steady, debt_weight=0.4)
    assert value(c).capital.wacc == pytest.approx(0.6 * 0.15 + 0.4 * 0.12 * 0.75)


def test_growth_at_return_equal_to_wacc_adds_nothing(steady):
    """New investment that only earns its cost creates no value."""
    a = value(replace(steady, terminal_ronic=0.15, terminal_growth=0.05))
    b = value(replace(steady, terminal_ronic=0.15, terminal_growth=0.0))
    # Same profit base, so the only gap is the one year of growth in the base.
    assert a.terminal_value / b.terminal_value == pytest.approx(1.05)


def test_only_cash_after_the_balance_sheet_date_counts(steady):
    c = replace(steady, balance_sheet_date=date(2026, 7, 2), valuation_date=date(2026, 7, 2))
    y = value(c).years[0]
    assert y.counted == pytest.approx(182 / 365)
    assert y.years_away == pytest.approx(182 / 365 / 2)


def test_bridge_moves_equity_one_for_one(steady):
    more = replace(steady, bridge=steady.bridge + (("Land", 200.0),))
    assert value(more).equity_value - value(steady).equity_value == pytest.approx(200)


@pytest.mark.parametrize("name", ["growth_shift", "margin_shift", "wacc_shift"])
def test_priced_in_answers_reproduce_the_share_price(square, name):
    shift = priced_in(square)[name]
    assert shifted(square, **{name: shift}).value_per_share == pytest.approx(square.share_price, abs=0.01)


def test_scenarios_are_in_order(square):
    r = {n: v.value_per_share for n, v in run_scenarios(square)}
    assert r["Bear"] < r["Base"] < r["Bull"]
    assert r["Base"] == pytest.approx(value(square).value_per_share)


def test_growth_above_wacc_is_refused(steady):
    with pytest.raises(InputError, match="above terminal growth"):
        value(replace(steady, terminal_growth=0.16))


@pytest.mark.parametrize("file, old, new, message", [
    ("assumptions.csv", "beta,1.0", "beta,high", "not a number"),
    ("assumptions.csv", "beta,1.0,made up,\n", "", "missing: beta"),
    ("assumptions.csv", "valuation_date,2025-12-31", "valuation_date,31/12/2025", "YYYY-MM-DD"),
    ("forecast.csv", "2028,", "2038,", "no gaps"),
    ("historicals.csv", "capex", "spending", "missing: capex"),
])
def test_bad_files_give_a_clear_message(tmp_path, file, old, new, message):
    folder = shutil.copytree(DATA / "template", tmp_path / "c")
    text = (folder / file).read_text()
    assert old in text
    (folder / file).write_text(text.replace(old, new, 1))
    with pytest.raises(InputError, match=message):
        load_company(folder)


def test_command_line_writes_results(tmp_path):
    assert main([str(DATA / "square_pharma"), "-o", str(tmp_path)]) == 0
    assert "Value per share" in (tmp_path / "valuation.md").read_text()
    assert main([str(tmp_path / "nowhere")]) == 2
