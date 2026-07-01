"""
Laptop test harness for the Troxler dashboard.
Runs with plain Python 3 — no extra packages required.

    python test_dashboard.py

Then open http://localhost:8080 in your browser.
All API endpoints respond with realistic fake data so you can
click through the full UI without a Pico W connected.
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

# ---------------------------------------------------------------------------
# Fake state (mirrors the globals in main.py / web.py)
# ---------------------------------------------------------------------------

AUTO_PRINT = True
LOG_FULL = False
PRINTER_IP = "192.168.1.50"
SCAN_STATUS = "idle"   # "scanning" | "done" | "idle"
SCAN_FOUND = []

FAKE_SESSIONS = [
    {
        "type": "result", "block_id": 5,
        "gauge_date": "07/01/26", "gauge_time": "14:32:10",
        "logged_date": "07/01/26", "logged_time": "19:32:15",
        "serial_number": "1132", "calibration_number": "50568/1",
        "project_number": "195110", "sample_number": "7",
        "counts": "18542", "pct_asphalt": "5.8",
        "weight": "1204.3", "background": "312", "count_time": "60",
    },
    {
        "type": "result", "block_id": 4,
        "gauge_date": "07/01/26", "gauge_time": "13:55:44",
        "logged_date": "07/01/26", "logged_time": "18:55:49",
        "serial_number": "1132", "calibration_number": "50568/1",
        "project_number": "195110", "sample_number": "6",
        "counts": "18489", "pct_asphalt": "5.6",
        "weight": "1198.7", "background": "312", "count_time": "60",
    },
    {
        "type": "calibration", "block_id": 3,
        "gauge_date": "07/01/26", "gauge_time": "13:40:00",
        "logged_date": "07/01/26", "logged_time": "18:40:05",
        "serial_number": "1132", "calibration_number": "50568/1",
        "mix_id": "64220", "num_samples": "6",
        "shift": "0.00", "calibration_date": "03/15/26",
        "background_count": "312", "offset": "0.00",
        "count_time": "60", "weight": "",
    },
    # These three are older than 50 readings — raw not available
    {
        "type": "result", "block_id": 2,
        "gauge_date": "06/30/26", "gauge_time": "10:12:55",
        "logged_date": "06/30/26", "logged_time": "15:13:01",
        "serial_number": "1132", "calibration_number": "50568",
        "project_number": "101440", "sample_number": "3",
        "counts": "17901", "pct_asphalt": "5.4",
        "weight": "1187.2", "background": "312", "count_time": "60",
    },
    {
        "type": "result", "block_id": 1,
        "gauge_date": "06/30/26", "gauge_time": "09:48:22",
        "logged_date": "06/30/26", "logged_time": "14:48:28",
        "serial_number": "1132", "calibration_number": "50568",
        "project_number": "101440", "sample_number": "2",
        "counts": "17834", "pct_asphalt": "5.3",
        "weight": "1183.1", "background": "312", "count_time": "60",
    },
    {
        "type": "result", "block_id": 0,
        "gauge_date": "06/30/26", "gauge_time": "09:22:08",
        "logged_date": "06/30/26", "logged_time": "14:22:14",
        "serial_number": "1132", "calibration_number": "50568",
        "project_number": "101440", "sample_number": "1",
        "counts": "17910", "pct_asphalt": "5.5",
        "weight": "1190.0", "background": "312", "count_time": "60",
    },
]

# Simulate only the 3 most recent raw blocks being available
FAKE_AVAILABLE_IDS = {3, 4, 5}

# Fake storage: ~68% used — change to 91 to preview the danger state
COMPANY = "Mar-Zane Inc."
GAUGE_MODEL = "3241-C"
FAKE_STORAGE_PCT = 68
FAKE_USED_KB = 870
FAKE_TOTAL_KB = 1280

# ---------------------------------------------------------------------------
# Render helpers (copied from web.py, stdlib-only)
# ---------------------------------------------------------------------------

DASHBOARD_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30">
<title>Troxler 3241-C</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: sans-serif; background: #f4f4f4; color: #1a1a1a; }}

  header {{
    background: #1a3a5c;
    color: #fff;
    padding: 1rem 1.5rem;
    display: flex;
    align-items: baseline;
    gap: 1rem;
  }}
  header h1 {{ font-size: 1.1rem; font-weight: 600; }}
  header span {{ font-size: 0.85rem; opacity: 0.7; }}

  .container {{ padding: 1.5rem; max-width: 960px; margin: 0 auto; }}

  .summary {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 1rem;
    margin-bottom: 1.5rem;
  }}
  .card {{
    background: #fff;
    border-radius: 8px;
    padding: 1rem;
    border-left: 4px solid #1a3a5c;
  }}
  .card .label {{ font-size: 0.75rem; color: #666; text-transform: uppercase; letter-spacing: 0.05em; }}
  .card .value {{ font-size: 1.6rem; font-weight: 700; color: #1a3a5c; margin-top: 0.2rem; }}
  .card.highlight {{ border-left-color: #e07b00; }}
  .card.highlight .value {{ color: #e07b00; }}

  .toolbar {{ display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem; }}
  h2 {{ font-size: 0.9rem; font-weight: 600; color: #444; text-transform: uppercase; letter-spacing: 0.05em; }}
  .export {{ padding: 0.4rem 0.9rem; background: #1a3a5c; color: #fff; text-decoration: none; border-radius: 5px; font-size: 0.8rem; }}
  .print-sel-btn {{ padding: 0.4rem 0.9rem; background: #2a7a2a; color: #fff; border: none; border-radius: 5px; font-size: 0.8rem; font-weight: 600; cursor: pointer; margin-left: auto; }}
  .print-sel-btn:disabled {{ background: #b0b0b0; cursor: default; }}
  .pdf-sel-btn {{ padding: 0.4rem 0.9rem; background: #7a2a2a; color: #fff; border: none; border-radius: 5px; font-size: 0.8rem; font-weight: 600; cursor: pointer; }}
  .pdf-sel-btn:disabled {{ background: #b0b0b0; cursor: default; }}

  table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px; overflow: hidden; }}
  th {{ background: #1a3a5c; color: #fff; text-align: left; padding: 0.6rem 0.8rem; font-size: 0.8rem; font-weight: 500; }}
  td {{ padding: 0.6rem 0.8rem; font-size: 0.85rem; border-bottom: 1px solid #eee; vertical-align: middle; }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: #f9f9f9; }}
  tr.row-cal td {{ background: #f0f4f8; }}
  tr.row-cal:hover td {{ background: #e6ecf2; }}

  td.ac {{ font-weight: 700; color: #e07b00; }}
  td.calib {{ font-weight: 600; color: #1a3a5c; }}

  .badge {{
    display: inline-block;
    padding: 0.2rem 0.5rem;
    border-radius: 4px;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }}
  .badge-result {{ background: #e07b00; color: #fff; }}
  .badge-cal {{ background: #1a3a5c; color: #fff; }}

  .none {{ color: #999; font-style: italic; text-align: center; padding: 2rem; }}
  .refresh {{ font-size: 0.75rem; color: #999; margin-top: 1rem; }}

  .alert-banner {{ background: #c0392b; color: #fff; border-radius: 8px; padding: 0.85rem 1.1rem; margin-bottom: 1rem; font-size: 0.88rem; font-weight: 600; display: flex; align-items: center; gap: 0.75rem; }}
  .alert-banner a {{ color: #ffd5cc; text-decoration: underline; cursor: pointer; }}

  .storage-bar-wrap {{ background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 0.75rem 1rem; margin-bottom: 0.75rem; display: flex; align-items: center; gap: 0.75rem; flex-wrap: wrap; }}
  .storage-label {{ font-size: 0.8rem; color: #555; white-space: nowrap; }}
  .storage-track {{ flex: 1; min-width: 120px; height: 8px; background: #e8e8e8; border-radius: 4px; overflow: hidden; }}
  .storage-fill {{ height: 100%; border-radius: 4px; background: #2a7a2a; transition: width 0.3s; }}
  .storage-fill.warn {{ background: #e07b00; }}
  .storage-fill.danger {{ background: #c0392b; }}
  .clear-btn {{ padding: 0.3rem 0.75rem; border: 1.5px solid #c0392b; border-radius: 5px; background: #fff; color: #c0392b; font-size: 0.78rem; font-weight: 600; cursor: pointer; white-space: nowrap; }}
  .clear-btn:hover {{ background: #c0392b; color: #fff; }}

  .print-toggle {{ display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.75rem; background: #fff; padding: 0.75rem 1rem; border-radius: 8px; border: 1px solid #ddd; }}
  .print-toggle span {{ font-size: 0.85rem; color: #333; }}
  .toggle-btn {{ padding: 0.35rem 0.9rem; border: none; border-radius: 5px; font-size: 0.8rem; font-weight: 600; cursor: pointer; }}
  .toggle-on  {{ background: #2a7a2a; color: #fff; }}
  .toggle-off {{ background: #b0b0b0; color: #fff; }}

  .printer-panel {{ background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 0.75rem 1rem; margin-bottom: 1.25rem; }}
  .printer-panel .row {{ display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }}
  .printer-panel .current {{ font-size: 0.85rem; color: #333; }}
  .printer-panel .current strong {{ color: #1a3a5c; }}
  .scan-btn {{ padding: 0.35rem 0.9rem; border: none; border-radius: 5px; font-size: 0.8rem; font-weight: 600; cursor: pointer; background: #1a3a5c; color: #fff; }}
  .scan-btn:disabled {{ background: #b0b0b0; cursor: default; }}
  .scan-results {{ margin-top: 0.6rem; font-size: 0.82rem; color: #555; }}
  .found-btn {{ margin: 0.2rem 0.3rem 0 0; padding: 0.25rem 0.7rem; border: 1.5px solid #1a3a5c; border-radius: 5px; background: #fff; color: #1a3a5c; font-size: 0.8rem; font-weight: 600; cursor: pointer; }}
  .found-btn:hover {{ background: #1a3a5c; color: #fff; }}

  .print-row-btn {{ margin-top: 0.25rem; display: inline-block; padding: 0.15rem 0.5rem; border: 1.5px solid #1a3a5c; border-radius: 4px; background: #fff; color: #1a3a5c; font-size: 0.7rem; font-weight: 600; cursor: pointer; }}
  .print-row-btn:hover {{ background: #1a3a5c; color: #fff; }}
  .print-row-btn:disabled {{ border-color: #ccc; color: #ccc; cursor: default; background: #fff; }}

  .test-notice {{ background: #fff3cd; border: 1px solid #e0c050; border-radius: 8px; padding: 0.6rem 1rem; margin-bottom: 1rem; font-size: 0.8rem; color: #7a5c00; }}
</style>
</head>
<body>
<header>
  <h1>Troxler {gauge_model} &mdash; Asphalt Content Gauge</h1>
  <span>{company}</span>
  <span style="margin-left:0.5rem;opacity:0.6;font-size:0.8rem;">{gauge_serial_header}</span>
  <a href="/settings" style="margin-left:auto;color:#9ab8d8;font-size:0.8rem;text-decoration:none;">Settings</a>
</header>
<div class="container">

  <div class="test-notice">
    &#x1F4BB; <strong>Test mode</strong> &mdash; running on laptop with fake data.
    Edit <code>FAKE_STORAGE_PCT</code> in <code>test_dashboard.py</code> to preview storage states.
  </div>

  {alert_banner}

  {summary}

  {storage_bar}

  {printer_panel}

  {print_toggle}

  <div class="toolbar">
    <h2>Activity log</h2>
    <button class="print-sel-btn" id="print-sel-btn" disabled onclick="printSelected()">Print Selected</button>
    <button class="pdf-sel-btn" id="pdf-sel-btn" disabled onclick="exportPDF()">Save as PDF</button>
    <a class="export" href="/api/export">Download CSV</a>
  </div>
  {table}
  <p class="refresh">Page auto-refreshes every 30 seconds.</p>
</div>
<script>
function updatePrintBtn(){{
  var n=document.querySelectorAll('.row-select:checked').length;
  var btn=document.getElementById('print-sel-btn');
  var pdf=document.getElementById('pdf-sel-btn');
  btn.disabled=n===0;
  pdf.disabled=n===0;
  btn.textContent=n>0?'Print Selected ('+n+')':'Print Selected';
  pdf.textContent=n>0?'Save as PDF ('+n+')':'Save as PDF';
}}
function exportPDF(){{
  var ids=Array.from(document.querySelectorAll('.row-select:checked'))
    .map(function(cb){{return cb.dataset.id;}}).join(',');
  if(!ids) return;
  window.open('/api/export/selected?ids='+ids,'_blank');
}}
function printSelected(){{
  var ids=Array.from(document.querySelectorAll('.row-select:checked'))
    .map(function(cb){{return parseInt(cb.dataset.id);}});
  if(!ids.length) return;
  if(!confirm('Send '+ids.length+' reading(s) to the network printer?')) return;
  fetch('/api/print/selected',{{
    method:'POST',
    headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{ids:ids}})
  }}).then(r=>r.json()).then(d=>{{
    if(d.status==='ok') alert('Sent '+d.printed+' reading(s) to printer (simulated).');
    else alert('Print failed: '+(d.error||'unknown error'));
  }});
}}
function printBlock(id){{
  if(!confirm("Send this reading to the network printer?")) return;
  fetch("/api/print?id="+id)
    .then(r=>r.json())
    .then(d=>{{
      if(d.status==="ok") alert("Sent to printer (simulated).");
      else alert("Print failed: "+(d.error||"unknown error"));
    }});
}}
</script>
</body>
</html>
"""


