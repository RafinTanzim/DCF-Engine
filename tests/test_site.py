"""The web page repeats the model in JavaScript, so check it cannot drift."""

import json
import random
import shutil
import subprocess
from dataclasses import replace

import pytest

from dcf_engine import load_company, value
from dcf_engine.inputs import Scenario
from dcf_engine.site import DOCS, render

SQUARE = DOCS.parent / "data" / "square_pharma"


def test_page_data_is_up_to_date():
    assert (DOCS / "data.js").read_text(encoding="utf-8") == render(load_company(SQUARE))


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_page_and_engine_agree():
    c = load_company(SQUARE)
    rng = random.Random(1)
    cases = [{"growth": rng.uniform(-.08, .06), "margin": rng.uniform(-.1, .06),
              "capex": rng.uniform(-.02, .04), "wacc": rng.uniform(-.04, .06),
              "terminalGrowth": rng.uniform(-.035, .025), "cash": rng.uniform(.2, 1)}
             for _ in range(300)]
    script = (f"const d=require({json.dumps(str(DOCS / 'data.js'))}),m=require({json.dumps(str(DOCS / 'model.js'))});"
              "const c=JSON.parse(require('fs').readFileSync(0));"
              "console.log(JSON.stringify(c.map(x=>m.valueShare(d,x).perShare)))")
    out = json.loads(subprocess.run(["node", "-e", script], input=json.dumps(cases),
                                    capture_output=True, text=True, check=True).stdout)
    for case, page in zip(cases, out):
        bridge = tuple((n, a * case["cash"] if a > 0 else a) for n, a in c.bridge)
        s = Scenario("x", case["growth"], case["margin"], case["capex"], case["wacc"], case["terminalGrowth"])
        assert page == pytest.approx(value(replace(c, bridge=bridge).with_scenario(s)).value_per_share, abs=1e-6)
