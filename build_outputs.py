"""
build_outputs.py
----------------
Builds the public deliverables from the summary CSVs in powerbi/:

  1. docs/index.html                - interactive web dashboard (GitHub Pages)
  2. README.md                      - fills the cleaning-log and model tables
  3. reports/executive_summary.md   - fills the key numbers

Run it from the project folder after the SQL scripts and the notebook:

    python build_outputs.py

Only pandas is needed. The dashboard is one self-contained HTML file
(no internet or chart library required to view it).
"""

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
CSV = ROOT / "powerbi"

TABLES = [
    "cleaning_log", "demand_hour_weekday", "demand_hour_by_month",
    "demand_zone_month", "earnings_zone", "earnings_zone_hour",
    "fare_by_distance", "tips_by_passengers", "payment_mix", "model_results",
]


def load():
    data = {}
    for name in TABLES:
        path = CSV / f"{name}.csv"
        if not path.exists():
            raise SystemExit(f"Missing {path}. Run the SQL scripts and the notebook first.")
        df = pd.read_csv(path, encoding="utf-8")
        data[name] = df
    return data


def key_numbers(d):
    """Numbers quoted in the README and the executive summary."""
    log = d["cleaning_log"]
    is_valid = log["rule"].str.contains("valid", case=False)
    raw = int(log["trips"].sum())
    valid = int(log.loc[is_valid, "trips"].sum())

    zones = d["demand_zone_month"].groupby("pu_zone")["trips"].sum().sort_values(ascending=False)
    top10_share = zones.head(10).sum() / zones.sum() * 100

    hm = d["demand_hour_by_month"].pivot(index="pickup_hour", columns="pickup_month",
                                         values="pct_of_month")
    min_corr = hm.corr().where(lambda c: c < 0.99999).min().min()

    mr = d["model_results"]
    best = mr[~mr["model"].str.contains("baseline")].sort_values("MAE").groupby("target").head(1)
    best = best.set_index("target")
    base = mr[mr["model"].str.contains("baseline")].set_index("target")

    return {
        "RAW_TRIPS": f"{raw:,}",
        "VALID_TRIPS": f"{valid:,}",
        "VALID_PCT": f"{valid / raw * 100:.2f}%",
        "REMOVED_PCT": f"{(raw - valid) / raw * 100:.2f}%",
        "TOP10_SHARE": f"{top10_share:.0f}%",
        "MONTH_CORR": f"{min_corr:.3f}",
        "FARE_MAE": f"${best.loc['fare_amount', 'MAE']:.2f}",
        "FARE_R2": f"{best.loc['fare_amount', 'R2']:.2f}",
        "FARE_MODEL": best.loc["fare_amount", "model"],
        "FARE_BASE_MAE": f"${base.loc['fare_amount', 'MAE']:.2f}",
        "DUR_MAE": f"{best.loc['duration_min', 'MAE']:.1f} min",
        "DUR_R2": f"{best.loc['duration_min', 'R2']:.2f}",
        "DUR_MODEL": best.loc["duration_min", "model"],
        "DUR_BASE_MAE": f"{base.loc['duration_min', 'MAE']:.1f} min",
    }


def md_table(df, headers):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def blocks(d):
    log = d["cleaning_log"].copy()
    log["trips"] = log["trips"].map(lambda v: f"{int(v):,}")
    log["pct_of_raw"] = log["pct_of_raw"].map(lambda v: f"{v:.2f}%")

    mr = d["model_results"].copy()
    mr["target"] = mr["target"].map({"duration_min": "Trip duration (min)",
                                     "fare_amount": "Fare ($)"}).fillna(mr["target"])
    return {
        "CLEANING_LOG": "\n" + md_table(log, ["Rule (first one failed)", "Trips", "% of raw"]) + "\n",
        "MODEL_RESULTS": "\n" + md_table(mr, ["Target", "Model", "MAE", "RMSE", "R²"]) + "\n",
    }


def fill_markers(path, values):
    """Replace text between <!--NAME--> and <!--/NAME--> markers. Safe to re-run."""
    if not path.exists():
        print(f"  skipped {path} (not found)")
        return
    text = path.read_text(encoding="utf-8")
    for name, value in values.items():
        text = re.sub(rf"(<!--{name}-->).*?(<!--/{name}-->)",
                      lambda m: m.group(1) + value + m.group(2), text, flags=re.S)
    path.write_text(text, encoding="utf-8")
    print(f"  filled {path.relative_to(ROOT)}")


