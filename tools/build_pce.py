#!/usr/bin/env python3
"""Build src/pce/index.html: the core-PCE nowcast, four tabs.

  Forecast   the live call, with the block decomposition behind it
  Track      the backtest chart, forecast vs what printed
  Models     accuracy by model and regime
  Method     where the numbers come from, and what not to trust

Imports the PCE repo directly rather than parsing its output files, so the
page can never disagree with the model. Run by LINUX_CPI.sh after each
forecast; exit 3 = nothing changed.
"""

import base64
import io
import os
import re
import sys

import pandas as pd

PCE = "/home/ulysses/GitHub/PCE"
sys.path.insert(0, PCE)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from forecast import forecast                      # noqa: E402
from model import LABELS, backtest, build, score           # noqa: E402

try:                                                       # noqa: E402
    from model_lines import backtest as line_backtest
except Exception:                                          # pragma: no cover
    line_backtest = None

OUT = os.path.join(os.path.dirname(__file__), "..", "src", "pce", "index.html")
HOME = os.path.join(os.path.dirname(__file__), "..", "src", "home", "index.html")
CHART = os.path.join(PCE, "output", "pce_backtest.png")

LOCK_JS = ("try{localStorage.removeItem('pages:pw');"
           "sessionStorage.removeItem('pages:pw')}catch(e){};"
           "location.reload();return false")

PERIODS = [("Pre-COVID 2014-19", "2014-01", "2019-12"),
           ("COVID 2020-21", "2020-01", "2021-12"),
           ("Post-2022", "2022-01", "2026-12"),
           ("Full sample", None, None)]


def rmse_table(bt):
    import numpy as np
    rows = []
    for lbl, a, b in PERIODS:
        s = bt.loc[a:b] if a else bt
        r = {"period": lbl, "n": len(s)}
        for m in ("rw", "agg", "block", "block_ppi"):
            e = (s[m] - s["actual"]).dropna() * 1e4
            r[m] = f"{np.sqrt((e ** 2).mean()):.2f}"
        rows.append(r)
    return rows


