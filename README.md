# DCF Engine

A small Python tool that values a company from a folder of CSV files. It estimates the cash the business will produce, discounts it to today, adds what else shareholders own, and shows how much the answer moves when the assumptions change.

The worked example is **Square Pharmaceuticals PLC**, listed on the Dhaka Stock Exchange.

**[Try it in your browser](https://rafintanzim.github.io/DCF-Engine/)**: move the sliders and watch the value change.

## Result: Square Pharmaceuticals, 21 December 2026

| Scenario | Discount rate | Long-run growth | Value per share | Against the BDT 211.20 price |
|---|---:|---:|---:|---:|
| Bear | 16.5% | 4.5% | BDT 226 | +7% |
| **Base** | **15.0%** | **5.5%** | **BDT 317** | **+50%** |
| Bull | 14.0% | 6.0% | BDT 403 | +91% |

![Value per share by scenario](output/square_pharma/scenarios.png)

**How to read the gap.** Square holds about BDT 121 a share in cash, bonds, listed securities and stakes in sister companies, more than half its share price. Taking those at book value, and allowing for the dividend just declared, the market is paying only about 4.9 times last year's after-tax operating profit for the medicine business.

There are two explanations. The shares may be cheap, or investors may not believe the cash will reach them. If the cash and investments were worth only half their book value to shareholders, the base case would fall to about BDT 256.

The full tables, including sensitivity and what the share price already assumes, are in [output/square_pharma/valuation.md](output/square_pharma/valuation.md).

## Run it

Python 3.10 or later. The engine needs no packages; `matplotlib` is only for the charts and `pytest` for the tests.

```bash
pip install -r requirements.txt
python -m dcf_engine data/square_pharma
python -m pytest
```

## Value another company

1. Copy `data/template` to `data/your_company`.
2. Replace the numbers in its five files.
3. Run `python -m dcf_engine data/your_company`.

| File | What goes in it |
|---|---|
| `historicals.csv` | Reported revenue, EBIT, depreciation, capex and working capital |
| `assumptions.csv` | Dates, share price, cost of capital, long-run growth. The `type` column separates facts from judgement |
| `forecast.csv` | Growth, margin, tax, capex and working capital for each future year |
| `bridge.csv` | Cash, investments, debt and other claims |
| `scenarios.csv` | Changes to the base case for each scenario |

Percentages are decimals, so 8% is `0.08`. If a file has a gap or a wrong value, the tool stops and says where. It suits ordinary operating companies, not banks or insurers, whose debt is part of their business.

The web page in `docs` shows Square Pharmaceuticals only. After changing its inputs, run `python -m dcf_engine.site data/square_pharma` to update the page.

## How it works

1. **Free cash flow** = EBIT after tax + depreciation − capex − increase in working capital.
2. **Discount rate** = risk-free rate + beta × equity risk premium, mixed with the after-tax cost of debt if there is any.
3. **Terminal value** = next year's profit × (1 − growth ÷ return on new investment) ÷ (discount rate − growth). Faster growth needs more investment, so it can't raise the value for free.
4. **Timing.** Cash is assumed to arrive mid-year. Only cash earned after the balance sheet date is counted, because earlier cash is already in the bank balance.
5. **Value per share** = (value of operations + cash and investments − debt and other claims) ÷ shares.

### Adjusting for Bangladesh

- **Country risk is counted once.** Bangladesh's bond yield (8.28%) already includes a premium for government default risk (4.67%), and so does its equity risk premium (11.35%). The engine takes the default spread out of the yield first: 8.28% − 4.67% + 11.35% = 14.96%.
- **Beta is set to 1.0.** The published 5-year figure is 0.10, which would make this share almost risk-free. That is too low to be a fair measure of business risk.
- **Tax rises over time.** Square's effective rate was about 19% last quarter, partly because a subsidiary still pays a reduced rate. The forecast moves to the full 22.5% by FY34.

## What could make this wrong

- **The forecasts are judgement calls.** Sales grew 4% in the latest quarter, against 10.6% a year over the past four years. The base case assumes 7% this year, then 9%.
- **The bond yield is low.** It came from one auction in November 2026, of a bond with under six years left. Ten-year yields were above 10% in January 2026. Each extra percentage point on the discount rate takes off about BDT 19 a share.
- **Sister companies are at book value.** Square Fashions and Square Hospitals are not listed, so they have no market price to check against.
- **Patent rules are not modelled.** Bangladesh's drug makers have benefited from patent exemptions for least developed countries. Losing them could hurt margins; the bear case takes 4 points off the margin.
- **The dividend timing is assumed.** The model deducts the BDT 13 dividend declared on 15 December 2026 and treats the 21 December share price as ex-dividend.

This project is for learning. It is not investment advice.

## Sources

1. Five years of revenue, EBIT, depreciation, capex and working capital: [StockAnalysis](https://stockanalysis.com/quote/dse/SQURPHARMA/financials) (data from S&P Global)
2. Balance sheet at 30 September 2026, shares and tax: [Square Pharmaceuticals, first quarter report 2026-27](https://www.squarepharma.com.bd/SPL%201st%20QTR%20Report%202026-27.pdf) (unaudited)
3. Government bond yield: [Bangladesh Bank, auction result, 10 November 2026](https://www.bb.org.bd/mediaroom/press_release/press/pr14380_20261111.pdf)
4. Default spread and equity risk premium: [Aswath Damodaran, NYU Stern, January 2026](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ctryprem.html)
5. Corporate tax rates for FY27: [United News of Bangladesh](https://unb.com.bd/category/Bangladesh/budget-26-27-no-change-in-corporate-tax-rates/187943)
6. Share price on 21 December 2026: [Investing.com](https://in.investing.com/equities/square-pharmaceuticals-ltd)
7. Dividend: [Dhaka Tribune, 15 December 2026](https://www.dhakatribune.com/business/427618/square-pharma-declares-130%25-cash-dividend-at-60th)
8. Investment plan and latest quarter: [The Business Standard](https://www.tbsnews.net/node/1598531)
9. Inflation of 7.97% in November 2026: [The Financial Express](https://thefinancialexpress.com.bd/economy/inflation-drops-to-52-month-low-at-797pc)
10. Earlier bond yields: [CEIC](https://www.ceicdata.com/en/indicator/bangladesh/long-term-interest-rate)
