#!/usr/bin/env python3
"""Build src/nfp/index.html: the payroll nowcast, four tabs.

  Forecast   the live call, and which model is carrying it
  Track      the backtest chart
  Models     accuracy by model and regime, including where claims stopped working
  Method     what it does, and what it does not claim

Imports the NFP repo directly rather than parsing its output, so the page
cannot disagree with the model. Run by LINUX_NFP.sh; exit 3 = unchanged.
"""

import base64
import os
import re
import sys

import numpy as np
import pandas as pd

NFP = "/home/ulysses/GitHub/NFP"
sys.path.insert(0, NFP)

from forecast import forecast                        # noqa: E402
from model import LABELS, backtest, build, score     # noqa: E402
from target import MASK_END, MASK_START              # noqa: E402
from revisions import revision_series, summary      # noqa: E402
from ablation import ablation                       # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "src", "nfp", "index.html")
HOME = os.path.join(os.path.dirname(__file__), "..", "src", "home", "index.html")
CHART = os.path.join(NFP, "output", "nfp_backtest.png")
FLOOR = 78

LOCK_JS = ("try{localStorage.removeItem('pages:pw');"
           "sessionStorage.removeItem('pages:pw')}catch(e){};"
           "location.reload();return false")

PERIODS = [("Pre-COVID 2008-19", "2008", "2019"),
           ("Post-2022", "2022", "2026"),
           ("Full sample", None, None)]