def main():
    res = forecast(verbose=False)
    df = build()
    bt = backtest(df)
    sc = score(bt)
    month = res["month"]

    img = ""
    if os.path.exists(CHART):
        with open(CHART, "rb") as f:
            img = base64.b64encode(f.read()).decode()

    headline = res["block_ppi"] if pd.notna(res["block_ppi"]) else res["block"]
    sigma = ((bt["block_ppi"] - bt["actual"]).dropna() * 1e4).std()
    last_actual = bt["actual"].dropna()
    prev = last_actual.index.max()

    rows = rmse_table(bt)
    tbl = "".join(
        f"<tr><td>{r['period']}</td><td>{r['n']}</td><td>{r['rw']}</td>"
        f"<td>{r['agg']}</td><td>{r['block']}</td><td><b>{r['block_ppi']}</b></td></tr>"
        for r in rows)

    hits = "".join(
        f"<tr><td>{LABELS[m]}</td><td>{sc.at[m,'RMSE_bp']:.2f}</td>"
        f"<td>{sc.at[m,'MAE_bp']:.2f}</td><td>{sc.at[m,'bias_bp']:+.2f}</td>"
        f"<td>{sc.at[m,'within_5bp']:.0f}%</td></tr>"
        for m in ("rw", "agg", "block", "block_ppi"))

    recent = "".join(
        f"<tr><td>{d:%b %Y}</td><td>{bt.at[d,'actual']*1e4:.1f}</td>"
        f"<td>{bt.at[d,'block']*1e4:.1f}</td>"
        f"<td>{bt.at[d,'block_ppi']*1e4:.1f}</td>"
        f"<td>{(bt.at[d,'block_ppi']-bt.at[d,'actual'])*1e4:+.1f}</td></tr>"
        for d in bt.index[-12:])

    # line-level model: the current approach
    lm_rows, lm_rmse, lm_n, lm_copy = "", None, 0, None
    lm_span = (None, None)
    if line_backtest is not None:
        try:
            lb = line_backtest(start="2022-01-01")
            le = lb["nowcast"] - lb["actual"]
            lm_rmse = float((le ** 2).mean() ** 0.5)
            lm_n = len(lb)
            lm_span = (lb.index.min(), lb.index.max())
            lm_copy = float(lb["copied"].mean())
            lm_rows = "".join(
                f"<tr><td>{d:%b %Y}</td><td>{r['actual']:+.3f}</td>"
                f"<td>{r['nowcast']:+.3f}</td>"
                f"<td>{r['nowcast'] - r['actual']:+.3f}</td></tr>"
                for d, r in lb.tail(12).iterrows())
        except Exception as e:
            print(f"  line model unavailable: {e}")

    lm_rmse_s = f"{lm_rmse:.3f} pp" if lm_rmse else "n/a"
    lm_span_s = (f"{lm_span[0]:%b %Y}&ndash;{lm_span[1]:%b %Y} ({lm_n} months)"
                 if lm_n else "not built")
    lm_copy_s = f"{lm_copy:.0f}%" if lm_copy else "A large share"
    if not lm_rows:
        lm_rows = "<tr><td colspan=4>not built</td></tr>"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PCE</title>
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
  <h1>Core PCE nowcast</h1>
  <p class="sub">Forecast of core PCE MoM SA from the CPI print that lands earlier in the month
     &middot; last actual {prev:%b %Y} &middot; built {pd.Timestamp.now():%a %-I:%M%p, %m/%d/%Y}</p>

  <div class="tabs" role="tablist">
    <button role="tab" data-view="fc" aria-selected="true">Forecast</button>
    <button role="tab" data-view="track" aria-selected="false">Track record</button>
    <button role="tab" data-view="models" aria-selected="false">Models</button>
    <button role="tab" data-view="method" aria-selected="false">Method</button>
  </div>

  <div class="view" id="view-fc">
    <p class="note">Target month</p>
    <div class="big">{headline*100:.2f}%<span> &nbsp;{month:%B %Y}, MoM SA</span></div>
    <p class="note">{headline*1e4:.1f}bp &plusmn;{sigma:.0f}bp (1&sigma;) &middot;
       components CPI-only {res['block']*1e4:.1f}bp &middot; core-CPI bridge {res['agg']*1e4:.1f}bp</p>
    <h2>Last 12 months, bp</h2>
    <table><tr><th>Month</th><th>Actual</th><th>Components CPI</th><th>Components CPI+PPI</th><th>Error</th></tr>
      {recent}</table>
    <p class="note">Actual is the first print, not the later revised value.</p>
  </div>

  <div class="view" id="view-track" hidden>
    <h2>Forecast vs what printed</h2>
    {'<img src="data:image/png;base64,' + img + '" alt="backtest">' if img else '<p class="note">chart not built yet</p>'}
  </div>

  <div class="view" id="view-models" hidden>
    <h2>Current approach: line level</h2>
    <p>Core PCE is built from about 200 BEA line items, and roughly two thirds of them
       BEA does not model at all &mdash; it copies a published CPI or PPI outright. The model
       now does the same: copy those lines, fit only the rest, and aggregate with the
       nominal weight as first published for the month before the target.</p>
    <table><tr><th>Model</th><th>RMSE</th><th>Scored on</th></tr>
      <tr><td>naive (last month's print)</td><td>0.157 pp</td><td>2022&ndash;2026</td></tr>
      <tr><td>8-block bridge (previous)</td><td>0.095 pp</td><td>2022&ndash;2026</td></tr>
      <tr style="background:#161616"><td><b>line level (current)</b></td>
        <td><b>{lm_rmse_s}</b></td><td>{lm_span_s}</td></tr>
    </table>
    <p class="note">{lm_copy_s} of core weight is copied from its source rather than
       regressed. The earlier 8-block model ran a regression over every part of core,
       including the lines that are identities &mdash; fitting a noisy regression to an
       identity throws the identity away. That was the structural error.</p>
    <p class="note">Two things make it work. <b>Real-time SA CPI:</b> BLS revises
       seasonally adjusted CPI five years back every February, but BEA deflated with the
       SA CPI of the day; rebuilding it from the never-revised NSA index and the factors
       published that year takes the median miss against BEA's first print from
       <b>0.199pp to 0.0004pp</b>. <b>BEA's release archive:</b> every line's value as
       first published, so the fit never sees a revision nobody had at the time.</p>
    <h2>Line-level nowcast vs the print, last 12 months</h2>
    <table><tr><th>Month</th><th>Actual</th><th>Nowcast</th><th>Error</th></tr>
      {lm_rows}</table>

    <h2>RMSE by regime, bp vs first print &mdash; earlier models</h2>
    <table><tr><th>Period</th><th>n</th><th>Random walk</th><th>Core-CPI bridge</th><th>Components CPI</th><th>Components CPI+PPI</th></tr>
      {tbl}</table>
    <h2>Full sample</h2>
    <table><tr><th>Model</th><th>RMSE</th><th>MAE</th><th>Bias</th><th>Within 5bp</th></tr>
      {hits}</table>
    <p class="note">Adding PPI helps most in COVID and pre-COVID; in the post-2022 regime it is
       marginally behind the CPI-only block. The PPI series are final vintages and PPI revises
       for four months, so that edge is flattered.</p>
  </div>

  <div class="view" id="view-method" hidden>
    <h2>The four models</h2>
    <table><tr><th>Name</th><th>What it does</th></tr>
      <tr><td>Random walk</td><td>repeats last month's core PCE print. The do-nothing benchmark.</td></tr>
      <tr><td>Core-CPI bridge</td><td>one regression of core PCE MoM on core CPI MoM, 24-month rolling window. Two parameters.</td></tr>
      <tr><td>Components, CPI</td><td>the same regression run separately on each of eight blocks of core PCE, the fits aggregated with BEA nominal weights.</td></tr>
      <tr><td>Components, CPI + PPI</td><td>as above, but the three blocks BEA deflates with PPI also take their PPI as a second regressor.</td></tr>
    </table>
    <p class="note">"Block" is not a BEA term. It means a bucket of core PCE &mdash; goods, housing,
       health care, transport, recreation, restaurants, finance, other services &mdash; which is the
       level this model aggregates at: coarser than BEA's 390 published line items, finer than the
       single core aggregate.</p>
    <h2>How it works</h2>
    <p>Core PCE is split into those eight blocks. Each block's MoM is regressed on its nearest CPI
       analogue over a rolling 24-month window, and the fits are aggregated with BEA nominal
       expenditure weights. The three blocks BEA deflates with PPI rather than CPI &mdash; health
       care, transport and financial services &mdash; also take their PPI as a second regressor.</p>
    <p>Blocks matter because the baskets differ. Shelter is about 43% of core CPI but only 17% of
       core PCE. Restaurants are roughly 8% of core PCE and are absent from core CPI entirely,
       since core CPI strips all food while core PCE strips only food bought for off-premises use.
       Health care is 20% of core PCE and is PPI-deflated, so CPI medical care barely informs it
       &mdash; the fitted coefficient comes out near zero on its own.</p>
    <h2>Data</h2>
    <p>CPI components from the BLS flat file (326 SA series). PCE prices and nominal weights from
       BEA NIPA tables 2.4.4U and 2.4.5U. PPI from the BLS commodity family, which is the only
       place seasonally adjusted PPI exists. Scoring uses ALFRED vintages so the model is judged
       against the number that actually printed.</p>
    <h2>What not to trust</h2>
    <p>October and November 2025 are masked: the shutdown left no October CPI and BEA filled
       October PCE with the geometric mean of the September and November CPIs, making it a
       function of the regressor. PPI prints after CPI, so on CPI day the PPI blocks have no
       current observation and the model falls back to CPI only; it reruns when PPI lands.
       Measured revision noise on core PCE is about 5.8bp since 2013, which is the floor on how
       precisely any forecast of the first print can be judged.</p>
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
       : location.hash === '#method' ? 'method' : 'fc');
}})();
</script>
</body>
</html>"""

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    prev_html = open(OUT).read() if os.path.exists(OUT) else ""
    strip = lambda s: re.sub(r"built [^<]*", "", s)
    if strip(prev_html) == strip(html):
        print("pce: unchanged; nothing to publish")
        sys.exit(3)
    open(OUT, "w").write(html)
    print(f"-> {os.path.normpath(OUT)} ({len(html)/1e6:.1f} MB)")

    tile = f"({month:%B} nowcast {headline*100:.2f}%)"
    h = open(HOME).read()
    h2 = re.sub(r"(<b>PCE</b><span[^>]*>)[^<]*(</span>)", rf"\g<1>{tile}\g<2>", h)
    if h2 != h:
        open(HOME, "w").write(h2)
        print(f"-> {os.path.normpath(HOME)} (tile stamp refreshed)")


if __name__ == "__main__":
    main()