def build_dashboard(d, nums):
    payload = {name: json.loads(df.to_json(orient="records")) for name, df in d.items()}
    payload["numbers"] = nums
    html = TEMPLATE.replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"  built {out.relative_to(ROOT)}")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NYC Taxi Benchmark for a Lagos Ride-Hailing Launch</title>
<style>
.viz-root{
  color-scheme:light;
  --surface-0:#f6f6f4; --surface-1:#ffffff; --border:#e4e4e0;
  --text-primary:#191919; --text-secondary:#666666; --grid:#ececec; --muted:#d9d9d9;
  --series-1:#257de0; --series-2:#f47230; --series-3:#00b894;
  --seq:#cce3fd,#b6d5f8,#9dc8f7,#84b9f3,#6aabf1,#519ced,#338ced,#257de0,#2370cd,#1b64be,#1757ac,#0f4a96,#0e3d7e;
}
@media (prefers-color-scheme: dark){
  .viz-root{
    color-scheme:dark;
    --surface-0:#111111; --surface-1:#191919; --border:#2e2e2e;
    --text-primary:#efefef; --text-secondary:#9c9c9c; --grid:#2a2a2a; --muted:#383838;
    --series-1:#338ced; --series-2:#e76624; --series-3:#00a888;
    --seq:#0e3d7e,#0f4a96,#1757ac,#1b64be,#2370cd,#257de0,#338ced,#519ced,#6aabf1,#84b9f3,#9dc8f7,#b6d5f8,#cce3fd;
  }
}
*{box-sizing:border-box}
body{margin:0}
.viz-root{font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--surface-0);
  color:var(--text-primary);min-height:100vh}
.wrap{max-width:1200px;margin:0 auto;padding:28px 20px 48px}
header h1{font-size:24px;margin:0 0 4px}
header p{margin:0;color:var(--text-secondary);max-width:820px}
.tabs{display:flex;gap:4px;margin:22px 0 16px;border-bottom:1px solid var(--border);flex-wrap:wrap}
.tabs button{font:inherit;background:none;border:0;padding:10px 14px;cursor:pointer;color:var(--text-secondary);
  border-bottom:2px solid transparent;margin-bottom:-1px}
.tabs button[aria-selected=true]{color:var(--text-primary);border-color:var(--series-1);font-weight:600}
.page{display:none}.page.active{display:block}
.grid{display:grid;grid-template-columns:repeat(12,1fr);gap:16px}
.card{background:var(--surface-1);border:1px solid var(--border);border-radius:10px;padding:16px;min-width:0}
.card h2{font-size:15px;margin:0 0 2px}
.card .sub{color:var(--text-secondary);font-size:12.5px;margin:0 0 10px}
.s3{grid-column:span 3}.s4{grid-column:span 4}.s5{grid-column:span 5}.s6{grid-column:span 6}
.s7{grid-column:span 7}.s8{grid-column:span 8}.s12{grid-column:span 12}
@media (max-width:860px){.s3,.s4,.s5,.s6,.s7,.s8{grid-column:span 12}}
.kpi .v{font-size:28px;font-weight:650;letter-spacing:-.01em}
.kpi .l{color:var(--text-secondary);font-size:12.5px}
.filters{display:flex;gap:10px;align-items:center;margin:0 0 14px;color:var(--text-secondary)}
select{font:inherit;padding:5px 8px;border-radius:6px;border:1px solid var(--border);background:var(--surface-1);
  color:var(--text-primary)}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:6px 8px;text-align:right;border-bottom:1px solid var(--grid);white-space:nowrap}
th{color:var(--text-secondary);font-weight:600}
th:first-child,td:first-child{text-align:left;white-space:normal}
.note{font-size:12.5px;color:var(--text-secondary);margin:10px 0 0}
svg text{fill:var(--text-secondary);font-size:11.5px}
svg .lbl{fill:var(--text-primary)}
#tip{position:fixed;pointer-events:none;background:var(--surface-1);color:var(--text-primary);
  border:1px solid var(--border);border-radius:6px;padding:6px 9px;font-size:12.5px;
  box-shadow:0 4px 14px rgba(0,0,0,.15);display:none;z-index:10;max-width:260px}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12.5px;color:var(--text-secondary);margin:0 0 6px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px;vertical-align:-1px}