def _render_alert_banner():
    if not LOG_FULL:
        return ""
    return (
        '<div class="alert-banner">'
        '&#9888; Storage is full &mdash; readings are no longer being saved to flash.'
        ' The device is still capturing data this session, but it will be lost on the next power cycle.'
        ' <a onclick="clearLog()">Clear log now</a> to restore logging.'
        '</div>'
        '<script>'
        'function clearLog(){'
        '  if(!confirm("Clear all stored readings from flash?\\nThis cannot be undone.")) return;'
        '  fetch("/api/log/clear",{method:"POST"}).then(()=>location.reload());'
        '}'
        '</script>'
    )


def _render_summary(latest):
    if not latest:
        return ""
    ac = latest.get("pct_asphalt", "--")
    calib = latest.get("calibration_number", "--")
    project = latest.get("project_number", "--")
    sample = latest.get("sample_number", "--")
    ts = (latest.get("time", "") + " " + latest.get("date", "")).strip()
    return (
        '<div class="summary">'
        f'<div class="card highlight"><div class="label">Latest %Asphalt</div><div class="value">{ac}%</div></div>'
        f'<div class="card"><div class="label">Calib #</div><div class="value" style="font-size:1.1rem;padding-top:0.4rem">{calib}</div></div>'
        f'<div class="card"><div class="label">Project #</div><div class="value" style="font-size:1.1rem;padding-top:0.4rem">{project}</div></div>'
        f'<div class="card"><div class="label">Sample #</div><div class="value">{sample}</div></div>'
        f'<div class="card"><div class="label">Time</div><div class="value" style="font-size:1rem;padding-top:0.4rem">{ts}</div></div>'
        '</div>'
    )