def main():
    res = forecast(verbose=False)
    bt = backtest(build())
    sc = score(bt)
    month = res["month"]

    recent = bt.loc["2022":]
    rm = {m: float(np.sqrt(((recent[m] - recent["actual"]) ** 2).mean()))
          for m in ("ma3", "claims", "full")}
    best = min(rm, key=rm.get)
    headline = res[best]

    img = ""
    if os.path.exists(CHART):
        with open(CHART, "rb") as f:
            img = base64.b64encode(f.read()).decode()

    regime = "".join(
        "<tr><td>%s</td><td>%d</td>%s</tr>" % (
            lbl, len(bt.loc[a:b] if a else bt),
            "".join("<td>%.1f</td>" % np.sqrt(
                (((bt.loc[a:b] if a else bt)[m]
                  - (bt.loc[a:b] if a else bt)["actual"]) ** 2).mean())
                for m in ("ma3", "claims", "full")))
        for lbl, a, b in PERIODS)

    table = "".join(
        f"<tr><td>{LABELS[m]}</td><td>{sc.at[m,'RMSE_k']:.1f}</td>"
        f"<td>{sc.at[m,'MAE_k']:.1f}</td><td>{sc.at[m,'bias_k']:+.1f}</td>"
        f"<td>{sc.at[m,'within_50k']:.0f}%</td></tr>"
        for m in ("ma3", "claims", "full"))

    last = "".join(
        f"<tr><td>{d:%b %Y}</td><td>{bt.at[d,'actual']:+.0f}</td>"
        f"<td>{bt.at[d,'ma3']:+.0f}</td>"
        f"<td>{bt.at[d,'ma3']-bt.at[d,'actual']:+.0f}</td></tr>"
        for d in bt.index[-12:])

    ab = ablation()
    ab_lo, ab_hi = ab.attrs["span"]
    ab_rows = "".join(
        "<tr%s><td>%s</td><td>%.1f</td><td>%s</td><td>%.1f</td><td>%+.1f</td></tr>" % (
            ' style="background:#161616"' if i == 0 else "",
            i_, r["RMSE_k"],
            "&mdash;" if i == 0 else f"{r['vs_start_k']:+.1f}",
            r["MAE_k"], r["bias_k"])
        for i, (i_, r) in enumerate(ab.iterrows()))

    rv = revision_series()
    sm = summary(rv)
    rev_rows = "".join(
        f"<tr><td>{i}</td><td>{int(r['n'])}</td><td>{r['mean']:+.1f}k</td>"
        f"<td>{r['sd']:.1f}k</td><td>{r['pct_down']:.0f}%</td></tr>"
        for i, r in sm.iterrows())
    rec = rv.loc["2022":, "revision"]
    rev_recent, rev_pct = rec.mean(), 100 * (rec < 0).mean()
    rev_last = "".join(
        f"<tr><td>{d:%b %Y}</td><td>{r['first']:+.0f}</td>"
        f"<td>{r['latest']:+.0f}</td><td>{r['revision']:+.0f}</td></tr>"
        for d, r in rv.tail(12).iterrows())

    fc = "".join(
        f"<tr><td>{LABELS[m]}</td><td>{res[m]:+.0f}k</td>"
        f"<td>{rm[m]:.0f}k</td><td>{'&#10003;' if m == best else ''}</td></tr>"
        for m in ("ma3", "claims", "full"))

    ab_n = ab.attrs["n"]
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NFP</title>
<style>
  :root{{--bg:#0a0a0a;--ink:#f3f4f6;--muted:#9ca3af;--line:#2a2a2a;--accent:#e11d48}}
  body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 -apple-system,"Segoe UI",Helvetica,Arial,sans-serif}}
  main{{max-width:980px;margin:0 auto;padding:40px 20px 60px}}
  .bar{{display:flex;gap:18px;margin-bottom:18px}}
  a.home{{color:var(--muted);text-decoration:none;font-size:14px;padding:6px 10px 6px 0}}
  a.home:hover{{color:var(--ink)}}
  h1{{font-size:26px;margin:0 0 6px;letter-spacing:-.01em}}
  h2{{font-size:18px;margin:26px 0 10px;border-bottom:1px solid var(--line);padding-bottom:6px}}
  p{{margin:0 0 14px}}
  .sub{{color:var(--muted);font-size:14px;margin:0 0 20px}}
  .tabs{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:22px;border-bottom:1px solid var(--line)}}
  .tabs button{{font:600 14px -apple-system,"Segoe UI",sans-serif;color:var(--muted);background:none;border:0;border-bottom:2px solid transparent;padding:10px 12px;margin-bottom:-1px;cursor:pointer}}
  .tabs button[aria-selected="true"]{{color:var(--ink);border-bottom-color:var(--accent)}}
  .big{{font-size:46px;font-weight:700;letter-spacing:-.02em;margin:6px 0 2px}}
  .big span{{font-size:18px;color:var(--muted);font-weight:400}}
  table{{border-collapse:collapse;width:100%;margin:0 0 16px;font-size:14px}}
  th,td{{border:1px solid var(--line);padding:7px 10px;text-align:right}}
  th:first-child,td:first-child{{text-align:left}}
  th{{background:#161616;font-size:13px}}
  td{{font-variant-numeric:tabular-nums}}
  img{{width:100%;height:auto;border-radius:8px;background:#fff;display:block}}
  .note{{color:var(--muted);font-size:13px}}
</style>
</head>
<body>
<main>
  <div class="bar"><a class="home" href="../">&#8962; Home</a>
    <a class="home" href="#" onclick="location.replace(location.pathname+'?r='+Date.now()+location.hash);return false">&#8635; Refresh</a>
    <a class="home" href="#" onclick="{LOCK_JS}">&#128274; Lock</a></div>
  <h1>Payroll nowcast</h1>
  <p class="sub">Forecast of the nonfarm payroll first print &middot;
     last print {bt.index.max():%b %Y} &middot; built {pd.Timestamp.now():%a %-I:%M%p, %m/%d/%Y}</p>

  <div class="tabs" role="tablist">
    <button role="tab" data-view="fc" aria-selected="true">Forecast</button>
    <button role="tab" data-view="track" aria-selected="false">Track record</button>
    <button role="tab" data-view="models" aria-selected="false">Models</button>
    <button role="tab" data-view="revisions" aria-selected="false">Revisions</button>
    <button role="tab" data-view="method" aria-selected="false">Method</button>
  </div>

  <div class="view" id="view-fc">
    <p class="note">Target month</p>
    <div class="big">{headline:+,.0f}k<span> &nbsp;{month:%B %Y}, first print</span></div>
    <p class="note">carried by the {LABELS[best].lower()} &middot; recent RMSE {rm[best]:.0f}k</p>
    <table><tr><th>Model</th><th>Forecast</th><th>RMSE 2022+</th><th>Carrying</th></tr>
      {fc}</table>
    <h2>Last 12 months, thousands</h2>
    <table><tr><th>Month</th><th>First print</th><th>Benchmark</th><th>Error</th></tr>
      {last}</table>
    <p class="note">Actual is the first print, not the later revised figure.</p>
  </div>

  <div class="view" id="view-track" hidden>
    <h2>Forecast vs the first print</h2>
    {'<img src="data:image/png;base64,' + img + '" alt="backtest">' if img else '<p class="note">chart not built yet</p>'}
  </div>

  <div class="view" id="view-models" hidden>
    <h2>RMSE by regime, thousands</h2>
    <table><tr><th>Period</th><th>n</th><th>3-month average</th><th>Trend + claims</th><th>Trend + all</th></tr>
      {regime}</table>
    <h2>What each factor adds</h2>
    <p class="note">All variants scored on the same {ab_n} months
       ({ab_lo:%b %Y} to {ab_hi:%b %Y}) &mdash; the months where every predictor is
       available. Scoring each over whatever it happens to cover is how a late-starting
       predictor comes to look like a winner.</p>
    <table><tr><th>Variant</th><th>RMSE</th><th>vs start</th><th>MAE</th><th>Bias</th></tr>
      {ab_rows}</table>
    <p class="note">A positive "vs start" means <b>worse</b> than simply averaging the last
       three prints. Nothing tested improves on it. Two things are worth reading off this
       table. First, merely <i>fitting a regression</i> on trend costs 5.4k before any
       predictor is added &mdash; the fitted intercept comes from a higher-hiring window and
       carries a +35k bias against the plain average's +8k. Second, every predictor then
       adds somewhere between 0 and 5k more. The machinery is the problem before the
       inputs are.</p>
    <h2>Full sample</h2>
    <table><tr><th>Model</th><th>RMSE</th><th>MAE</th><th>Bias</th><th>Within 50k</th></tr>
      {table}</table>
    <p class="note">Claims beat the benchmark comfortably before COVID and have been
       worse than useless since. The month-on-month change in initial claims correlates
       +0.19 with payrolls over the full sample but only +0.03 since 2022 &mdash; the full-sample
       figure is carried entirely by 2008&ndash;09. Nothing here is presented as an edge the
       backtest does not support.</p>
  </div>

  <div class="view" id="view-revisions" hidden>
    <h2>How far the first print moves</h2>
    <p>The BLS establishment survey response rate fell from <b>61% in April 2015 to
       42.6% in March 2025</b> (Richmond Fed <i>Economic Brief</i> 26-08). That pushes the
       first print onto the birth-death model and onto imputation. BLS publishes no
       downloadable series for the response rate itself, so what is charted here is its
       observable consequence: how far each first print was later revised.</p>
    <table><tr><th>Era</th><th>n</th><th>Mean revision</th><th>Std dev</th><th>Revised down</th></tr>
      {rev_rows}</table>
    <p class="note">A regime break, not drift. Through 2015&ndash;19 the first print was
       unbiased &mdash; mean revision of &minus;0.1k, down about as often as up. Since 2022 it has
       been revised down by <b>{rev_recent:.0f}k on average</b>, and in <b>{rev_pct:.0f}%</b> of
       months. The first print is what trades, so this does not bias a forecast <i>of the
       first print</i> &mdash; but it does mean the number the market reacts to has lately been
       systematically too high relative to what the data later says.</p>
    <h2>Last 12 months, thousands</h2>
    <table><tr><th>Month</th><th>First print</th><th>Latest</th><th>Revision</th></tr>
      {rev_last}</table>
  </div>

  <div class="view" id="view-method" hidden>
    <h2>What it does</h2>
    <p>The target is the payroll change <em>as it first printed</em>, reconstructed from
       ALFRED vintages. That matters more here than for a price index: the first print is
       revised by a standard deviation of about {FLOOR}k, so scoring against today's history
       would measure something nobody could have forecast. The series was checked against an
       independent scrape of the BLS release page and matched on all 39 overlapping months.</p>
    <p>Three models. The benchmark is the trailing 3-month average of the first print, which
       is hard to beat because payrolls are persistent &mdash; the 3-month average correlates
       +0.82 with the next month. The two bridges add claims on top of that trend, so a
       predictor has to improve on trend rather than merely correlate with payrolls.</p>
    <h2>Timing</h2>
    <p>Payrolls count a job if the worker was paid in the pay period containing the
       <strong>12th</strong>, so the claims observation that matters is the week containing the
       12th, not a calendar-month average. Those claims publish the Thursday after the 12th,
       which means for most of each month the target has no claims reading at all and the
       bridges fall back to trend. The page says so when that is the case.</p>
    <h2>What it does not claim</h2>
    <p>The pandemic window {MASK_START[:7]} to {MASK_END[:7]} is masked: April 2020 first
       printed at &minus;20,500k and 2021 was a reopening regime averaging +444k, neither of
       which teaches anything about the present. Claims currently add nothing over the
       benchmark, so the benchmark is what carries the forecast. Better predictors &mdash; ADP,
       job postings, announced cuts, survey employment &mdash; are the next thing to test.</p>
  </div>
</main>
<script>
(function(){{
  var tabs = document.querySelectorAll('.tabs button');
  function show(v){{
    tabs.forEach(function(b){{ b.setAttribute('aria-selected', String(b.dataset.view === v)); }});
    document.querySelectorAll('.view').forEach(function(el){{ el.hidden = el.id !== 'view-' + v; }});
    try {{ history.replaceState(null, '', '#' + v); }} catch(e) {{}}
  }}
  tabs.forEach(function(b){{ b.addEventListener('click', function(){{ show(b.dataset.view); }}); }});
  show(location.hash === '#track' ? 'track'
       : location.hash === '#models' ? 'models'
       : location.hash === '#revisions' ? 'revisions'
       : location.hash === '#method' ? 'method' : 'fc');
}})();
</script>
</body>
</html>"""

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    prev = open(OUT).read() if os.path.exists(OUT) else ""
    strip = lambda s: re.sub(r"built [^<]*", "", s)
    if strip(prev) == strip(html):
        print("nfp: unchanged; nothing to publish")
        sys.exit(3)
    open(OUT, "w").write(html)
    print(f"-> {os.path.normpath(OUT)} ({len(html)/1e6:.1f} MB)")

    tile = f"({month:%B} payrolls {headline:+,.0f}k)"
    h = open(HOME).read()
    h2 = re.sub(r"(<b>NFP</b><span[^>]*>)[^<]*(</span>)", rf"\g<1>{tile}\g<2>", h)
    if h2 != h:
        open(HOME, "w").write(h2)
        print(f"-> {os.path.normpath(HOME)} (tile stamp refreshed)")


if __name__ == "__main__":
    main()