footer{margin-top:28px;color:var(--text-secondary);font-size:12.5px}
footer a{color:inherit}
</style>
</head>
<body>
<div class="viz-root">
<div class="wrap">
<header>
  <h1>NYC Taxi Benchmark for a Lagos Ride-Hailing Launch</h1>
  <p>Analysis of yellow-taxi trips, January to March 2025, for Zenta Mobility (fictional client brief).
  NYC is used as a mature-market benchmark: the method transfers to Lagos; the exact zones and hours do not.</p>
</header>
<div class="tabs" role="tablist">
  <button role="tab" data-page="demand" aria-selected="true">Demand</button>
  <button role="tab" data-page="pricing" aria-selected="false">Pricing &amp; Earnings</button>
  <button role="tab" data-page="zones" aria-selected="false">Zones</button>
</div>

<section class="page active" id="demand">
  <div class="grid">
    <div class="card kpi s3"><div class="v" id="k-raw"></div><div class="l">Raw trip records</div></div>
    <div class="card kpi s3"><div class="v" id="k-valid"></div><div class="l">Valid trips analysed</div></div>
    <div class="card kpi s3"><div class="v" id="k-pct"></div><div class="l">Share of records kept</div></div>
    <div class="card kpi s3"><div class="v" id="k-top10"></div><div class="l">Pickups in the top 10 of ~260 zones</div></div>
    <div class="card s12"><h2>When demand peaks</h2>
      <p class="sub">Average pickups per day, by weekday and hour of pickup. Averaged per calendar day, so weekdays that occur more often are not overcounted.</p>
      <div id="c-heat"></div></div>
    <div class="card s6"><h2>The daily pattern is stable month to month</h2>
      <p class="sub">Share of each month's trips by hour of pickup</p>
      <div id="c-stab"></div></div>
    <div class="card s6"><h2>Busiest pickup zones</h2>
      <div class="filters"><label for="f-month">Month</label>
        <select id="f-month"><option value="all">Jan to Mar</option><option value="1">January</option>
        <option value="2">February</option><option value="3">March</option></select></div>
      <div id="c-zones"></div></div>
    <div class="card s12"><h2>How dirty is the data? Cleaning log</h2>
      <p class="sub">Each trip is counted once, under the first rule it fails. Rules are applied in this order.</p>
      <div id="t-clean"></div></div>
  </div>
</section>

<section class="page" id="pricing">
  <div class="grid">
    <div class="card s6"><h2>Short trips earn the most per mile</h2>
      <p class="sub">Fare per mile (total fares ÷ total miles) by trip distance</p><div id="c-fpm"></div></div>
    <div class="card s6"><h2>Tip % falls as trips get longer</h2>
      <p class="sub">Card tips as % of fare, by trip distance (cash tips are not recorded)</p><div id="c-tipd"></div></div>
    <div class="card s5"><h2>Passenger count barely matters</h2>
      <p class="sub">Card tips as % of fare, by passengers (1 to 6)</p><div id="c-tipp"></div></div>
    <div class="card s7"><h2>Payment mix</h2>
      <p class="sub">Valid trips by payment type</p><div id="t-pay"></div>
      <p class="note">Cash trips always show a $0 tip: cash tips are never recorded, so tip analysis uses card trips only.</p></div>
    <div class="card s12"><h2>Can fare and duration be estimated at booking time?</h2>
      <p class="sub">Trained on January and February, tested on March. Features known at booking: distance, pickup hour, weekday, pickup and dropoff zone, airport flags.</p>
      <div id="t-model"></div>
      <p class="note">MAE = typical error in real units. A useful model must beat the baseline (always predicting the median). Distance here is the metered distance; a live app would use the route planner's estimate, so real-world error would be somewhat higher.</p></div>
  </div>
</section>

<section class="page" id="zones">
  <div class="filters"><label for="f-boro">Borough</label><select id="f-boro"></select></div>
  <div class="grid">
    <div class="card kpi s4"><div class="v" id="k-rph"></div><div class="l">Revenue per occupied hour (weighted: total revenue ÷ total hours)</div></div>
    <div class="card kpi s4"><div class="v" id="k-ztrips"></div><div class="l">Trips in zones shown</div></div>
    <div class="card kpi s4"><div class="v" id="k-nz"></div><div class="l">Zones shown (3,000+ trips)</div></div>
    <div class="card s7"><h2>Where to incentivise drivers: volume vs earnings</h2>
      <p class="sub">Each dot is a pickup zone. Top-right = busy and well-paid. Horizontal axis is logarithmic.</p>
      <div id="c-scatter"></div>
      <p class="note">Airport rates exclude the time drivers spend queueing in taxi lots, so they are overstated.</p></div>
    <div class="card s5"><h2>Top 15 zones by revenue per occupied hour</h2>
      <p class="sub">fare + surcharges kept by the driver + tip, ÷ hours with a passenger</p><div id="c-rph"></div></div>
    <div class="card s12"><h2>Earnings by hour in the 15 busiest zones</h2>
      <p class="sub">Revenue per occupied hour. Grey = fewer than 300 trips in that hour, left out as too noisy.</p><div id="c-zh"></div></div>
  </div>