def _render_storage_bar():
    pct = FAKE_STORAGE_PCT
    used = FAKE_USED_KB
    total = FAKE_TOTAL_KB
    fill_class = "storage-fill"
    if pct >= 90:
        fill_class += " danger"
    elif pct >= 70:
        fill_class += " warn"
    warning = ""
    if pct >= 90:
        warning = ' &nbsp;<strong style="color:#c0392b;font-size:0.78rem;">Storage almost full &mdash; clear log soon</strong>'
    elif pct >= 70:
        warning = ' &nbsp;<span style="color:#e07b00;font-size:0.78rem;">Storage filling up</span>'
    return (
        '<div class="storage-bar-wrap">'
        f'<span class="storage-label">Storage: {used} KB / {total} KB ({pct}%)</span>'
        f'<div class="storage-track"><div class="{fill_class}" style="width:{pct}%"></div></div>'
        f'{warning}'
        '<button class="clear-btn" onclick="clearLog()">Clear log</button>'
        '</div>'
        '<script>'
        'function clearLog(){'
        '  if(!confirm("Clear all stored readings from flash?\\nThis cannot be undone.")) return;'
        '  fetch("/api/log/clear",{method:"POST"}).then(()=>location.reload());'
        '}'
        '</script>'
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
        '<script>'
        'var _poll;'
        'function startScan(){'
        '  var btn=document.getElementById("scan-btn");'
        '  btn.disabled=true;'
        '  document.getElementById("scan-status").textContent="Scanning… (this takes ~30 seconds)";'
        '  document.getElementById("scan-results").innerHTML="";'
        '  fetch("/api/printer/scan");'
        '  _poll=setInterval(pollResults,2000);'
        '}'
        'function pollResults(){'
        '  fetch("/api/printer/results").then(r=>r.json()).then(d=>{'
        '    var el=document.getElementById("scan-results");'
        '    var st=document.getElementById("scan-status");'
        '    if(d.found.length===0&&d.status!=="done"){'
        '      st.textContent="Scanning… ("+d.scanned+" of 254 checked)";'
        '    } else if(d.found.length>0){'
        '      var html=d.found.map(function(ip){'
        '        return "<button class=\'found-btn\' onclick=\'setIP(\\""+ip+"\\")\'>"+ip+"</button>";'
        '      }).join("");'
        '      if(d.status==="done") st.textContent="Scan complete — "+d.found.length+" printer(s) found.";'
        '      else st.textContent="Found so far:";'
        '      el.innerHTML=html;'
        '    } else if(d.status==="done"){'
        '      st.textContent="Scan complete — no printers found on port 9100.";'
        '    }'
        '    if(d.status==="done"||d.status==="idle"){'
        '      clearInterval(_poll);'
        '      document.getElementById("scan-btn").disabled=false;'
        '    }'
        '  });'
        '}'
        'function setIP(ip){'
        '  fetch("/api/printer/set?ip="+ip).then(()=>{'
        '    document.getElementById("printer-ip").textContent=ip;'
        '    document.getElementById("scan-status").textContent="Printer set to "+ip;'
        '  });'
        '}'
        '</script>'
    )


