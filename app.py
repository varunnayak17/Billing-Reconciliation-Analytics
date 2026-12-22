from flask import Flask, request, render_template_string, send_file, redirect, url_for
from aggregator import load_bills_from_folder, load_bills_from_uploads, audit_bills, fix_bills, build_summaries
from exporter import export_excel_report
3
app = Flask(__name__)

STATE = {"raw_df": None, "fixed_df": None, "issues": [], "is_fixed": False}

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Invoice Audit &amp; Growth</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700;12..96,800&family=DM+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1"></script>
<style>
  :root {
    --bg: #0d1030;
    --ink: #eef0ff;
    --muted: #9aa0c7;
    --glass: rgba(255,255,255,.055);
    --glass-2: rgba(255,255,255,.09);
    --line: rgba(255,255,255,.11);
    --amber: #ffb454;
    --teal: #3ee6c1;
    --violet: #8b7bff;
    --rose: #ff6b8a;
    --r: 18px;
    color-scheme: dark;
  }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body {
    margin: 0; min-height: 100vh; color: var(--ink); background: var(--bg);
    font-family: 'DM Sans', system-ui, sans-serif; -webkit-font-smoothing: antialiased;
    overflow-x: hidden;
  }
  h1, h2, .display { font-family: 'Bricolage Grotesque', 'DM Sans', sans-serif; }

  /* Living background */
  .aurora { position: fixed; inset: 0; z-index: -1; overflow: hidden; }
  .aurora i {
    position: absolute; border-radius: 50%; filter: blur(90px); opacity: .45;
    animation: drift 22s ease-in-out infinite alternate;
  }
  .aurora i:nth-child(1) { width: 520px; height: 520px; background: #4b3fe0; top: -140px; left: -120px; }
  .aurora i:nth-child(2) { width: 460px; height: 460px; background: #0f9d8a; bottom: -160px; right: -100px; animation-delay: -7s; }
  .aurora i:nth-child(3) { width: 340px; height: 340px; background: #d9822b; top: 40%; left: 55%; opacity: .22; animation-delay: -13s; }
  .grain {
    position: fixed; inset: 0; z-index: -1; pointer-events: none; opacity: .5;
    background-image: radial-gradient(rgba(255,255,255,.06) 1px, transparent 1px);
    background-size: 28px 28px;
    mask-image: radial-gradient(ellipse at center, #000 30%, transparent 80%);
  }
  @keyframes drift { to { transform: translate(90px, 60px) scale(1.15); } }

  /* Header */
  .topbar {
    position: sticky; top: 0; z-index: 30; padding: 14px 32px;
    display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
    background: rgba(13,16,48,.6); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
    border-bottom: 1px solid var(--line);
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .mark {
    width: 38px; height: 38px; border-radius: 11px; display: grid; place-items: center;
    font: 800 15px 'Bricolage Grotesque', sans-serif; color: #1a1030;
    background: linear-gradient(135deg, var(--amber), var(--teal));
    box-shadow: 0 6px 24px rgba(62,230,193,.3);
  }
  .brand h1 { margin: 0; font-size: 18px; letter-spacing: -.02em; }
  .brand small { display: block; color: var(--muted); font-size: 12px; margin-top: 1px; }
  .actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }

  .wrap { max-width: 1240px; margin: 0 auto; padding: 28px 24px 80px; }

  /* Glass */
  .glass {
    background: var(--glass); border: 1px solid var(--line); border-radius: var(--r);
    backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
    box-shadow: 0 20px 50px -24px rgba(0,0,0,.6), inset 0 1px 0 rgba(255,255,255,.06);
  }
  .card { padding: 22px 24px; margin-bottom: 22px; }
  .head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
  .head h2 { margin: 0; font-size: 18px; letter-spacing: -.01em; }
  .head p { margin: 3px 0 0; color: var(--muted); font-size: 13px; }

  /* Buttons */
  .btn {
    display: inline-flex; align-items: center; gap: 8px; padding: 10px 18px; border-radius: 12px;
    font: 600 13px 'DM Sans', sans-serif; cursor: pointer; text-decoration: none; border: 1px solid var(--line);
    color: var(--ink); background: var(--glass-2); transition: transform .15s, box-shadow .2s, background .2s;
  }
  .btn:hover { transform: translateY(-2px); background: rgba(255,255,255,.14); }
  .btn:focus-visible, .chip:focus-visible, .dropzone:focus-within { outline: 2px solid var(--teal); outline-offset: 2px; }
  .btn-go { border: 0; color: #08241e; background: linear-gradient(135deg, var(--teal), #8af5a8); box-shadow: 0 8px 28px -8px rgba(62,230,193,.6); }
  .btn-go:hover { background: linear-gradient(135deg, #5af0cd, #a2f9bb); box-shadow: 0 12px 34px -8px rgba(62,230,193,.8); }
  .btn-warm { border: 0; color: #2b1700; background: linear-gradient(135deg, var(--amber), #ffd08a); box-shadow: 0 8px 28px -8px rgba(255,180,84,.55); }
  .btn-warm:hover { background: linear-gradient(135deg, #ffbf6e, #ffdca3); }

  /* Pills */
  .pill { display: inline-flex; align-items: center; gap: 8px; padding: 6px 13px; border-radius: 999px; font-size: 12px; font-weight: 600; border: 1px solid var(--line); }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: currentColor; }
  .pill-idle { color: var(--muted); background: var(--glass); }
  .pill-warn { color: var(--amber); background: rgba(255,180,84,.1); }
  .pill-warn .dot { animation: pulse 1.6s infinite; }
  .pill-ok { color: var(--teal); background: rgba(62,230,193,.1); }
  @keyframes pulse { 0% { box-shadow: 0 0 0 0 currentColor; } 70% { box-shadow: 0 0 0 8px transparent; } 100% { box-shadow: 0 0 0 0 transparent; } }

  /* Upload */
  .upload { display: grid; grid-template-columns: 1fr auto; gap: 16px; align-items: stretch; }
  .dropzone {
    position: relative; overflow: hidden; display: flex; justify-content: space-between; align-items: center; gap: 16px;
    padding: 20px 22px; border-radius: 14px; border: 1.5px dashed rgba(255,255,255,.22); cursor: pointer;
    background: rgba(255,255,255,.03); transition: border-color .2s, background .2s;
  }
  .dropzone input { display: none; }
  .dropzone:hover, .dropzone.over { border-color: var(--teal); background: rgba(62,230,193,.07); }
  .dropzone::after {
    content: ''; position: absolute; top: 0; bottom: 0; width: 80px; left: -100px;
    background: linear-gradient(90deg, transparent, rgba(62,230,193,.18), transparent);
    transform: skewX(-18deg);
  }
  .dropzone:hover::after, .dropzone.over::after { animation: sweep 1.2s ease-in-out infinite; }
  @keyframes sweep { to { left: 110%; } }
  .dz-icon { width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center; background: var(--glass-2); font-size: 20px; flex: none; }
  .dz-main { display: flex; align-items: center; gap: 14px; }
  .dz-text { font-size: 14px; color: var(--muted); line-height: 1.4; }
  .dz-text b { color: var(--ink); font-weight: 600; }
  .count { font-size: 13px; font-weight: 600; color: var(--teal); white-space: nowrap; }
  .upload-btns { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }

  /* Review banner */
  .banner {
    display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
    padding: 16px 20px; margin-bottom: 22px; border-radius: 14px;
    background: linear-gradient(100deg, rgba(255,180,84,.16), rgba(255,107,138,.1));
    border: 1px solid rgba(255,180,84,.35); font-size: 14px;
  }
  .banner b { color: var(--amber); }

  /* Hero: the audit score */
  .hero { display: grid; grid-template-columns: 250px 1fr; gap: 28px; align-items: center; padding: 26px 30px; margin-bottom: 22px; }
  .ring { position: relative; width: 210px; height: 210px; margin: 0 auto; }
  .ring svg { width: 100%; height: 100%; transform: rotate(-90deg); }
  .ring circle { fill: none; stroke-width: 12; stroke-linecap: round; }
  .ring .track { stroke: rgba(255,255,255,.09); }
  .ring .prog { stroke: url(#ringGrad); stroke-dasharray: 565.5; stroke-dashoffset: 565.5; transition: stroke-dashoffset 1.6s cubic-bezier(.2,.8,.2,1); }
  .ring-center { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; }
  .ring-num { font: 800 52px 'Bricolage Grotesque', sans-serif; letter-spacing: -.04em; line-height: 1; }
  .ring-num sup { font-size: 20px; color: var(--muted); font-weight: 600; margin-left: 2px; }
  .ring-cap { margin-top: 6px; font-size: 12px; color: var(--muted); }
  .hero h2 { margin: 0 0 8px; font-size: 30px; letter-spacing: -.03em; line-height: 1.1; }
  .hero p { margin: 0 0 18px; color: var(--muted); font-size: 15px; max-width: 52ch; line-height: 1.55; }
  .stamp {
    display: inline-block; padding: 7px 16px; border: 2px solid var(--teal); color: var(--teal); border-radius: 8px;
    font: 800 14px 'Bricolage Grotesque', sans-serif; letter-spacing: .02em; transform: rotate(-4deg);
    animation: stamp .6s cubic-bezier(.2,1.6,.4,1) .4s both;
  }
  @keyframes stamp { from { opacity: 0; transform: rotate(-14deg) scale(2.4); } to { opacity: 1; transform: rotate(-4deg) scale(1); } }

  /* KPIs */
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 22px; }
  .kpi { padding: 20px 22px; position: relative; overflow: hidden; transition: transform .25s, border-color .25s; }
  .kpi:hover { transform: translateY(-3px); border-color: rgba(255,255,255,.25); }
  .kpi::before { content: ''; position: absolute; left: 0; top: 18px; bottom: 18px; width: 3px; border-radius: 3px; background: var(--c); }
  .kpi:nth-child(1) { --c: var(--amber); }
  .kpi:nth-child(2) { --c: var(--teal); }
  .kpi:nth-child(3) { --c: var(--violet); }
  .kpi:nth-child(4) { --c: var(--rose); }
  .kpi-label { font-size: 13px; color: var(--muted); font-weight: 500; }
  .kpi-val { margin-top: 8px; font: 800 28px 'Bricolage Grotesque', sans-serif; letter-spacing: -.03em; font-variant-numeric: tabular-nums; }
  .kpi-foot { margin-top: 6px; font-size: 12px; color: var(--muted); }

  /* Chips + tables */
  .chips { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
  .chip {
    padding: 6px 14px; border-radius: 999px; font: 500 12px 'DM Sans', sans-serif; cursor: pointer;
    color: var(--muted); background: transparent; border: 1px solid var(--line); transition: all .15s;
  }
  .chip:hover { color: var(--ink); }
  .chip.on { color: #1a1030; background: var(--ink); border-color: var(--ink); font-weight: 600; }
  .tbl { overflow: auto; max-height: 340px; border: 1px solid var(--line); border-radius: 12px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th {
    position: sticky; top: 0; padding: 11px 14px; text-align: left; font-weight: 600; font-size: 12px; color: var(--muted);
    background: rgba(24,28,70,.92); backdrop-filter: blur(8px); border-bottom: 1px solid var(--line);
  }
  td { padding: 11px 14px; border-bottom: 1px solid rgba(255,255,255,.05); font-variant-numeric: tabular-nums; }
  tr:last-child td { border-bottom: 0; }
  tbody tr { transition: background .15s; }
  tbody tr:hover { background: rgba(255,255,255,.05); }
  tr.hide { display: none; }
  .num { text-align: right; }
  .mono { font-family: ui-monospace, Menlo, monospace; font-size: 12px; color: #c4c9f0; }

  .tag { display: inline-block; padding: 3px 10px; border-radius: 7px; font-size: 12px; font-weight: 600; }
  .t-math { background: rgba(255,107,138,.14); color: var(--rose); }
  .t-date { background: rgba(255,180,84,.14); color: var(--amber); }
  .t-dup  { background: rgba(139,123,255,.16); color: #b3a9ff; }
  .t-other { background: rgba(255,255,255,.08); color: var(--muted); }

  .g-pos { color: var(--teal); background: rgba(62,230,193,.12); padding: 2px 8px; border-radius: 6px; font-weight: 600; font-size: 12px; }
  .g-neg { color: var(--rose); background: rgba(255,107,138,.12); padding: 2px 8px; border-radius: 6px; font-weight: 600; font-size: 12px; }
  .g-flat { color: var(--muted); font-size: 12px; }

  .charts { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }
  .chart-box { position: relative; height: 240px; margin-bottom: 18px; }

  /* Empty */
  .empty { text-align: center; padding: 70px 24px; }
  .empty .orb {
    width: 84px; height: 84px; margin: 0 auto 22px; border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, var(--teal), var(--violet) 70%);
    box-shadow: 0 0 60px rgba(139,123,255,.55); animation: float 4s ease-in-out infinite;
  }
  @keyframes float { 50% { transform: translateY(-12px); } }
  .empty h2 { margin: 0 0 8px; font-size: 24px; letter-spacing: -.02em; }
  .empty p { margin: 0 auto; color: var(--muted); max-width: 44ch; line-height: 1.55; }

  /* Loading overlay */
  .loader { position: fixed; inset: 0; z-index: 99; display: none; place-content: center; justify-items: center; gap: 18px; background: rgba(13,16,48,.82); backdrop-filter: blur(8px); }
  .loader.show { display: grid; }
  .spin { width: 54px; height: 54px; border-radius: 50%; border: 3px solid rgba(255,255,255,.15); border-top-color: var(--teal); animation: rot .8s linear infinite; }
  @keyframes rot { to { transform: rotate(360deg); } }

  /* One orchestrated entrance */
  .rise { opacity: 0; transform: translateY(18px); animation: rise .7s cubic-bezier(.2,.8,.2,1) forwards; animation-delay: calc(var(--i, 0) * 80ms); }
  @keyframes rise { to { opacity: 1; transform: none; } }

  @media (max-width: 960px) {
    .kpis { grid-template-columns: repeat(2, 1fr); }
    .charts, .upload, .hero { grid-template-columns: 1fr; }
    .topbar { padding: 12px 18px; }
  }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; transition: none !important; }
    .rise { opacity: 1; transform: none; }
  }
</style>
</head>
<body>
<div class="aurora" aria-hidden="true"><i></i><i></i><i></i></div>
<div class="grain" aria-hidden="true"></div>

<div class="loader" id="loader" role="status" aria-live="polite">
  <div class="spin"></div>
  <div class="display" style="font-size:18px;">Auditing your invoices…</div>
</div>

<header class="topbar">
  <div class="brand">
    <div class="mark">IA</div>
    <div>
      <h1>Invoice Audit &amp; Growth</h1>
      <small>Check your bills, fix the errors, track revenue</small>
    </div>
  </div>
  <div class="actions">
    {% if not kpis %}
      <span class="pill pill-idle"><span class="dot"></span>Waiting for files</span>
    {% elif is_fixed %}
      <span class="pill pill-ok"><span class="dot"></span>Verified &amp; cleaned</span>
      <a class="btn btn-go" href="/download">Download Excel report</a>
    {% elif issues %}
      <span class="pill pill-warn"><span class="dot"></span>{{ issues|length }} issues found</span>
    {% else %}
      <span class="pill pill-ok"><span class="dot"></span>No issues found</span>
    {% endif %}
    {% if kpis %}<a class="btn" href="/reset">Start over</a>{% endif %}
  </div>
</header>

<main class="wrap">

  <section class="glass card rise" style="--i:0">
    <form id="uploadForm" action="/upload" method="post" enctype="multipart/form-data" class="upload">
      <label class="dropzone" id="dropzone">
        <input type="file" id="fileInput" name="files" multiple accept=".csv">
        <span class="dz-main">
          <span class="dz-icon" aria-hidden="true">⇪</span>
          <span class="dz-text"><b>Choose CSV invoices</b><br>or drop several bills here at once</span>
        </span>
        <span class="count" id="fileCount"></span>
      </label>
      <div class="upload-btns">
        <button class="btn btn-go" type="submit">Upload &amp; audit</button>
        <a class="btn" href="/load-sample" data-load>Load sample bills</a>
      </div>
    </form>
  </section>

  {% if kpis and issues and not is_fixed %}
  <div class="banner rise" style="--i:1">
    <span><b>{{ issues|length }} billing issue{{ '' if issues|length == 1 else 's' }}</b> are changing your revenue totals. Review them below, then fix them all in one click.</span>
    <form action="/fix" method="post" style="margin:0;" data-load>
      <button class="btn btn-warm" type="submit">Fix all issues</button>
    </form>
  </div>
  {% endif %}

  {% if not kpis %}
    <section class="glass card empty rise" style="--i:1">
      <div class="orb"></div>
      <h2>No invoices loaded yet</h2>
      <p>Upload a batch of CSV bills, or load the sample folder, to see errors, monthly growth and weekly trends.</p>
    </section>
  {% else %}

    {% set total = kpis.total_invoices or 1 %}
    {% set health = 100 if (is_fixed or not issues) else ([0, 100 - (issues|length / total * 100)] | max | round | int) %}

    <section class="glass hero rise" style="--i:1">
      <div class="ring" role="img" aria-label="Data health {{ health }} percent">
        <svg viewBox="0 0 200 200">
          <defs>
            <linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stop-color="#ffb454"/><stop offset="1" stop-color="#3ee6c1"/>
            </linearGradient>
          </defs>
          <circle class="track" cx="100" cy="100" r="90"/>
          <circle class="prog" id="ringProg" cx="100" cy="100" r="90" data-pct="{{ health }}"/>
        </svg>
        <div class="ring-center">
          <div class="ring-num"><span data-count="{{ health }}" data-dec="0">0</span><sup>%</sup></div>
          <div class="ring-cap">data health</div>
        </div>
      </div>
      <div>
        {% if is_fixed %}
          <h2>Every invoice checks out.</h2>
          <p>All {{ issues|length }} issue{{ '' if issues|length == 1 else 's' }} were fixed. The totals below are verified and ready to export.</p>
          <span class="stamp">VERIFIED</span>
        {% elif issues %}
          <h2>{{ issues|length }} issue{{ '' if issues|length == 1 else 's' }} need your attention.</h2>
          <p>Wrong line math, mismatched totals, repeated invoice IDs and date problems can all shift revenue. Fix them to get verified numbers.</p>
        {% else %}
          <h2>Your invoices are clean.</h2>
          <p>We found no math, date, duplicate or missing-field problems in this batch.</p>
          <span class="stamp">CLEAN</span>
        {% endif %}
      </div>
    </section>

    <section class="kpis">
      <div class="glass kpi rise" style="--i:2">
        <div class="kpi-label">Total revenue</div>
        <div class="kpi-val">₹<span data-count="{{ kpis.total_revenue }}" data-dec="2">0</span></div>
        <div class="kpi-foot">{% if is_fixed %}Verified after audit{% else %}Not yet verified{% endif %}</div>
      </div>
      <div class="glass kpi rise" style="--i:3">
        <div class="kpi-label">Invoices</div>
        <div class="kpi-val"><span data-count="{{ kpis.total_invoices }}" data-dec="0">0</span></div>
        <div class="kpi-foot">Unique invoice IDs</div>
      </div>
      <div class="glass kpi rise" style="--i:4">
        <div class="kpi-label">Active customers</div>
        <div class="kpi-val"><span data-count="{{ kpis.active_customers }}" data-dec="0">0</span></div>
        <div class="kpi-foot">Billed accounts</div>
      </div>
      <div class="glass kpi rise" style="--i:5">
        <div class="kpi-label">Average invoice</div>
        <div class="kpi-val">₹<span data-count="{{ kpis.avg_invoice }}" data-dec="2">0</span></div>
        <div class="kpi-foot">Revenue per bill</div>
      </div>
    </section>

    {% if issues %}
    <section class="glass card rise" style="--i:6">
      <div class="head">
        <div>
          <h2>Audit issues</h2>
          <p>Line math, total mismatches, duplicate IDs, date logic and missing fields</p>
        </div>
        {% if is_fixed %}
          <span class="pill pill-ok"><span class="dot"></span>All fixes applied</span>
        {% else %}
          <form action="/fix" method="post" style="margin:0;" data-load>
            <button class="btn btn-warm" type="submit">Fix all issues</button>
          </form>
        {% endif %}
      </div>
      <div class="chips" id="chips" role="group" aria-label="Filter issues">
        <button class="chip on" data-f="all" type="button">All</button>
        <button class="chip" data-f="math" type="button">Math</button>
        <button class="chip" data-f="date" type="button">Dates</button>
        <button class="chip" data-f="dup" type="button">Duplicates</button>
        <button class="chip" data-f="other" type="button">Missing / other</button>
      </div>
      <div class="tbl">
        <table>
          <thead><tr><th>Source file</th><th>Row</th><th>Invoice ID</th><th>Issue</th><th>Details</th></tr></thead>
          <tbody id="issueBody">
            {% for i in issues %}
              {% if 'Math' in i.type or 'Mismatch' in i.type or 'Negative' in i.type %}{% set cat = 'math' %}
              {% elif 'Date' in i.type %}{% set cat = 'date' %}
              {% elif 'Duplicate' in i.type %}{% set cat = 'dup' %}
              {% else %}{% set cat = 'other' %}{% endif %}
            <tr data-cat="{{ cat }}">
              <td class="mono">{{ i.file }}</td>
              <td class="mono">{{ i.row }}</td>
              <td class="mono">{{ i.invoice_id }}</td>
              <td><span class="tag t-{{ cat }}">{{ i.type }}</span></td>
              <td>{{ i.detail }}</td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </section>
    {% endif %}

    <section class="charts">
      <div class="glass card rise" style="--i:7">
        <div class="head"><div><h2>Monthly performance</h2><p>Revenue and month-over-month growth</p></div></div>
        <div class="chart-box"><canvas id="monthlyChart"></canvas></div>
        <div class="tbl">
          <table>
            <thead><tr><th>Month</th><th class="num">Invoices</th><th class="num">Revenue</th><th class="num">MoM</th></tr></thead>
            <tbody>
              {% for r in monthly %}
              <tr>
                <td class="mono">{{ r.month }}</td>
                <td class="num">{{ r.invoices }}</td>
                <td class="num">₹{{ "{:,.2f}".format(r.revenue) }}</td>
                <td class="num">
                  {% if r.mom_growth_pct > 0 %}<span class="g-pos">▲ {{ r.mom_growth_pct }}%</span>
                  {% elif r.mom_growth_pct < 0 %}<span class="g-neg">▼ {{ r.mom_growth_pct|abs }}%</span>
                  {% else %}<span class="g-flat">0.0%</span>{% endif %}
                </td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>

      <div class="glass card rise" style="--i:8">
        <div class="head"><div><h2>Weekly trend</h2><p>Revenue by week start date</p></div></div>
        <div class="chart-box"><canvas id="weeklyChart"></canvas></div>
        <div class="tbl">
          <table>
            <thead><tr><th>Week of</th><th class="num">Invoices</th><th class="num">Revenue</th><th class="num">WoW</th></tr></thead>
            <tbody>
              {% for r in weekly %}
              <tr>
                <td class="mono">{{ r.week }}</td>
                <td class="num">{{ r.invoices }}</td>
                <td class="num">₹{{ "{:,.2f}".format(r.revenue) }}</td>
                <td class="num">
                  {% if r.wow_growth_pct > 0 %}<span class="g-pos">▲ {{ r.wow_growth_pct }}%</span>
                  {% elif r.wow_growth_pct < 0 %}<span class="g-neg">▼ {{ r.wow_growth_pct|abs }}%</span>
                  {% else %}<span class="g-flat">0.0%</span>{% endif %}
                </td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <script>
      const mData = {{ monthly | tojson }};
      const wData = {{ weekly | tojson }};
      const rupee = (v) => '₹' + Number(v).toLocaleString('en-IN');

      Chart.defaults.font.family = "'DM Sans', sans-serif";
      Chart.defaults.color = '#9aa0c7';

      const opts = {
        responsive: true, maintainAspectRatio: false,
        animation: { duration: 1300, easing: 'easeOutQuart' },
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: 'rgba(13,16,48,.95)', borderColor: 'rgba(255,255,255,.15)', borderWidth: 1,
            padding: 12, cornerRadius: 10, displayColors: false,
            callbacks: { label: (c) => rupee(c.parsed.y) }
          }
        },
        scales: {
          x: { grid: { display: false }, border: { display: false }, ticks: { font: { size: 11 } } },
          y: {
            beginAtZero: true, border: { display: false }, grid: { color: 'rgba(255,255,255,.06)' },
            ticks: { font: { size: 11 }, callback: (v) => '₹' + (v >= 1000 ? (v / 1000) + 'k' : v) }
          }
        }
      };

      const mCtx = document.getElementById('monthlyChart').getContext('2d');
      const mGrad = mCtx.createLinearGradient(0, 0, 0, 240);
      mGrad.addColorStop(0, '#ffb454'); mGrad.addColorStop(1, 'rgba(255,180,84,.25)');
      new Chart(mCtx, {
        type: 'bar',
        data: { labels: mData.map(x => x.month), datasets: [{ data: mData.map(x => x.revenue), backgroundColor: mGrad, borderRadius: 8, maxBarThickness: 46 }] },
        options: opts
      });

      const wCtx = document.getElementById('weeklyChart').getContext('2d');
      const wGrad = wCtx.createLinearGradient(0, 0, 0, 240);
      wGrad.addColorStop(0, 'rgba(62,230,193,.38)'); wGrad.addColorStop(1, 'rgba(62,230,193,0)');
      new Chart(wCtx, {
        type: 'line',
        data: { labels: wData.map(x => x.week), datasets: [{
          data: wData.map(x => x.revenue), borderColor: '#3ee6c1', backgroundColor: wGrad, fill: true,
          borderWidth: 2.5, tension: .38, pointRadius: 3, pointHoverRadius: 6, pointBackgroundColor: '#3ee6c1'
        }] },
        options: opts
      });
    </script>
  {% endif %}
</main>

<script>
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Count-up numbers
  document.querySelectorAll('[data-count]').forEach((el) => {
    const end = parseFloat(el.dataset.count) || 0;
    const dec = parseInt(el.dataset.dec || '0', 10);
    const fmt = (v) => v.toLocaleString('en-IN', { minimumFractionDigits: dec, maximumFractionDigits: dec });
    if (reduce) { el.textContent = fmt(end); return; }
    const t0 = performance.now(), dur = 1400;
    const tick = (t) => {
      const p = Math.min((t - t0) / dur, 1);
      el.textContent = fmt(end * (1 - Math.pow(1 - p, 4)));
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });

  // Health ring
  const ring = document.getElementById('ringProg');
  if (ring) {
    const pct = parseFloat(ring.dataset.pct) || 0;
    setTimeout(() => { ring.style.strokeDashoffset = 565.5 * (1 - pct / 100); }, 250);
  }

  // Issue filter chips
  const chips = document.getElementById('chips');
  if (chips) {
    chips.addEventListener('click', (e) => {
      const b = e.target.closest('.chip'); if (!b) return;
      chips.querySelectorAll('.chip').forEach(c => c.classList.toggle('on', c === b));
      document.querySelectorAll('#issueBody tr').forEach(tr => {
        tr.classList.toggle('hide', b.dataset.f !== 'all' && tr.dataset.cat !== b.dataset.f);
      });
    });
  }

  // Upload zone
  const fileInput = document.getElementById('fileInput');
  const fileCount = document.getElementById('fileCount');
  const dz = document.getElementById('dropzone');
  const showCount = () => { fileCount.textContent = fileInput.files.length ? fileInput.files.length + ' file(s) ready' : ''; };
  fileInput.addEventListener('change', showCount);
  ['dragenter', 'dragover'].forEach(n => dz.addEventListener(n, (e) => { e.preventDefault(); dz.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(n => dz.addEventListener(n, (e) => { e.preventDefault(); dz.classList.remove('over'); }));
  dz.addEventListener('drop', (e) => { fileInput.files = e.dataTransfer.files; showCount(); });

  // Loading overlay on any action that reloads data
  const loader = document.getElementById('loader');
  document.getElementById('uploadForm').addEventListener('submit', () => loader.classList.add('show'));
  document.querySelectorAll('form[data-load]').forEach(f => f.addEventListener('submit', () => loader.classList.add('show')));
  document.querySelectorAll('a[data-load]').forEach(a => a.addEventListener('click', () => loader.classList.add('show')));
  window.addEventListener('pageshow', () => loader.classList.remove('show'));
</script>
</body>
</html>
"""


@app.route("/")
def index():
    active_df = STATE["fixed_df"] if STATE["is_fixed"] else STATE["raw_df"]
    weekly, monthly, kpis = [], [], None
    if active_df is not None and not active_df.empty:
        w_df, m_df, kpis = build_summaries(active_df)
        weekly = w_df.to_dict(orient="records")
        monthly = m_df.to_dict(orient="records")
    return render_template_string(
        HTML, issues=STATE["issues"], is_fixed=STATE["is_fixed"],
        weekly=weekly, monthly=monthly, kpis=kpis,
    )


def _load(df):
    STATE["raw_df"] = df
    STATE["fixed_df"] = None
    STATE["issues"] = audit_bills(df)
    STATE["is_fixed"] = False


@app.route("/load-sample")
def load_sample():
    _load(load_bills_from_folder("sample_bills"))
    return redirect(url_for("index"))


@app.route("/upload", methods=["POST"])
def upload():
    files = [f for f in request.files.getlist("files") if f and f.filename]
    if not files:
        return redirect(url_for("index"))
    _load(load_bills_from_uploads(files))
    return redirect(url_for("index"))


@app.route("/fix", methods=["POST"])
def fix():
    if STATE["raw_df"] is not None:
        STATE["fixed_df"] = fix_bills(STATE["raw_df"])
        STATE["is_fixed"] = True
    return redirect(url_for("index"))


@app.route("/reset")
def reset():
    STATE.update({"raw_df": None, "fixed_df": None, "issues": [], "is_fixed": False})
    return redirect(url_for("index"))


@app.route("/download")
def download():
    if not STATE["is_fixed"] or STATE["fixed_df"] is None:
        return redirect(url_for("index"))
    w_df, m_df, _ = build_summaries(STATE["fixed_df"])
    excel_io = export_excel_report(STATE["fixed_df"], STATE["issues"], w_df, m_df)
    return send_file(excel_io, download_name="MBR_Cleaned_Report.xlsx", as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True)