</section>

<footer>
  Data: NYC Taxi &amp; Limousine Commission trip records (yellow taxi, Jan to Mar 2025). Built with SQL (DuckDB) and Python.
  Metric definitions and code: see the project README on GitHub.
</footer>
</div>
<div id="tip"></div>
</div>

<script>
const D = __DATA__;
const NS = "http://www.w3.org/2000/svg";
const css = n => getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(n).trim();
const fmt = (v, d=0) => Number(v).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});
const MONTHS = {1:"January",2:"February",3:"March"};
const PAY = {0:"Flex Fare (app-booked, upfront price)",1:"Card",2:"Cash",3:"No charge",4:"Dispute",5:"Unknown"};

function el(tag, attrs={}, parent){ const e=document.createElementNS(NS,tag);
  for(const k in attrs) e.setAttribute(k,attrs[k]); if(parent) parent.appendChild(e); return e; }
function svg(box, w, h){ box.innerHTML=""; return el("svg",{width:w,height:h,viewBox:`0 0 ${w} ${h}`,role:"img"},box); }
const tip = document.getElementById("tip");
function hover(node, html){
  node.addEventListener("mousemove", e=>{ tip.innerHTML=html; tip.style.display="block";
    const x=Math.min(e.clientX+14, innerWidth-tip.offsetWidth-8); tip.style.left=x+"px"; tip.style.top=(e.clientY+14)+"px"; });
  node.addEventListener("mouseleave", ()=> tip.style.display="none");
}
function niceStep(v){ const p=Math.pow(10,Math.floor(Math.log10(v))); for(const m of [1,2,2.5,5,10]) if(m*p>=v) return m*p; return 10*p; }
function niceMax(v){ const st=niceStep(v/4); return Math.ceil(v/st)*st; }
function ticks(lo,hi){ const st=niceStep((hi-lo)/4), out=[]; for(let v=Math.ceil(lo/st)*st; v<=hi+1e-9; v+=st) out.push(v); return out; }
function seqColor(t){ const r=css("--seq").split(",").map(s=>s.trim()); t=Math.max(0,Math.min(1,t));
  return r[Math.round(t*(r.length-1))]; }
function roundedBar(x,y,w,h,horizontal){ // 4px rounded data end, square at the baseline
  const r=Math.min(4, horizontal? h/2 : w/2, horizontal? w : h);
  return horizontal
    ? `M${x},${y}H${x+w-r}Q${x+w},${y} ${x+w},${y+r}V${y+h-r}Q${x+w},${y+h} ${x+w-r},${y+h}H${x}Z`
    : `M${x},${y+h}V${y+r}Q${x},${y} ${x+r},${y}H${x+w-r}Q${x+w},${y} ${x+w},${y+r}V${y+h}Z`;
}

// Horizontal bars: label left, value label at bar end
function barH(box, items, valueFmt){
  const W=box.clientWidth, lw=Math.min(210, W*0.42), rh=24, gap=2, top=4;
  const H=top+items.length*(rh+gap)+4, s=svg(box,W,H), max=Math.max(...items.map(d=>d.value));
  const scale=(W-lw-70)/max;
  items.forEach((d,i)=>{ const y=top+i*(rh+gap);
    el("text",{x:lw-8,y:y+rh/2+4,"text-anchor":"end",class:"lbl"},s).textContent=d.label;
    const w=Math.max(1,d.value*scale);
    const p=el("path",{d:roundedBar(lw,y+3,w,rh-6,true),fill:css("--series-1")},s);
    el("text",{x:lw+w+6,y:y+rh/2+4},s).textContent=valueFmt(d.value);
    const hit=el("rect",{x:0,y:y,width:W,height:rh,fill:"transparent"},s); hover(hit,d.tip); });
}