def _render_print_toggle(enabled):
    action = "/api/autoprint/off" if enabled else "/api/autoprint/on"
    action_label = "Turn off" if enabled else "Turn on"
    btn_class = "toggle-on" if enabled else "toggle-off"
    desc = "gauge output will be sent to the network printer" if enabled else "gauge output will not be forwarded to the printer"
    return (
        f'<div class="print-toggle">'
        f'<button class="toggle-btn {btn_class}" '
        f'onclick="fetch(\'{action}\').then(()=>location.reload())">'
        f'{action_label}</button>'
        f'<span>Auto-print: {"ON" if enabled else "OFF"} &mdash; {desc}</span>'
        f'</div>'
    )


def _render_table(sessions, available_ids=None):
    if not sessions:
        return '<p class="none">No activity yet &mdash; trigger a test or calibration print on the gauge.</p>'
    rows = ""
    for s in sessions:
        stype = s.get("type", "")
        date = s.get("gauge_date", "") or s.get("date", "")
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
            detail = f'Project: {s.get("project_number","")} &nbsp;|&nbsp; Sample: {s.get("sample_number","")}'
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
            counts = ""
            ac = "<td>&mdash;</td>"
            chk = ""

        gauge_ts = f"{date} {time_}".strip()
        logged_line = f'<br><span style="font-size:0.72rem;color:#999">{logged}</span>' if logged else ""
        rows += (
            f'<tr class="{row_class}">'
            f'<td style="width:1.5rem;text-align:center">{chk}</td>'
            f"<td>{badge}{print_btn}</td><td>{gauge_ts}{logged_line}</td>"
            f'<td class="calib">{calib}</td><td>{detail}</td><td>{counts}</td>{ac}'
            "</tr>"
        )
    return (
        "<table><thead><tr>"
        '<th style="width:1.5rem"><input type="checkbox" id="select-all" title="Select all results" '
        'onchange="document.querySelectorAll(\'.row-select:not(:disabled)\').forEach(function(c){c.checked=this.checked;},this);updatePrintBtn()"></th>'
        "<th>Type</th><th>Gauge Date / Time</th>"
        "<th>Calib #</th><th>Details</th><th>Counts</th><th>%Asphalt</th>"
        f"</tr></thead><tbody>{rows}</tbody></table>"
    )


