import json
from microdot import Microdot, Response

app = Microdot()

# sessions list is passed in from main.py
_sessions = None

def init(sessions_ref):
    global _sessions
    _sessions = sessions_ref


def _result_sessions():
    """Return only measurement result sessions, newest first."""
    return [s for s in reversed(_sessions) if s.get("type") == "result"]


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

  .container { padding: 1.5rem; max-width: 900px; margin: 0 auto; }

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

  h2 { font-size: 0.9rem; font-weight: 600; color: #444; margin-bottom: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; }

  table { width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px; overflow: hidden; }
  th { background: #1a3a5c; color: #fff; text-align: left; padding: 0.6rem 0.8rem; font-size: 0.8rem; font-weight: 500; }
  td { padding: 0.6rem 0.8rem; font-size: 0.85rem; border-bottom: 1px solid #eee; }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: #f9f9f9; }
  td.ac { font-weight: 700; color: #e07b00; }
  td.calib { font-weight: 600; color: #1a3a5c; }

  .none { color: #999; font-style: italic; text-align: center; padding: 2rem; }
  .refresh { font-size: 0.75rem; color: #999; margin-top: 1rem; }
  .export { display: inline-block; margin-bottom: 0.75rem; padding: 0.4rem 0.9rem; background: #1a3a5c; color: #fff; text-decoration: none; border-radius: 5px; font-size: 0.8rem; }
</style>
</head>
<body>
<header>
  <h1>Troxler 3241-C — Asphalt Content Gauge</h1>
  <span>MAR-ZANE INC.</span>
</header>
<div class="container">

  {summary}

  <a class="export" href="/api/export">Download CSV</a>
  <h2>Recent readings</h2>
  {table}
  <p class="refresh">Page auto-refreshes every 30 seconds.</p>
</div>
</body>
</html>
"""


def _render_summary(results):
    if not results:
        return ""
    latest = results[0]
    ac = latest.get("pct_asphalt", "--")
    calib = latest.get("calibration_number", "--")
    project = latest.get("project_number", "--")
    sample = latest.get("sample_number", "--")
    ts = latest.get("time", "") + " " + latest.get("date", "")
    return (
        '<div class="summary">'
        f'<div class="card highlight"><div class="label">Latest %Asphalt</div><div class="value">{ac}%</div></div>'
        f'<div class="card"><div class="label">Calib #</div><div class="value" style="font-size:1.1rem;padding-top:0.4rem">{calib}</div></div>'
        f'<div class="card"><div class="label">Project #</div><div class="value" style="font-size:1.1rem;padding-top:0.4rem">{project}</div></div>'
        f'<div class="card"><div class="label">Sample #</div><div class="value">{sample}</div></div>'
        f'<div class="card"><div class="label">Time</div><div class="value" style="font-size:1rem;padding-top:0.4rem">{ts.strip()}</div></div>'
        '</div>'
    )


def _render_table(results):
    if not results:
        return '<p class="none">No readings yet — trigger a test on the gauge.</p>'
    rows = ""
    for r in results:
        rows += (
            "<tr>"
            f'<td>{r.get("date","")}</td>'
            f'<td>{r.get("time","")}</td>'
            f'<td>{r.get("project_number","")}</td>'
            f'<td class="calib">{r.get("calibration_number","")}</td>'
            f'<td>{r.get("sample_number","")}</td>'
            f'<td>{r.get("counts","")}</td>'
            f'<td class="ac">{r.get("pct_asphalt","")}</td>'
            "</tr>"
        )
    return (
        "<table>"
        "<thead><tr>"
        "<th>Date</th><th>Time</th><th>Project #</th>"
        "<th>Calib #</th><th>Sample #</th><th>Counts</th><th>%Asphalt</th>"
        "</tr></thead>"
        f"<tbody>{rows}</tbody>"
        "</table>"
    )


@app.route("/")
async def dashboard(request):
    results = _result_sessions()
    html = DASHBOARD_HTML.format(
        summary=_render_summary(results),
        table=_render_table(results),
    )
    return Response(html, headers={"Content-Type": "text/html"})


@app.route("/api/sessions")
async def api_sessions(request):
    return Response(
        json.dumps(_result_sessions()),
        headers={"Content-Type": "application/json"},
    )


@app.route("/api/latest")
async def api_latest(request):
    results = _result_sessions()
    data = results[0] if results else {}
    return Response(
        json.dumps(data),
        headers={"Content-Type": "application/json"},
    )


@app.route("/api/export")
async def api_export(request):
    """Download all readings as a CSV file."""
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