// Vertical bars with a value label on top
function barV(box, items, valueFmt, yTitle){
  const W=box.clientWidth, H=230, m={t:20,r:8,b:40,l:44}, s=svg(box,W,H);
  const max=niceMax(Math.max(...items.map(d=>d.value))), iw=W-m.l-m.r, ih=H-m.t-m.b;
  const bw=iw/items.length;
  for(const v of ticks(0,max)){ const y=m.t+ih-ih*v/max;
    el("line",{x1:m.l,x2:W-m.r,y1:y,y2:y,stroke:css("--grid")},s);
    el("text",{x:m.l-6,y:y+4,"text-anchor":"end"},s).textContent=valueFmt(v,true); }
  el("text",{x:12,y:m.t+ih/2,transform:`rotate(-90 12 ${m.t+ih/2})`,"text-anchor":"middle"},s).textContent=yTitle;
  items.forEach((d,i)=>{ const h=ih*d.value/max, x=m.l+i*bw+bw*0.18, w=bw*0.64, y=m.t+ih-h;
    el("path",{d:roundedBar(x,y,w,h,false),fill:css("--series-1")},s);
    el("text",{x:x+w/2,y:y-5,"text-anchor":"middle",class:"lbl"},s).textContent=valueFmt(d.value);
    el("text",{x:x+w/2,y:H-m.b+16,"text-anchor":"middle"},s).textContent=d.label;
    const hit=el("rect",{x:m.l+i*bw,y:m.t,width:bw,height:ih,fill:"transparent"},s); hover(hit,d.tip); });
}

// Multi-line chart over the 24 hours, crosshair tooltip
function lines(box, series, yFmt, yTitle){
  const W=box.clientWidth, H=250, m={t:10,r:16,b:34,l:44}, s=svg(box,W,H);
  const all=series.flatMap(d=>d.points.map(p=>p.y)), max=niceMax(Math.max(...all));
  const iw=W-m.l-m.r, ih=H-m.t-m.b, X=h=>m.l+iw*h/23, Y=v=>m.t+ih-ih*v/max;
  for(const v of ticks(0,max)){ el("line",{x1:m.l,x2:W-m.r,y1:Y(v),y2:Y(v),stroke:css("--grid")},s);
    el("text",{x:m.l-6,y:Y(v)+4,"text-anchor":"end"},s).textContent=yFmt(v); }
  for(let h=0;h<24;h+=3) el("text",{x:X(h),y:H-m.b+16,"text-anchor":"middle"},s).textContent=h;
  el("text",{x:m.l+iw/2,y:H-2,"text-anchor":"middle"},s).textContent="Hour of pickup";
  el("text",{x:12,y:m.t+ih/2,transform:`rotate(-90 12 ${m.t+ih/2})`,"text-anchor":"middle"},s).textContent=yTitle;
  series.forEach(d=>{ el("path",{d:d.points.map((p,i)=>(i?"L":"M")+X(p.x)+","+Y(p.y)).join(""),
    fill:"none",stroke:d.color,"stroke-width":2,"stroke-linejoin":"round"},s); });
  const cross=el("line",{y1:m.t,y2:m.t+ih,stroke:css("--text-secondary"),"stroke-dasharray":"3 3",opacity:0},s);
  const hit=el("rect",{x:m.l,y:m.t,width:iw,height:ih,fill:"transparent"},s);
  hit.addEventListener("mousemove",e=>{ const r=s.getBoundingClientRect();
    const h=Math.max(0,Math.min(23,Math.round((e.clientX-r.left-m.l)/iw*23)));
    cross.setAttribute("x1",X(h)); cross.setAttribute("x2",X(h)); cross.setAttribute("opacity",1);
    tip.innerHTML=`<b>Hour ${h}:00</b><br>`+series.map(d=>`<i style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${d.color};margin-right:5px"></i>${d.name}: ${yFmt(d.points[h].y,true)}`).join("<br>");
    tip.style.display="block"; tip.style.left=Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8)+"px"; tip.style.top=(e.clientY+14)+"px"; });
  hit.addEventListener("mouseleave",()=>{ tip.style.display="none"; cross.setAttribute("opacity",0); });
}
function legend(box, items){ const d=document.createElement("div"); d.className="legend";
  d.innerHTML=items.map(i=>`<span><i style="background:${i.color}"></i>${i.name}</span>`).join(""); box.prepend(d); }