def build_dashboard():
    latest = next((s for s in FAKE_SESSIONS if s.get("type") == "result"), None)
    return DASHBOARD_HTML.format(
        gauge_model=GAUGE_MODEL,
        company=COMPANY,
        gauge_serial_header="Gauge S/N: 1132",
        alert_banner=_render_alert_banner(),
        summary=_render_summary(latest),
        storage_bar=_render_storage_bar(),
        printer_panel=_render_printer_panel(PRINTER_IP),
        print_toggle=_render_print_toggle(AUTO_PRINT),
        table=_render_table(FAKE_SESSIONS, FAKE_AVAILABLE_IDS),
    )


CSV_FIELDS = [
    "type", "date", "time", "serial_number", "calibration_number",
    "project_number", "sample_number", "counts", "pct_asphalt",
    "weight", "background", "count_time",
    "mix_id", "num_samples", "shift", "calibration_date",
    "background_count", "offset",
]


def build_csv():
    lines = [",".join(CSV_FIELDS)]
    for s in FAKE_SESSIONS:
        lines.append(",".join(str(s.get(f, "")) for f in CSV_FIELDS))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Fake printer scan (runs in background, completes after ~3s with two hits)
# ---------------------------------------------------------------------------

def _run_fake_scan():
    global SCAN_STATUS, SCAN_FOUND
    SCAN_STATUS = "scanning"
    SCAN_FOUND = []
    time.sleep(1.5)
    SCAN_FOUND.append({"ip": "192.168.1.50"})
    time.sleep(1.5)
    SCAN_FOUND.append({"ip": "192.168.1.87"})
    SCAN_STATUS = "done"


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # silence default access log

    def _send(self, body, content_type="text/html", status=200):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data):
        self._send(json.dumps(data), "application/json")

    def do_GET(self):
        global AUTO_PRINT, PRINTER_IP, SCAN_STATUS, SCAN_FOUND
        parsed = urlparse(self.path)
        path = parsed.path
        args = parse_qs(parsed.query)

        if path == "/" or path == "":
            self._send(build_dashboard())

        elif path == "/settings":
            self._send(
                "<html><body style='font-family:sans-serif;padding:2rem'>"
                "<p><a href='/'>&#8592; Back to dashboard</a></p>"
                "<p style='margin-top:1rem;color:#888'>Settings page not rendered in test mode.</p>"
                "</body></html>"
            )

        elif path == "/api/sessions":
            self._json(list(reversed(FAKE_SESSIONS)))

        elif path == "/api/latest":
            latest = next((s for s in FAKE_SESSIONS if s.get("type") == "result"), {})
            self._json(latest)

        elif path == "/api/export":
            body = build_csv().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/csv")
            self.send_header("Content-Disposition", "attachment; filename=readings.csv")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        elif path == "/api/autoprint/on":
            AUTO_PRINT = True
            self._send("ok", "text/plain")

        elif path == "/api/autoprint/off":
            AUTO_PRINT = False
            self._send("ok", "text/plain")

        elif path == "/api/export/selected":
            ids_raw = args.get("ids", [""])[0]
            try:
                ids = [int(x) for x in ids_raw.split(",") if x.strip()]
            except ValueError:
                ids = []
            from datetime import datetime
            exported = datetime.utcnow().strftime("%m/%d/%y %H:%M UTC")
            fake_block_text = (
                "***************************\r\n"
                "Serial Number: 1132  {date}\r\n"
                "PROJECT NUMBER: {proj}\r\n"
                "Sample # {sample}\r\n"
                "{time}  {date}\r\n"
                "Weight: {weight}  Background: 312\r\n"
                "Calib# {calib}  Count Time: 60\r\n"
                "Counts: {counts}  %Asphalt: {ac}\r\n"
                "---------------------------\r\n"
            )
            session_map = {{s["block_id"]: s for s in FAKE_SESSIONS if "block_id" in s}}
            blocks_html = ""
            for bid in ids:
                if bid not in FAKE_AVAILABLE_IDS:
                    continue
                s = session_map.get(bid, {{}})
                text = fake_block_text.format(
                    date=s.get("gauge_date","07/01/26"),
                    proj=s.get("project_number","195110"),
                    sample=s.get("sample_number","1"),
                    time=s.get("gauge_time","09:00:00"),
                    weight=s.get("weight","1200.0"),
                    calib=s.get("calibration_number","50568"),
                    counts=s.get("counts","18000"),
                    ac=s.get("pct_asphalt","5.5"),
                ).replace("\r\n", "\n").strip()
                blocks_html += f'<div class="block">{{text}}</div>\n'
            html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>Readings Export</title>
