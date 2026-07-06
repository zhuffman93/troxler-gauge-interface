import json
import uos
import uasyncio as asyncio
from microdot import Microdot, Response

app = Microdot()

_sessions = None
_main = None

def init(sessions_ref, main_module):
    global _sessions, _main
    _sessions = sessions_ref
    _main = main_module


def _storage_stats():
    """Return (used_kb, total_kb, pct_used) for the flash filesystem."""
    try:
        st = uos.statvfs("/")
        block_size = st[0]
        total_blocks = st[2]
        free_blocks = st[3]
        total_kb = (block_size * total_blocks) // 1024
        free_kb = (block_size * free_blocks) // 1024
        used_kb = total_kb - free_kb
        pct = int(used_kb * 100 / total_kb) if total_kb else 0
        return used_kb, total_kb, pct
    except OSError:
        return 0, 0, 0


def _all_sessions():
    """All sessions newest first."""
    return list(reversed(_sessions))


def _latest_result():
    for s in reversed(_sessions):
        if s.get("type") == "result":
            return s
    return None


# Static shell — no runtime substitution, served as-is.
# Dynamic content is loaded by JS via /api/dash/* endpoints.
DASHBOARD_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Troxler 3241-C</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: sans-serif; background: #f4f4f4; color: #1a1a1a; }

  header {
    background: #1a3a5c;
    color: #fff;
    padding: 1rem 1.5rem;
    display: flex;
    align-items: baseline;
    gap: 1rem;
  }
  header h1 { font-size: 1.1rem; font-weight: 600; }
  header span { font-size: 0.85rem; opacity: 0.7; }

  .container { padding: 1.5rem; max-width: 960px; margin: 0 auto; }

  .summary {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 1rem;
    margin-bottom: 1.5rem;
  }
  .card {
    background: #fff;
    border-radius: 8px;
    padding: 1rem;
    border-left: 4px solid #1a3a5c;
  }
  .card .label { font-size: 0.75rem; color: #666; text-transform: uppercase; letter-spacing: 0.05em; }
  .card .value { font-size: 1.6rem; font-weight: 700; color: #1a3a5c; margin-top: 0.2rem; }
  .card.highlight { border-left-color: #1a3a5c; }
  .card.highlight .value { color: #1a3a5c; }

  .toolbar { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem; }
  h2 { font-size: 0.9rem; font-weight: 600; color: #444; text-transform: uppercase; letter-spacing: 0.05em; }
  .export { padding: 0.4rem 0.9rem; background: #1a3a5c; color: #fff; text-decoration: none; border-radius: 5px; font-size: 0.8rem; }
  .print-sel-btn { padding: 0.4rem 0.9rem; background: #2a7a2a; color: #fff; border: none; border-radius: 5px; font-size: 0.8rem; font-weight: 600; cursor: pointer; margin-left: auto; }
  .print-sel-btn:disabled { background: #b0b0b0; cursor: default; }
  .pdf-sel-btn { padding: 0.4rem 0.9rem; background: #7a2a2a; color: #fff; border: none; border-radius: 5px; font-size: 0.8rem; font-weight: 600; cursor: pointer; }
  .pdf-sel-btn:disabled { background: #b0b0b0; cursor: default; }

  table { width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px; overflow: hidden; }
  th { background: #1a3a5c; color: #fff; text-align: left; padding: 0.6rem 0.8rem; font-size: 0.8rem; font-weight: 500; }
  td { padding: 0.6rem 0.8rem; font-size: 0.85rem; border-bottom: 1px solid #eee; vertical-align: middle; }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: #f9f9f9; }
  tr.row-cal td { background: #f0f4f8; }
  tr.row-cal:hover td { background: #e6ecf2; }

  td.ac { font-weight: 700; color: #1a3a5c; }
  td.calib { font-weight: 600; color: #1a3a5c; }

  .badge {
    display: inline-block;
    padding: 0.2rem 0.5rem;
    border-radius: 4px;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  .badge-result { background: #1a3a5c; color: #fff; }
  .badge-cal { background: #1a3a5c; color: #fff; }

  .none { color: #999; font-style: italic; text-align: center; padding: 2rem; }
  .refresh { font-size: 0.75rem; color: #999; margin-top: 1rem; }

  .storage-bar-wrap { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 0.75rem 1rem; margin-bottom: 0.75rem; display: flex; align-items: center; gap: 0.75rem; flex-wrap: wrap; }
  .storage-label { font-size: 0.8rem; color: #555; white-space: nowrap; }
  .storage-track { flex: 1; min-width: 120px; height: 8px; background: #e8e8e8; border-radius: 4px; overflow: hidden; }
  .storage-fill { height: 100%; border-radius: 4px; background: #2a7a2a; transition: width 0.3s; }
  .storage-fill.warn { background: #e07b00; }
  .storage-fill.danger { background: #c0392b; }
  .clear-btn { padding: 0.3rem 0.75rem; border: 1.5px solid #c0392b; border-radius: 5px; background: #fff; color: #c0392b; font-size: 0.78rem; font-weight: 600; cursor: pointer; white-space: nowrap; }
  .clear-btn:hover { background: #c0392b; color: #fff; }

  .alert-banner { background: #c0392b; color: #fff; border-radius: 8px; padding: 0.85rem 1.1rem; margin-bottom: 1rem; font-size: 0.88rem; font-weight: 600; display: flex; align-items: center; gap: 0.75rem; }
  .alert-banner a { color: #ffd5cc; text-decoration: underline; cursor: pointer; }

  .print-toggle { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.75rem; background: #fff; padding: 0.75rem 1rem; border-radius: 8px; border: 1px solid #ddd; }
  .print-toggle span { font-size: 0.85rem; color: #333; }
  .toggle-btn { padding: 0.35rem 0.9rem; border: none; border-radius: 5px; font-size: 0.8rem; font-weight: 600; cursor: pointer; }
  .toggle-on  { background: #2a7a2a; color: #fff; }
  .toggle-off { background: #b0b0b0; color: #fff; }

  .printer-panel { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 0.75rem 1rem; margin-bottom: 1.25rem; }
  .printer-panel .row { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
  .printer-panel .current { font-size: 0.85rem; color: #333; }
  .printer-panel .current strong { color: #1a3a5c; }
  .scan-btn { padding: 0.35rem 0.9rem; border: none; border-radius: 5px; font-size: 0.8rem; font-weight: 600; cursor: pointer; background: #1a3a5c; color: #fff; }
  .scan-btn:disabled { background: #b0b0b0; cursor: default; }
  .scan-results { margin-top: 0.6rem; font-size: 0.82rem; color: #555; }
  .found-btn { margin: 0.2rem 0.3rem 0 0; padding: 0.25rem 0.7rem; border: 1.5px solid #1a3a5c; border-radius: 5px; background: #fff; color: #1a3a5c; font-size: 0.8rem; font-weight: 600; cursor: pointer; }
  .found-btn:hover { background: #1a3a5c; color: #fff; }

  .print-row-btn { margin-top: 0.25rem; display: inline-block; padding: 0.15rem 0.5rem; border: 1.5px solid #1a3a5c; border-radius: 4px; background: #fff; color: #1a3a5c; font-size: 0.7rem; font-weight: 600; cursor: pointer; }
  .print-row-btn:hover { background: #1a3a5c; color: #fff; }
  .print-row-btn:disabled { border-color: #ccc; color: #ccc; cursor: default; background: #fff; }
</style>
</head>
<body>
<header>
  <h1>Troxler <span id="h-model">3241-C</span> &mdash; Asphalt Content Gauge</h1>
  <span id="h-company"></span>
  <span id="h-serial" style="margin-left:0.5rem;opacity:0.6;font-size:0.8rem;"></span>
  <a href="/settings" style="margin-left:auto;color:#9ab8d8;font-size:0.8rem;text-decoration:none;">Settings</a>
</header>
<div class="container">
  <div id="d-alert"></div>
  <div id="d-summary"></div>
  <div id="d-storage"></div>
  <div id="d-printer"></div>
  <div id="d-toggle"></div>
  <div class="toolbar">
    <h2>Activity log</h2>
    <button class="print-sel-btn" id="print-sel-btn" disabled onclick="printSelected()">Print Selected</button>
    <button class="pdf-sel-btn" id="pdf-sel-btn" disabled onclick="exportPDF()">Save as PDF</button>
    <a class="export" href="/api/export">Download CSV</a>
  </div>
  <div id="d-table"></div>
  <p class="refresh">Auto-refreshes every 30 seconds.</p>
</div>
<script>
function loadAll() {
  fetch('/api/dash/main').then(function(r){return r.json();}).then(function(d){
    document.getElementById('h-model').textContent=d.model;
    document.getElementById('h-company').textContent=d.company;
    document.getElementById('h-serial').textContent=d.serial;
    document.getElementById('d-alert').innerHTML=d.alert;
    document.getElementById('d-summary').innerHTML=d.summary;
    document.getElementById('d-storage').innerHTML=d.storage;
    document.getElementById('d-printer').innerHTML=d.printer;
    document.getElementById('d-toggle').innerHTML=d.toggle;
    return fetch('/api/dash/table');
  }).then(function(r){return r.text();}).then(function(html){
    document.getElementById('d-table').innerHTML=html;
  });
}
loadAll();
setInterval(loadAll, 30000);

function updatePrintBtn(){
  var n=document.querySelectorAll('.row-select:checked').length;
  var btn=document.getElementById('print-sel-btn');
  var pdf=document.getElementById('pdf-sel-btn');
  btn.disabled=n===0; pdf.disabled=n===0;
  btn.textContent=n>0?'Print Selected ('+n+')':'Print Selected';
  pdf.textContent=n>0?'Save as PDF ('+n+')':'Save as PDF';
}
function exportPDF(){
  var ids=Array.from(document.querySelectorAll('.row-select:checked'))
    .map(function(cb){return cb.dataset.id;}).join(',');
  if(!ids) return;
  window.open('/api/export/selected?ids='+ids,'_blank');
}
function printSelected(){
  var ids=Array.from(document.querySelectorAll('.row-select:checked'))
    .map(function(cb){return parseInt(cb.dataset.id);});
  if(!ids.length) return;
  if(!confirm('Send '+ids.length+' reading(s) to the network printer?')) return;
  fetch('/api/print/selected',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:ids})})
    .then(function(r){return r.json();}).then(function(d){
      if(d.status==='ok') alert('Sent '+d.printed+' reading(s) to printer.');
      else alert('Print failed: '+(d.error||'unknown error'));
    });
}
function printBlock(id){
  if(!confirm("Send this reading to the network printer?")) return;
  fetch("/api/print?id="+id).then(function(r){return r.json();}).then(function(d){
    if(d.status==="ok") alert("Sent to printer.");
    else alert("Print failed: "+(d.error||"unknown error"));
  });
}
function clearLog(){
  if(!confirm("Clear all stored readings from flash?\\nThis cannot be undone.")) return;
  fetch("/api/log/clear",{method:"POST"}).then(function(){loadAll();});
}
var _poll;
function startScan(){
  var btn=document.getElementById("scan-btn");
  btn.disabled=true;
  document.getElementById("scan-status").textContent="Scanning… (this takes ~30 seconds)";
  document.getElementById("scan-results").innerHTML="";
  fetch("/api/printer/scan");
  _poll=setInterval(pollResults,2000);
}
function pollResults(){
  fetch("/api/printer/results").then(function(r){return r.json();}).then(function(d){
    var el=document.getElementById("scan-results");
    var st=document.getElementById("scan-status");
    if(d.found.length===0&&d.status!=="done"){
      st.textContent="Scanning… ("+d.scanned+" of 254 checked)";
    } else if(d.found.length>0){
      var html=d.found.map(function(ip){
        return "<button class='found-btn' onclick='setIP(this.textContent)'>"+ip+"</button>";
      }).join("");
      st.textContent=d.status==="done"?"Scan complete — "+d.found.length+" printer(s) found.":"Found so far:";
      el.innerHTML=html;
    } else if(d.status==="done"){
      st.textContent="Scan complete — no printers found on port 9100.";
    }
    if(d.status==="done"||d.status==="idle"){
      clearInterval(_poll);
      document.getElementById("scan-btn").disabled=false;
    }
  });
}
function setIP(ip){
  fetch("/api/printer/set?ip="+ip).then(function(){
    document.getElementById("printer-ip").textContent=ip;
    document.getElementById("scan-status").textContent="Printer set to "+ip;
  });
}
</script>
</body>
</html>
"""


def _render_summary(latest):
    if not latest:
        return ""
    ac = latest.get("pct_asphalt", "--")
    calib = latest.get("calibration_number", "--")
    project = latest.get("project_number", "--")
    sample = latest.get("sample_number", "--")
    time_ = latest.get("gauge_time", "") or latest.get("time", "")
    date_ = latest.get("gauge_date", "") or latest.get("date", "")
    ts = (time_ + " " + date_).strip()
    return (
        '<div class="summary">'
        f'<div class="card highlight"><div class="label">Latest %Asphalt</div><div class="value">{ac}%</div></div>'
        f'<div class="card"><div class="label">Calib #</div><div class="value" style="font-size:1.1rem;padding-top:0.4rem">{calib}</div></div>'
        f'<div class="card"><div class="label">Project #</div><div class="value" style="font-size:1.1rem;padding-top:0.4rem">{project}</div></div>'
        f'<div class="card"><div class="label">Sample #</div><div class="value">{sample}</div></div>'
        f'<div class="card"><div class="label">Time</div><div class="value" style="font-size:1rem;padding-top:0.4rem">{ts}</div></div>'
        '</div>'
    )


def _render_table(all_sessions, available_ids=None):
    if not all_sessions:
        return '<p class="none">No activity yet &mdash; trigger a test or calibration print on the gauge.</p>'

    rows = ""
    for s in all_sessions:
        stype = s.get("type", "")
        date = s.get("gauge_date", "") or s.get("date", "") or s.get("print_date", "")
        time_ = s.get("gauge_time", "") or s.get("time", "")
        logged = s.get("logged_date", "")
        if logged:
            logged = logged + " " + s.get("logged_time", "") + " UTC"
        calib = s.get("calibration_number", "")

        bid_raw = s.get("block_id", "")
        try:
            bid = int(bid_raw)
            has_raw = available_ids is not None and bid in available_ids
        except (ValueError, TypeError):
            bid = None
            has_raw = False

        if has_raw:
            print_btn = f'<br><button class="print-row-btn" onclick="printBlock({bid})">Reprint</button>'
        elif bid is not None:
            print_btn = '<br><button class="print-row-btn" disabled title="Raw data no longer stored">Reprint</button>'
        else:
            print_btn = ""

        if stype == "result":
            badge = '<span class="badge badge-result">Result</span>'
            row_class = "row-result"
            detail = (
                f'Project: {s.get("project_number","")} &nbsp;|&nbsp; '
                f'Sample: {s.get("sample_number","")}'
            )
            count_time = s.get("count_time", "")
            counts = s.get("counts", "")
            ac = f'<td class="ac">{s.get("pct_asphalt","")}</td>'
            if has_raw:
                chk = f'<input type="checkbox" class="row-select" data-id="{bid}" onchange="updatePrintBtn()">'
            elif bid is not None:
                chk = '<input type="checkbox" disabled title="Raw data no longer stored">'
            else:
                chk = ""
        else:
            badge = '<span class="badge badge-cal">Calibration</span>'
            row_class = "row-cal"
            detail = f'Mix ID: {s.get("mix_id","")} &nbsp;|&nbsp; Shift: {s.get("shift","")}'
            count_time = s.get("count_time", "")
            counts = ""
            ac = "<td>&mdash;</td>"
            chk = ""

        gauge_ts = f"{date} {time_}".strip()
        logged_line = f'<br><span style="font-size:0.72rem;color:#999">{logged}</span>' if logged else ""
        rows += (
            f'<tr class="{row_class}">'
            f'<td style="width:1.5rem;text-align:center">{chk}</td>'
            f"<td>{badge}{print_btn}</td>"
            f"<td>{gauge_ts}{logged_line}</td>"
            f'<td class="calib">{calib}</td>'
            f"<td>{detail}</td>"
            f"<td>{count_time}</td>"
            f"<td>{counts}</td>"
            f"{ac}"
            "</tr>"
        )

    return (
        "<table>"
        "<thead><tr>"
        '<th style="width:1.5rem"><input type="checkbox" id="select-all" title="Select all results" '
        'onchange="document.querySelectorAll(\'.row-select:not(:disabled)\').forEach(function(c){c.checked=this.checked;},this);updatePrintBtn()"></th>'
        "<th>Type</th><th>Gauge Date / Time</th>"
        "<th>Calib #</th><th>Details</th><th>Count Time</th><th>Counts</th><th>%Asphalt</th>"
        "</tr></thead>"
        f"<tbody>{rows}</tbody>"
        "</table>"
    )


def _render_alert_banner():
    m = _main
    if not m.log_full:
        return ""
    return (
        '<div class="alert-banner">'
        '&#9888; Storage is full &mdash; readings are no longer being saved to flash.'
        ' The device is still capturing data this session, but it will be lost on the next power cycle.'
        ' <a onclick="clearLog()">Clear log now</a> to restore logging.'
        '</div>'
    )


def _render_storage_bar():
    used, total, pct = _storage_stats()
    if total == 0:
        return ""
    fill_class = "storage-fill"
    if pct >= 90:
        fill_class += " danger"
    elif pct >= 70:
        fill_class += " warn"
    warning = ""
    if pct >= 90:
        warning = ' &nbsp;<strong style="color:#c0392b;font-size:0.78rem;">Storage almost full — clear log soon</strong>'
    elif pct >= 70:
        warning = ' &nbsp;<span style="color:#e07b00;font-size:0.78rem;">Storage filling up</span>'
    return (
        '<div class="storage-bar-wrap">'
        f'<span class="storage-label">Storage: {used} KB / {total} KB ({pct}%)</span>'
        f'<div class="storage-track"><div class="{fill_class}" style="width:{pct}%"></div></div>'
        f'{warning}'
        '<button class="clear-btn" onclick="clearLog()">Clear log</button>'
        '</div>'
    )


def _render_printer_panel(current_ip):
    return (
        '<div class="printer-panel">'
        '<div class="row">'
        f'<span class="current">Printer: <strong id="printer-ip">{current_ip}</strong></span>'
        '<button class="scan-btn" id="scan-btn" onclick="startScan()">Scan for printers</button>'
        '<span id="scan-status" style="font-size:0.8rem;color:#888;"></span>'
        '</div>'
        '<div class="scan-results" id="scan-results"></div>'
        '</div>'
    )


def _render_print_toggle(enabled):
    btn_class = "toggle-on" if enabled else "toggle-off"
    action = "/api/autoprint/off" if enabled else "/api/autoprint/on"
    action_label = "Turn off" if enabled else "Turn on"
    label = "Auto-print: ON" if enabled else "Auto-print: OFF"
    fwd = "be sent to the network printer" if enabled else "not be forwarded to the printer"
    return (
        f'<div class="print-toggle">'
        f'<button class="toggle-btn {btn_class}" '
        f"onclick=\"fetch('{action}').then(function(){{loadAll();}})\">  "
        f'{action_label}</button>'
        f'<span>{label} &mdash; gauge output will {fwd}</span>'
        f'</div>'
    )


@app.route("/")
async def dashboard(request):
    return Response(DASHBOARD_HTML, headers={"Content-Type": "text/html"})


# ---------------------------------------------------------------------------
# Dashboard fragment API — each endpoint returns a small HTML snippet
# ---------------------------------------------------------------------------

@app.route("/api/dash/header")
async def dash_header(request):
    m = _main
    gauge_serial = m.config.get("gauge_serial", "").strip()
    serial = ("Gauge S/N: " + gauge_serial) if gauge_serial else ""
    data = json.dumps({
        "model": m.config.get("gauge_model", "3241-C"),
        "company": m.config.get("company", ""),
        "serial": serial,
    })
    return Response(data, headers={"Content-Type": "application/json"})


@app.route("/api/dash/alert")
async def dash_alert(request):
    return Response(_render_alert_banner(), headers={"Content-Type": "text/html"})


@app.route("/api/dash/summary")
async def dash_summary(request):
    return Response(_render_summary(_latest_result()) or "", headers={"Content-Type": "text/html"})


@app.route("/api/dash/storage")
async def dash_storage(request):
    return Response(_render_storage_bar(), headers={"Content-Type": "text/html"})


@app.route("/api/dash/printer")
async def dash_printer(request):
    m = _main
    return Response(
        _render_printer_panel(m.config.get("printer_ip", "not set")),
        headers={"Content-Type": "text/html"},
    )


@app.route("/api/dash/toggle")
async def dash_toggle(request):
    m = _main
    return Response(_render_print_toggle(m.auto_print), headers={"Content-Type": "text/html"})


@app.route("/api/dash/main")
async def dash_main(request):
    import gc
    m = _main
    gauge_serial = m.config.get("gauge_serial", "").strip()
    serial = ("Gauge S/N: " + gauge_serial) if gauge_serial else ""
    parts = []
    parts.append('"model":' + json.dumps(m.config.get("gauge_model", "3241-C")))
    parts.append('"company":' + json.dumps(m.config.get("company", "")))
    parts.append('"serial":' + json.dumps(serial))
    gc.collect()
    parts.append('"alert":' + json.dumps(_render_alert_banner()))
    gc.collect()
    parts.append('"summary":' + json.dumps(_render_summary(_latest_result()) or ""))
    gc.collect()
    parts.append('"storage":' + json.dumps(_render_storage_bar()))
    gc.collect()
    parts.append('"printer":' + json.dumps(_render_printer_panel(m.config.get("printer_ip", "not set"))))
    gc.collect()
    parts.append('"toggle":' + json.dumps(_render_print_toggle(m.auto_print)))
    gc.collect()
    return Response("{" + ",".join(parts) + "}", headers={"Content-Type": "application/json"})


@app.route("/api/dash/table")
async def dash_table(request):
    import gc
    m = _main
    sessions = _all_sessions()[:20]  # most recent 20 to keep response small
    available_ids = {b["id"] for b in m._raw_blocks}
    html = _render_table(sessions, available_ids)
    gc.collect()
    return Response(html, headers={"Content-Type": "text/html"})


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

SETTINGS_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Settings &mdash; Troxler 3241-C</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: sans-serif; background: #f4f4f4; color: #1a1a1a; }}
  header {{ background: #1a3a5c; color: #fff; padding: 1rem 1.5rem; display: flex; align-items: baseline; gap: 1rem; }}
  header h1 {{ font-size: 1.1rem; font-weight: 600; }}
  header a {{ color: #9ab8d8; font-size: 0.85rem; text-decoration: none; }}
  .container {{ padding: 1.5rem; max-width: 560px; margin: 0 auto; }}
  .card {{ background: #fff; border-radius: 8px; padding: 1.25rem; margin-bottom: 1.25rem; border: 1px solid #ddd; }}
  h2 {{ font-size: 0.85rem; font-weight: 600; color: #1a3a5c; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 1rem; }}
  label {{ display: block; font-size: 0.8rem; color: #555; margin-bottom: 0.25rem; margin-top: 0.75rem; }}
  label:first-of-type {{ margin-top: 0; }}
  input {{ width: 100%; padding: 0.45rem 0.6rem; border: 1px solid #ccc; border-radius: 5px; font-size: 0.9rem; }}
  .hint {{ font-size: 0.75rem; color: #888; margin-top: 0.2rem; }}
  .save-btn {{ margin-top: 1rem; padding: 0.5rem 1.2rem; background: #1a3a5c; color: #fff; border: none; border-radius: 5px; font-size: 0.85rem; font-weight: 600; cursor: pointer; }}
  .msg {{ margin-top: 0.6rem; font-size: 0.82rem; color: #2a7a2a; display: none; }}
</style>
</head>
<body>
<header>
  <h1>Settings</h1>
  <a href="/">&#8592; Back to dashboard</a>
</header>
<div class="container">

  <div class="card">
    <h2>Company</h2>
    <label>Company name</label>
    <input id="company" value="{{company}}">
    <p class="hint">Displayed in the dashboard header.</p>
    <button class="save-btn" onclick="saveSingle('company','company-msg')">Save</button>
    <p class="msg" id="company-msg">Saved.</p>
  </div>

  <div class="card">
    <h2>Gauge</h2>
    <label>Gauge model</label>
    <input id="gauge_model" value="{{gauge_model}}">
    <button class="save-btn" onclick="saveSingle('gauge_model','gauge-model-msg')">Save</button>
    <p class="msg" id="gauge-model-msg">Saved.</p>
    <label style="margin-top:1rem">Gauge serial number</label>
    <input id="gauge_serial" value="{{gauge_serial}}">
    <p class="hint">Found on the label on the back of the gauge.</p>
    <button class="save-btn" onclick="saveSingle('gauge_serial','gauge-msg')">Save</button>
    <p class="msg" id="gauge-msg">Saved.</p>
  </div>

  <div class="card">
    <h2>Network identity</h2>
    <label>Hostname</label>
    <input id="hostname" value="{hostname}">
    <p class="hint">Accessible at http://&lt;hostname&gt;.local &mdash; use a unique name per unit (e.g. troxler-lab1)</p>
    <label>Static IP <span style="font-weight:400;color:#aaa">(leave blank for DHCP)</span></label>
    <input id="static_ip" value="{static_ip}" placeholder="e.g. 192.168.1.100">
    <label>Subnet mask</label>
    <input id="static_subnet" value="{static_subnet}">
    <label>Gateway</label>
    <input id="static_gateway" value="{static_gateway}" placeholder="e.g. 192.168.1.1">
    <label>DNS</label>
    <input id="static_dns" value="{static_dns}">
    <button class="save-btn" onclick="saveNetwork()">Save &amp; reboot</button>
    <p class="msg" id="net-msg">Saved &mdash; rebooting now. Reconnect at the new address.</p>
  </div>

  <div class="card">
    <h2>WiFi</h2>
    <label>SSID</label>
    <input id="wifi_ssid" value="{wifi_ssid}">
    <label>Password</label>
    <input id="wifi_password" type="password" value="{wifi_password}">
    <button class="save-btn" onclick="saveWifi()">Save &amp; reboot</button>
    <p class="msg" id="wifi-msg">Saved &mdash; rebooting now.</p>
  </div>

  <div class="card">
    <h2>Printer</h2>
    <label>Printer IP address</label>
    <input id="printer_ip" value="{printer_ip}" placeholder="e.g. 192.168.1.50">
    <label>Printer port</label>
    <input id="printer_port" value="{printer_port}" placeholder="9100">
    <p class="hint">Set manually or use the printer scan on the dashboard.</p>
    <button class="save-btn" onclick="savePrinter()">Save</button>
    <p class="msg" id="printer-msg">Saved.</p>
  </div>

</div>
<script>
function saveSingle(field, msgId){{
  var data={{}};
  data[field]=document.getElementById(field).value;
  fetch("/api/settings",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify(data)}})
    .then(function(){{ document.getElementById(msgId).style.display="block"; }});
}}
function saveNetwork(){{
  var data={{
    hostname: document.getElementById("hostname").value,
    static_ip: document.getElementById("static_ip").value,
    static_subnet: document.getElementById("static_subnet").value,
    static_gateway: document.getElementById("static_gateway").value,
    static_dns: document.getElementById("static_dns").value,
  }};
  fetch("/api/settings",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify(data)}})
    .then(function(){{ document.getElementById("net-msg").style.display="block"; }});
}}
function saveWifi(){{
  var data={{
    wifi_ssid: document.getElementById("wifi_ssid").value,
    wifi_password: document.getElementById("wifi_password").value,
  }};
  fetch("/api/settings",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify(data)}})
    .then(function(){{ document.getElementById("wifi-msg").style.display="block"; }});
}}
function savePrinter(){{
  var data={{
    printer_ip: document.getElementById("printer_ip").value,
    printer_port: document.getElementById("printer_port").value,
  }};
  fetch("/api/settings",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify(data)}})
    .then(function(){{ document.getElementById("printer-msg").style.display="block"; }});
}}
</script>
</body>
</html>
"""


@app.route("/settings")
async def settings_page(request):
    m = _main
    c = m.config
    html = SETTINGS_HTML.format(
        company=c.get("company", ""),
        gauge_model=c.get("gauge_model", "3241-C"),
        gauge_serial=c.get("gauge_serial", ""),
        hostname=c.get("hostname", "troxler"),
        static_ip=c.get("static_ip", ""),
        static_subnet=c.get("static_subnet", "255.255.255.0"),
        static_gateway=c.get("static_gateway", ""),
        static_dns=c.get("static_dns", "8.8.8.8"),
        wifi_ssid=c.get("wifi_ssid", ""),
        wifi_password=c.get("wifi_password", ""),
        printer_ip=c.get("printer_ip", ""),
        printer_port=c.get("printer_port", 9100),
    )
    return Response(html, headers={"Content-Type": "text/html"})


NO_REBOOT_KEYS = {"gauge_serial", "company", "gauge_model", "printer_ip", "printer_port"}

@app.route("/api/settings", methods=["POST"])
async def save_settings(request):
    m = _main
    updates = request.json or {}
    needs_reboot = False
    for key, val in updates.items():
        if key in m.config or key in NO_REBOOT_KEYS:
            m.config[key] = val
            if key not in NO_REBOOT_KEYS:
                needs_reboot = True
    try:
        with open("config.json", "w") as f:
            json.dump(m.config, f)
    except OSError as e:
        return Response('{"error":"' + str(e) + '"}',
                        headers={"Content-Type": "application/json"})
    if needs_reboot:
        asyncio.create_task(_reboot_soon())
    return Response('{"status":"ok","reboot":' + ("true" if needs_reboot else "false") + '}',
                    headers={"Content-Type": "application/json"})


async def _reboot_soon():
    await asyncio.sleep(1)
    import machine
    machine.reset()


@app.route("/api/printer/scan")
async def printer_scan(request):
    import printer_scan as ps
    ps.start_scan()
    return Response('{"status":"started"}', headers={"Content-Type": "application/json"})


@app.route("/api/printer/results")
async def printer_results(request):
    import printer_scan as ps
    data = json.dumps({
        "status": ps.scan_status,
        "found": [r["ip"] for r in ps.scan_results],
        "scanned": len(ps.scan_results),
    })
    return Response(data, headers={"Content-Type": "application/json"})


@app.route("/api/printer/set")
async def printer_set(request):
    m = _main
    ip = request.args.get("ip", "")
    if ip:
        m.config["printer_ip"] = ip
        try:
            with open("config.json", "w") as f:
                json.dump(m.config, f)
        except OSError:
            pass
    return Response('{"status":"ok"}', headers={"Content-Type": "application/json"})


@app.route("/api/autoprint/on")
async def autoprint_on(request):
    m = _main
    m.set_auto_print(True)
    return Response("ok", headers={"Content-Type": "text/plain"})


@app.route("/api/autoprint/off")
async def autoprint_off(request):
    m = _main
    m.set_auto_print(False)
    return Response("ok", headers={"Content-Type": "text/plain"})


@app.route("/api/sessions")
async def api_sessions(request):
    return Response(
        json.dumps(_all_sessions()),
        headers={"Content-Type": "application/json"},
    )


@app.route("/api/latest")
async def api_latest(request):
    data = _latest_result() or {}
    return Response(
        json.dumps(data),
        headers={"Content-Type": "application/json"},
    )


@app.route("/api/print")
async def api_print(request):
    m = _main
    try:
        bid = int(request.args.get("id", ""))
    except (ValueError, TypeError):
        return Response('{"error":"invalid id"}', headers={"Content-Type": "application/json"})
    raw = m.get_raw_block(bid)
    if raw is None:
        return Response('{"error":"not available"}', headers={"Content-Type": "application/json"})
    m.forward_to_printer(raw)
    return Response('{"status":"ok"}', headers={"Content-Type": "application/json"})


EXPORT_HTML = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>Readings Export</title>
<style>
  body {{ font-family: monospace; font-size: 11pt; margin: 0.5in; color: #000; }}
  .block {{ white-space: pre; page-break-inside: avoid; }}
  .block + .block {{ margin-top: 1.5em; }}
  @media print {{
    body {{ margin: 0.25in; }}
  }}
</style>
</head>
<body>
{blocks}
</body>
</html>
"""


@app.route("/api/export/selected")
async def api_export_selected(request):
    m = _main
    ids_raw = request.args.get("ids", "")
    try:
        ids = [int(x) for x in ids_raw.split(",") if x.strip()]
    except ValueError:
        ids = []
    blocks_html = ""
    for bid in ids:
        raw = m.get_raw_block(bid)
        if raw:
            text = raw.decode("ascii", "replace").replace("\r\n", "\n").replace("\r", "\n").strip()
            blocks_html += f'<div class="block">{text}</div>\n'
    if not blocks_html:
        return Response("<html><body>No raw data available for selected readings.</body></html>",
                        headers={"Content-Type": "text/html"})
    html = EXPORT_HTML.format(blocks=blocks_html)
    return Response(html, headers={"Content-Type": "text/html"})


@app.route("/api/print/selected", methods=["POST"])
async def api_print_selected(request):
    m = _main
    ids = (request.json or {}).get("ids", [])
    if not ids:
        return Response('{"error":"no ids provided"}', headers={"Content-Type": "application/json"})
    combined = b""
    missing = []
    for bid in ids:
        raw = m.get_raw_block(int(bid))
        if raw:
            combined += raw
        else:
            missing.append(bid)
    if not combined:
        return Response('{"error":"no raw data available for selected readings"}',
                        headers={"Content-Type": "application/json"})
    m.forward_to_printer(combined)
    result = {"status": "ok", "printed": len(ids) - len(missing)}
    if missing:
        result["missing"] = missing
    return Response(json.dumps(result), headers={"Content-Type": "application/json"})


@app.route("/api/log/clear", methods=["POST"])
async def api_log_clear(request):
    m = _main
    import uos
    _sessions.clear()
    m.log_full = False
    m._raw_blocks.clear()
    m._next_block_id = 0
    try:
        uos.remove(m.LOG_FILE)
    except OSError:
        pass
    try:
        uos.remove(m.RAW_BLOCKS_FILE)
    except OSError:
        pass
    return Response('{"status":"ok"}', headers={"Content-Type": "application/json"})


@app.route("/api/export")
async def api_export(request):
    m = _main
    try:
        with open(m.LOG_FILE, "r") as f:
            csv_data = f.read()
    except OSError:
        csv_data = ",".join(m.CSV_FIELDS) + "\n"
    return Response(
        csv_data,
        headers={
            "Content-Type": "text/csv",
            "Content-Disposition": "attachment; filename=readings.csv",
        },
    )