// Heatmap: rows x 24 hours, one-hue sequential scale, legend
function heatmap(box, rows, value, valueFmt, labelW){
  const W=box.clientWidth, cols=24, lw=labelW, cw=(W-lw-8)/cols, ch=22, gap=1, top=4;
  const H=top+rows.length*ch+52, s=svg(box,W,H);
  const vals=rows.flatMap(r=>[...Array(cols).keys()].map(c=>value(r,c))).filter(v=>v!=null);
  const lo=Math.min(...vals), hi=Math.max(...vals);
  rows.forEach((r,i)=>{ const y=top+i*ch;
    el("text",{x:lw-8,y:y+ch/2+4,"text-anchor":"end",class:"lbl"},s).textContent=r.label;
    for(let c=0;c<cols;c++){ const v=value(r,c), x=lw+c*cw;
      const rect=el("rect",{x:x+gap/2,y:y+gap/2,width:cw-gap,height:ch-gap,rx:2,
        fill: v==null? css("--muted") : seqColor((v-lo)/(hi-lo||1))},s);
      hover(rect, `<b>${r.label}, ${c}:00</b><br>`+(v==null?"Fewer than 300 trips":valueFmt(v))); } });
  const ay=top+rows.length*ch+14;
  for(let c=0;c<cols;c+=3) el("text",{x:lw+c*cw+cw/2,y:ay,"text-anchor":"middle"},s).textContent=c;
  el("text",{x:lw+12*cw,y:ay+14,"text-anchor":"middle"},s).textContent="Hour of pickup";
  const gx=lw, gy=ay+22, gw=160;
  for(let k=0;k<20;k++) el("rect",{x:gx+k*gw/20,y:gy,width:gw/20+0.5,height:8,fill:seqColor(k/19)},s);
  el("text",{x:gx-6,y:gy+8,"text-anchor":"end"},s).textContent=valueFmt(lo);
  el("text",{x:gx+gw+6,y:gy+8},s).textContent=valueFmt(hi);
}

// Scatter, log-x, max 3 colour groups
function scatter(box, pts, groups){
  const W=box.clientWidth, H=320, m={t:10,r:16,b:40,l:50}, s=svg(box,W,H);
  const xs=pts.map(p=>p.x), ys=pts.map(p=>p.y);
  const lx0=Math.floor(Math.log10(Math.min(...xs))), lx1=Math.ceil(Math.log10(Math.max(...xs)));
  const y0=Math.floor(Math.min(...ys)/10)*10, y1=Math.ceil(Math.max(...ys)/10)*10;
  const iw=W-m.l-m.r, ih=H-m.t-m.b;
  const X=v=>m.l+iw*(Math.log10(v)-lx0)/(lx1-lx0), Y=v=>m.t+ih-ih*(v-y0)/(y1-y0);
  for(const v of ticks(y0,y1)){ el("line",{x1:m.l,x2:W-m.r,y1:Y(v),y2:Y(v),stroke:css("--grid")},s);
    el("text",{x:m.l-6,y:Y(v)+4,"text-anchor":"end"},s).textContent="$"+fmt(v); }
  for(let p=lx0;p<=lx1;p++){ const v=Math.pow(10,p);
    el("line",{x1:X(v),x2:X(v),y1:m.t,y2:m.t+ih,stroke:css("--grid")},s);
    el("text",{x:X(v),y:H-m.b+16,"text-anchor":"middle"},s).textContent=v>=1e6?fmt(v/1e6)+"M":v>=1e3?fmt(v/1e3)+"k":v; }
  el("text",{x:m.l+iw/2,y:H-4,"text-anchor":"middle"},s).textContent="Trips, Jan to Mar (log scale)";
  el("text",{x:12,y:m.t+ih/2,transform:`rotate(-90 12 ${m.t+ih/2})`,"text-anchor":"middle"},s).textContent="Revenue per occupied hour";
  pts.forEach(p=>{ const c=el("circle",{cx:X(p.x),cy:Y(p.y),r:5,fill:p.color,stroke:css("--surface-1"),"stroke-width":2},s);
    const hit=el("circle",{cx:X(p.x),cy:Y(p.y),r:10,fill:"transparent"},s); hover(hit,p.tip); });
  legend(box, groups);
}

function table(box, headers, rows){
  box.innerHTML = "<table><thead><tr>"+headers.map(h=>`<th>${h}</th>`).join("")+"</tr></thead><tbody>"+
    rows.map(r=>"<tr>"+r.map(c=>`<td>${c}</td>`).join("")+"</tr>").join("")+"</tbody></table>";
}

