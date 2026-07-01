import json
from microdot import Microdot, Response

app = Microdot()

_sessions = None

def init(sessions_ref):
    global _sessions
    _sessions = sessions_ref


def _all_sessions():
    """All sessions newest first."""
    return list(reversed(_sessions))


def _latest_result():
    for s in reversed(_sessions):
        if s.get("type") == "result":
            return s
    return None


DASHBOARD_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30">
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
  .card.highlight { border-left-color: #e07b00; }
  .card.highlight .value { color: #e07b00; }

  .toolbar { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.75rem; }
  h2 { font-size: 0.9rem; font-weight: 600; color: #444; text-transform: uppercase; letter-spacing: 0.05em; }
  .export { padding: 0.4rem 0.9rem; background: #1a3a5c; color: #fff; text-decoration: none; border-radius: 5px; font-size: 0.8rem; margin-left: auto; }

  table { width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px; overflow: hidden; }
  th { background: #1a3a5c; color: #fff; text-align: left; padding: 0.6rem 0.8rem; font-size: 0.8rem; font-weight: 500; }
  td { padding: 0.6rem 0.8rem; font-size: 0.85rem; border-bottom: 1px solid #eee; vertical-align: middle; }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: #f9f9f9; }
  tr.row-cal td { background: #f0f4f8; }
  tr.row-cal:hover td { background: #e6ecf2; }

  td.ac { font-weight: 700; color: #e07b00; }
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
  .badge-result { background: #e07b00; color: #fff; }
  .badge-cal { background: #1a3a5c; color: #fff; }

  .none { color: #999; font-style: italic; text-align: center; padding: 2rem; }
  .refresh { font-size: 0.75rem; color: #999; margin-top: 1rem; }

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
</style>
</head>
<body>
<header>
  <h1>Troxler 3241-C &mdash; Asphalt Content Gauge</h1>
  <span>MAR-ZANE INC.</span>
</header>
<div class="container">

  {summary}

  {printer_panel}

  {print_toggle}

  <div class="toolbar">
    <h2>Activity log</h2>
    <a class="export" href="/api/export">Download CSV</a>
  </div>
  {table}
  <p class="refresh">Page auto-refreshes every 30 seconds.</p>
</div>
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


def _render_table(all_sessions):
    if not all_sessions:
        return '<p class="none">No activity yet &mdash; trigger a test or calibration print on the gauge.</p>'

    rows = ""
    for s in all_sessions:
        stype = s.get("type", "")
        date = s.get("date", "") or s.get("print_date", "")
        time_ = s.get("time", "")
        calib = s.get("calibration_number", "")

        if stype == "result":
            badge = '<span class="badge badge-result">Result</span>'
            row_class = "row-result"
            detail = (
                f'Project: {s.get("project_number","")} &nbsp;|&nbsp; '
                f'Sample: {s.get("sample_number","")}'
            )
            counts = s.get("counts", "")
            ac = f'<td class="ac">{s.get("pct_asphalt","")}</td>'
        else:
            badge = '<span class="badge badge-cal">Calibration</span>'
            row_class = "row-cal"
            detail = f'Mix ID: {s.get("mix_id","")} &nbsp;|&nbsp; Shift: {s.get("shift","")}'
            counts = ""
            ac = "<td>&mdash;</td>"

        rows += (
            f'<tr class="{row_class}">'
            f"<td>{badge}</td>"
            f"<td>{date}</td>"
            f"<td>{time_}</td>"
            f'<td class="calib">{calib}</td>'
            f"<td>{detail}</td>"
            f"<td>{counts}</td>"
            f"{ac}"
            "</tr>"
        )

    return (
        "<table>"
        "<thead><tr>"
        "<th>Type</th><th>Date</th><th>Time</th>"
        "<th>Calib #</th><th>Details</th><th>Counts</th><th>%Asphalt</th>"
        "</tr></thead>"
        f"<tbody>{rows}</tbody>"
        "</table>"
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
    import main as m
    state = "on" if enabled else "off"
    label = "Auto-print: ON" if enabled else "Auto-print: OFF"
    btn_class = "toggle-on" if enabled else "toggle-off"
    action = "/api/autoprint/off" if enabled else "/api/autoprint/on"
    action_label = "Turn off" if enabled else "Turn on"
    return (
        f'<div class="print-toggle">'
        f'<button class="toggle-btn {btn_class}" '
        f'onclick="fetch(\'{action}\').then(()=>location.reload())">'
        f'{action_label}</button>'
        f'<span>{label} &mdash; gauge output will {"be sent to the network printer" if enabled else "not be forwarded to the printer"}</span>'
        f'</div>'
    )


@app.route("/")
async def dashboard(request):
    import main as m
    html = DASHBOARD_HTML.format(
        summary=_render_summary(_latest_result()),
        printer_panel=_render_printer_panel(m.config.get("printer_ip", "not set")),
        print_toggle=_render_print_toggle(m.auto_print),
        table=_render_table(_all_sessions()),
    )
    return Response(html, headers={"Content-Type": "text/html"})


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
    import main as m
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
    import main as m
    m.set_auto_print(True)
    return Response("ok", headers={"Content-Type": "text/plain"})


@app.route("/api/autoprint/off")
async def autoprint_off(request):
    import main as m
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


@app.route("/api/export")
async def api_export(request):
    from main import CSV_FIELDS, LOG_FILE
    try:
        with open(LOG_FILE, "r") as f:
            csv_data = f.read()
    except OSError:
        csv_data = ",".join(CSV_FIELDS) + "\n"
    return Response(
        csv_data,
        headers={
            "Content-Type": "text/csv",
            "Content-Disposition": "attachment; filename=readings.csv",
        },
    )
