// The same valuation as dcf_engine/model.py, so the page can recalculate
// while a slider moves. tests/test_site.py checks that the two agree.

const NO_CHANGE = { growth: 0, margin: 0, capex: 0, wacc: 0, terminalGrowth: 0, cash: 1 };

function valueShare(d, change) {
  const s = { ...NO_CHANGE, ...change };
  const wacc = d.wacc + s.wacc;
  const g = d.terminalGrowth + s.terminalGrowth;
  if (wacc <= g) return null;

  let revenue = d.lastRevenue, nwc = d.lastNwc, pvForecast = 0, nopat = 0;
  const years = d.forecast.map((a, i) => {
    revenue *= 1 + a.revenue_growth + s.growth;
    const ebit = revenue * (a.ebit_margin + s.margin);
    nopat = ebit * (1 - a.tax_rate);
    const nextNwc = revenue * a.nwc_pct;
    const fcff = nopat + revenue * a.depreciation_pct - revenue * (a.capex_pct + s.capex) - (nextNwc - nwc);
    nwc = nextNwc;
    const present = fcff * d.counted[i] / Math.pow(1 + wacc, d.yearsAway[i]);
    pvForecast += present;
    return { year: a.fiscal_year, revenue, ebit, fcff, present, counted: d.counted[i] };
  });

  const last = d.yearsAway[d.yearsAway.length - 1];
  const terminal = nopat * (1 + g) * (1 - g / d.terminalRonic) / (wacc - g);
  const pvLater = terminal / Math.pow(1 + wacc, last);
  const owned = d.assets * s.cash + d.claims;
  return {
    wacc, terminalGrowth: g, years,
    growth: Math.pow(revenue / d.lastRevenue, 1 / years.length) - 1,
    margin: years.reduce((t, y) => t + y.ebit, 0) / years.reduce((t, y) => t + y.revenue, 0),
    parts: { forecast: pvForecast / d.shares, later: pvLater / d.shares, owned: owned / d.shares },
    perShare: (pvForecast + pvLater + owned) / d.shares,
  };
}

// Change one assumption, keep the rest, until the model equals the target.
function solveFor(d, change, name, target, low, high) {
  const f = (x) => {
    const r = valueShare(d, { ...change, [name]: x });
    return r === null ? NaN : r.perShare - target;
  };
  let a = f(low);
  const b = f(high);
  if (!(a * b <= 0)) return null;
  for (let i = 0; i < 80; i++) {
    const mid = (low + high) / 2, m = f(mid);
    if (a * m <= 0) high = mid;
    else { low = mid; a = m; }
  }
  return (low + high) / 2;
}

if (typeof module !== "undefined") module.exports = { valueShare, solveFor, NO_CHANGE };