// ---------------- Pages ----------------
const N = D.numbers;
function renderDemand(){
  document.getElementById("k-raw").textContent=N.RAW_TRIPS;
  document.getElementById("k-valid").textContent=N.VALID_TRIPS;
  document.getElementById("k-pct").textContent=N.VALID_PCT;
  document.getElementById("k-top10").textContent=N.TOP10_SHARE;

  const hw=D.demand_hour_weekday;
  const days=[...new Map(hw.map(r=>[r.weekday_num,r.pickup_weekday])).entries()].sort((a,b)=>a[0]-b[0]);
  const look={}; hw.forEach(r=>look[r.weekday_num+"_"+r.pickup_hour]=r.avg_trips_per_day);
  heatmap(document.getElementById("c-heat"), days.map(([n,name])=>({n,label:name})),
    (r,c)=>look[r.n+"_"+c] ?? null, v=>fmt(v)+" trips/day", 90);

  const hm=D.demand_hour_by_month, colors=[css("--series-1"),css("--series-2"),css("--series-3")];
  const months=[...new Set(hm.map(r=>r.pickup_month))].sort();
  const series=months.map((mo,i)=>({name:MONTHS[mo]||mo,color:colors[i%3],
    points:[...Array(24).keys()].map(h=>({x:h,y:(hm.find(r=>r.pickup_month==mo&&r.pickup_hour==h)||{}).pct_of_month||0}))}));
  const box=document.getElementById("c-stab"); lines(box, series, (v,t)=>t? v.toFixed(2)+"%" : v.toFixed(0)+"%", "% of month's trips");
  legend(box, series);

  renderZonesByMonth();
  const cl=D.cleaning_log;
  table(document.getElementById("t-clean"), ["Rule","Trips","% of raw"],
    cl.map(r=>[r.rule.replace(/^\d+\s*/,""), fmt(r.trips), r.pct_of_raw.toFixed(2)+"%"]));
}
function renderZonesByMonth(){
  const m=document.getElementById("f-month").value, agg={};
  D.demand_zone_month.filter(r=>m==="all"||r.pickup_month==m).forEach(r=>{
    const k=r.pu_zone||("Zone "+r.PULocationID); agg[k]=agg[k]||{trips:0,boro:r.pu_borough}; agg[k].trips+=r.trips; });
  const items=Object.entries(agg).sort((a,b)=>b[1].trips-a[1].trips).slice(0,10)
    .map(([z,v])=>({label:z,value:v.trips,tip:`<b>${z}</b> (${v.boro})<br>${fmt(v.trips)} trips`}));
  barH(document.getElementById("c-zones"), items, v=>fmt(v/1000,0)+"k");
}

function renderPricing(){
  const fb=D.fare_by_distance.slice().sort((a,b)=>a.distance_band.localeCompare(b.distance_band));
  const lab=b=>b.replace(/^\d+:\s*/,"");
  barV(document.getElementById("c-fpm"), fb.map(r=>({label:lab(r.distance_band),value:r.fare_per_mile,
    tip:`<b>${lab(r.distance_band)}</b><br>$${r.fare_per_mile.toFixed(2)} per mile<br>Avg fare $${r.avg_fare.toFixed(2)}<br>${fmt(r.trips)} trips`})),
    (v,ax)=>"$"+(ax?fmt(v):v.toFixed(2)), "$ per mile");
  barV(document.getElementById("c-tipd"), fb.map(r=>({label:lab(r.distance_band),value:r.card_tip_pct,
    tip:`<b>${lab(r.distance_band)}</b><br>Card tip ${r.card_tip_pct.toFixed(1)}% of fare`})),
    (v,ax)=>ax?fmt(v)+"%":v.toFixed(1)+"%", "Tip % of fare");
  const tp=D.tips_by_passengers.filter(r=>r.passenger_count>=1&&r.passenger_count<=6);
  barV(document.getElementById("c-tipp"), tp.map(r=>({label:String(r.passenger_count),value:r.tip_pct,
    tip:`<b>${r.passenger_count} passenger(s)</b><br>Tip ${r.tip_pct.toFixed(1)}%<br>${fmt(r.card_trips)} card trips`})),
    (v,ax)=>ax?fmt(v)+"%":v.toFixed(1)+"%", "Tip % of fare");
  table(document.getElementById("t-pay"), ["Payment type","Trips","Share","Avg fare","Avg tip"],
    D.payment_mix.map(r=>[PAY[r.payment_type]||r.payment_type, fmt(r.trips), r.pct.toFixed(2)+"%",
      "$"+r.avg_fare.toFixed(2), "$"+r.avg_tip.toFixed(2)]));
  const T={duration_min:"Trip duration (minutes)",fare_amount:"Fare ($)"};
  table(document.getElementById("t-model"), ["Target","Model","MAE","RMSE","R²"],
    D.model_results.map(r=>[T[r.target]||r.target, r.model, r.MAE.toFixed(2), r.RMSE.toFixed(2), r.R2.toFixed(3)]));
}