<style>
body{{font-family:monospace;font-size:11pt;margin:1in;color:#000}}
.block{{white-space:pre;margin-bottom:2em;page-break-inside:avoid}}
.block+.block{{border-top:1px dashed #ccc;padding-top:1.5em}}
.hdr{{font-family:sans-serif;font-size:9pt;color:#666;margin-bottom:1.5em;border-bottom:1px solid #ccc;padding-bottom:0.5em}}
@media print{{.no-print{{display:none}}body{{margin:0.5in}}}}
</style></head><body>
<div class="hdr no-print"><strong>{COMPANY}</strong> &mdash; Troxler {GAUGE_MODEL} &mdash; {{len(ids)}} reading(s) &mdash; Exported {{exported}}<br>
<em>Use File &rarr; Print &rarr; Save as PDF to export.</em></div>
{{blocks_html}}</body></html>"""
            self._send(html)

        elif path == "/api/print":
            bid_str = args.get("id", [""])[0]
            try:
                bid = int(bid_str)
                if bid in FAKE_AVAILABLE_IDS:
                    self._json({"status": "ok"})
                else:
                    self._json({"error": "not available"})
            except ValueError:
                self._json({"error": "invalid id"})

        elif path == "/api/printer/scan":
            SCAN_STATUS = "idle"
            SCAN_FOUND = []
            threading.Thread(target=_run_fake_scan, daemon=True).start()
            self._json({"status": "started"})

        elif path == "/api/printer/results":
            self._json({
                "status": SCAN_STATUS,
                "found": [r["ip"] for r in SCAN_FOUND],
                "scanned": len(SCAN_FOUND) * 30,
            })

        elif path == "/api/printer/set":
            ip = args.get("ip", [""])[0]
            if ip:
                PRINTER_IP = ip
            self._json({"status": "ok"})

        else:
            self._send("Not found", status=404)

    def do_POST(self):
        global FAKE_SESSIONS, LOG_FULL
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}

        if path == "/api/log/clear":
            FAKE_SESSIONS.clear()
            LOG_FULL = False
            self._json({"status": "ok"})

        elif path == "/api/print/selected":
            ids = body.get("ids", [])
            available = [i for i in ids if i in FAKE_AVAILABLE_IDS]
            missing = [i for i in ids if i not in FAKE_AVAILABLE_IDS]
            if not available:
                self._json({"error": "no raw data available for selected readings"})
            else:
                result = {"status": "ok", "printed": len(available)}
                if missing:
                    result["missing"] = missing
                self._json(result)

        else:
            self._send("Not found", status=404)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = 8080
    server = HTTPServer(("127.0.0.1", port), Handler)
    print(f"Test dashboard running at http://localhost:{port}")
    print("Press Ctrl+C to stop.")
    print()
    print("Tips:")
    print("  - Toggle auto-print with the button on the dashboard")
    print("  - Click 'Scan for printers' — fake scan completes in ~3s with 2 results")
    print("  - Change FAKE_STORAGE_PCT to 75 or 91 to preview storage warning states")
    print("  - Change LOG_FULL to True to preview the full-storage alert banner")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