function initBoroughs(){
  const b=[...new Set(D.earnings_zone.map(r=>r.pu_borough))].filter(Boolean).sort();
  document.getElementById("f-boro").innerHTML='<option value="all">All boroughs</option>'+b.map(x=>`<option>${x}</option>`).join("");
}
function renderZones(){
  const f=document.getElementById("f-boro").value;
  const ez=D.earnings_zone.filter(r=>f==="all"||r.pu_borough===f);
  const rev=ez.reduce((a,r)=>a+r.revenue,0), hrs=ez.reduce((a,r)=>a+r.occupied_hours,0);
  document.getElementById("k-rph").textContent="$"+(hrs? (rev/hrs).toFixed(2):"–");
  document.getElementById("k-ztrips").textContent=fmt(ez.reduce((a,r)=>a+r.trips,0));
  document.getElementById("k-nz").textContent=ez.length;
  // colour follows the borough, never its rank: Manhattan, Queens, everything else
  const G=[{name:"Manhattan",color:css("--series-1")},{name:"Queens",color:css("--series-2")},{name:"Other boroughs",color:css("--series-3")}];
  const g=b=>b==="Manhattan"?G[0]:b==="Queens"?G[1]:G[2];
  const present=G.filter(x=>ez.some(r=>g(r.pu_borough)===x));
  scatter(document.getElementById("c-scatter"), ez.map(r=>({x:r.trips,y:r.revenue_per_occupied_hour,color:g(r.pu_borough).color,
    tip:`<b>${r.pu_zone}</b> (${r.pu_borough})<br>${fmt(r.trips)} trips<br>$${r.revenue_per_occupied_hour.toFixed(2)} per occupied hour`})), present);
  const top=ez.slice().sort((a,b)=>b.revenue_per_occupied_hour-a.revenue_per_occupied_hour).slice(0,15);
  barH(document.getElementById("c-rph"), top.map(r=>({label:r.pu_zone,value:r.revenue_per_occupied_hour,
    tip:`<b>${r.pu_zone}</b> (${r.pu_borough})<br>$${r.revenue_per_occupied_hour.toFixed(2)} per occupied hour<br>${fmt(r.trips)} trips`})), v=>"$"+v.toFixed(0));
  const busiest=ez.slice().sort((a,b)=>b.trips-a.trips).slice(0,15);
  const zh={}; D.earnings_zone_hour.forEach(r=>zh[r.PULocationID+"_"+r.pickup_hour]=r.revenue_per_occupied_hour);
  heatmap(document.getElementById("c-zh"), busiest.map(r=>({id:r.PULocationID,label:r.pu_zone})),
    (r,c)=>zh[r.id+"_"+c] ?? null, v=>"$"+v.toFixed(0)+" per occupied hour", Math.min(220, document.getElementById("c-zh").clientWidth*0.3));
}

const pages={demand:renderDemand,pricing:renderPricing,zones:renderZones};
let current="demand";
document.querySelectorAll(".tabs button").forEach(b=>b.addEventListener("click",()=>{
  document.querySelectorAll(".tabs button").forEach(x=>x.setAttribute("aria-selected",x===b));
  document.querySelectorAll(".page").forEach(p=>p.classList.toggle("active",p.id===b.dataset.page));
  current=b.dataset.page; pages[current](); }));
document.getElementById("f-month").addEventListener("change",renderZonesByMonth);
document.getElementById("f-boro").addEventListener("change",renderZones);
let rt; addEventListener("resize",()=>{ clearTimeout(rt); rt=setTimeout(()=>pages[current](),150); });
matchMedia("(prefers-color-scheme: dark)").addEventListener("change",()=>pages[current]());
initBoroughs(); renderDemand();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    print("Building outputs from powerbi/*.csv ...")
    data = load()
    nums = key_numbers(data)
    build_dashboard(data, nums)
    values = {**nums, **blocks(data)}
    fill_markers(ROOT / "README.md", values)
    fill_markers(ROOT / "reports" / "executive_summary.md", values)
    print("Done. Key numbers:")
    for k, v in nums.items():
        print(f"  {k:14} {v}")
