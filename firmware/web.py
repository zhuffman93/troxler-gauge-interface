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


# A row in _sessions is one line of text. _main._csv_to_session() makes the
# dict for it. Do that for one row at a time, never for the full list.

def _all_sessions():
    """All rows (lines of text), newest first."""
    return list(reversed(_sessions))


def _latest_result():
    for line in reversed(_sessions):
        if line.startswith("result,"):
            return _main._csv_to_session(line)
    return None


# RAM is the scarce part of a Pico, so:
# - The pages are files on flash (dashboard.html, settings.html), not text in
#   this module. Text in the code stays in RAM all the time, and MicroPython
#   needs several times its size while it compiles the module at the start.
# - Each reply goes out in parts. The RAM gets fragmented when it holds many
#   rows, and a reply that needs one block of 5 KB or more can then fail.

def _page(name):
    """Send a page from its file on flash, in parts of 1 KB."""
    try:
        f = open(name, "rb")
    except OSError:
        return Response("The file " + name + " is not on the Pico. Copy it to the Pico with the other firmware files.",
                        500, headers={"Content-Type": "text/plain"})
    return Response(f, headers={"Content-Type": "text/html"})


# dashboard.html is a static shell. Its script loads the data from the
# /api/dash/* endpoints.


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


# Dashboard label of each printout type. All other types show as "Printout".
_TYPE_LABELS = {
    "result": "Result",
    "calibration": "Calibration",
    "stat_test": "Stat test",
    "drift_test": "Drift test",
    "cross_calibration": "Cross calib.",
}


def _e(value):
    """Text from a printout, made safe for an HTML page."""
    return str(value).replace("&", "&amp;").replace("<", "&lt;")


def _pass_fail(s):
    v = s.get("pass_fail", "")
    if v == "FAIL":
        return ' <strong style="color:#c0392b">FAIL</strong>'
    return (" " + _e(v)) if v else ""


def _table_parts(all_sessions, available_ids=None):
    """Give the activity table in parts: the head, one part for each row,
    the end. The reply then never needs the full table in RAM."""
    if not all_sessions:
        yield '<p class="none">No activity yet &mdash; trigger a test or calibration print on the gauge.</p>'
        return

    yield (
        "<table><thead><tr>"
        '<th style="width:1.5rem"><input type="checkbox" id="select-all" title="Select all rows" '
        'onchange="document.querySelectorAll(\'.row-select:not(:disabled)\').forEach(function(el){el.checked=this.checked;},this);updatePrintBtn()"></th>'
        "<th>Type</th><th>Gauge Date / Time</th>"
        "<th>Calib #</th><th>Details</th><th>Count Time</th><th>Counts</th><th>%Asphalt</th><th style=\"width:1.6rem;padding-left:0\"></th>"
        "</tr></thead><tbody>"
    )
    for line in all_sessions:
        at = ""
        if not isinstance(line, str):
            # A row from flash: (line, part, byte where it starts, ...). The
            # Delete button gets that place, because the row is not in RAM.
            at = "@{}.{}".format(line[1], line[2])
            line = line[0]
        s = _main._csv_to_session(line)
        if not s:
            continue
        stype = s.get("type", "")
        date = s.get("gauge_date", "") or s.get("date", "") or s.get("print_date", "")
        time_ = s.get("gauge_time", "") or s.get("time", "")
        logged = s.get("logged_date", "")
        if logged:
            logged = logged + " " + s.get("logged_time", "") + " UTC"
        calib = _e(s.get("calibration_number", ""))

        bid_raw = s.get("block_id", "")
        try:
            bid = int(bid_raw)
            has_raw = (bid in _main._ram_text) or (
                available_ids is not None and bid in available_ids)
        except (ValueError, TypeError):
            bid = None
            has_raw = False

        # A row has the name "<block id>-<type>" for the delete function.
        del_btn = ""
        if bid is not None and stype.replace("_", "").isalpha():
            del_btn = ('<button class="del-row-btn" title="Delete this row" onclick="deleteRow(\''
                       + str(bid) + "-" + stype + at + '\')">&#10005;</button>')

        if has_raw:
            btns = (f'<br><button class="print-row-btn" onclick="viewBlock({bid})">View</button> '
                    f'<button class="print-row-btn" onclick="printBlock({bid})">Reprint</button>')
            chk = f'<input type="checkbox" class="row-select" data-id="{bid}" onchange="updatePrintBtn()">'
        elif bid is not None:
            btns = '<br><button class="print-row-btn" disabled title="Raw data no longer stored">Reprint</button>'
            chk = '<input type="checkbox" disabled title="Raw data no longer stored">'
        else:
            btns = ""
            chk = ""

        row_class = "row-cal"
        badge_class = "badge-cal"
        counts = ""
        ac = "<td>&mdash;</td>"
        if stype == "result":
            row_class = "row-result"
            badge_class = "badge-result"
            detail = ("Project: " + _e(s.get("project_number", ""))
                      + " &nbsp;|&nbsp; Sample: " + _e(s.get("sample_number", "")))
            counts = _e(s.get("counts", ""))
            ac = '<td class="ac">' + _e(s.get("pct_asphalt", "")) + "</td>"
        elif stype == "calibration":
            detail = "Mix ID: " + _e(s.get("mix_id", ""))
            if s.get("shift"):
                detail += " &nbsp;|&nbsp; Shift: " + _e(s["shift"])
            if s.get("fit_coeff"):
                detail += " &nbsp;|&nbsp; Fit: " + _e(s["fit_coeff"])
        elif stype == "stat_test":
            detail = "Ratio: " + _e(s.get("ratio", "")) + _pass_fail(s)
        elif stype == "drift_test":
            detail = "Drift: " + _e(s.get("drift", "")) + "%" + _pass_fail(s)
        else:
            # A cross calibration, or a printout of no known type. The row
            # shows its title. The View button shows all of its text.
            detail = _e(s.get("note", ""))
        if stype in ("stat_test", "drift_test") and s.get("average_counts"):
            counts = "Avg " + _e(s["average_counts"])
        label = _TYPE_LABELS.get(stype, "Printout")
        count_time = _e(s.get("count_time", ""))

        gauge_ts = _e(f"{date} {time_}".strip())
        logged_line = f'<br><span style="font-size:0.72rem;color:#999">{logged}</span>' if logged else ""
        yield (
            f'<tr class="{row_class}">'
            f'<td style="width:1.5rem;text-align:center">{chk}</td>'
            f'<td style="white-space:nowrap"><span class="badge {badge_class}">{label}</span>{btns}</td>'
            f"<td>{gauge_ts}{logged_line}</td>"
            f'<td class="calib">{calib}</td>'
            f"<td>{detail}</td>"
            f"<td>{count_time}</td>"
            f"<td>{counts}</td>"
            f"{ac}"
            f'<td style="width:1.6rem;padding-left:0;text-align:center">{del_btn}</td>'
            "</tr>"
        )

    yield "</tbody></table>"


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
    # Only the readings count: the log and the stored printouts. The firmware
    # files are not in the two figures. See storage() in main.py.
    used, total = _main.storage()
    if total == 0:
        return ""
    pct = used * 100 // total
    used = (used + 1023) // 1024
    total //= 1024
    fill_class = "storage-fill"
    if _main.log_full:
        fill_class += " danger"
    elif pct >= 70:
        fill_class += " warn"
    # A full storage is not a fault: the unit then removes the oldest part of
    # the log (see _drop_oldest_part() in main.py). Tell the user about it.
    warning = ""
    if _main._log_first > 1:
        warning = ' &nbsp;<span style="color:#e07b00;font-size:0.78rem;">The storage was full: the unit deleted the oldest rows</span>'
    elif pct >= 90:
        warning = ' &nbsp;<span style="color:#e07b00;font-size:0.78rem;">Almost full. The unit deletes the oldest rows when the storage is full. To keep them, download the CSV file</span>'
    elif pct >= 70:
        warning = ' &nbsp;<span style="color:#e07b00;font-size:0.78rem;">Storage filling up</span>'
    return (
        '<div class="storage-bar-wrap">'
        f'<span class="storage-label">Storage for readings: {used} KB / {total} KB ({pct}%)</span>'
        f'<div class="storage-track"><div class="{fill_class}" style="width:{pct}%"></div></div>'
        f'{warning}'
        '<button class="clear-btn" onclick="clearLog()">Clear log</button>'
        '</div>'
    )



@app.route("/")
async def dashboard(request):
    return _page("dashboard.html")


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
    return Response("{" + ",".join(parts) + "}", headers={"Content-Type": "application/json"})


PAGE_ROWS = 20      # the rows on one page of the activity table


def _place(value):
    """A place in the log from a request, "<part>.<byte>", as two numbers. None if there is none."""
    try:
        n, pos = value.split(".")
        return int(n), int(pos)
    except (AttributeError, ValueError):
        return None


def _table_page(before=None, after=None):
    """Give one page of the activity table in parts, then the places for the page buttons.

    No place: the newest rows, from RAM. before: the rows before that place
    in the log on flash. after: the rows from that place on. A place is
    (part of the log, byte in that part). See read_rows() in main.py.

    The last part of the reply is an element with the place for the "Older"
    button and the place for the "Newer" button. Its data-top is "1" for the
    newest page.
    """
    m = _main
    rows = None         # the rows of a page from flash, newest first
    more = False        # True: the log has rows that are older than this page
    older = newer = ""
    if before:
        rows = m.read_rows(before[0], before[1], True, PAGE_ROWS + 1)
        if not rows:
            after = (0, 0)      # no row is before that place: show the oldest rows
    if not rows and after:
        rows = m.read_rows(after[0], after[1], False, PAGE_ROWS + 1)
        if len(rows) > PAGE_ROWS:
            rows.pop()
            rows.reverse()
            more = bool(m.read_rows(rows[-1][1], rows[-1][2], True, 1))
        else:
            rows = None         # the log ends on this page: show the newest page
    top = not rows
    shown = _all_sessions()[:PAGE_ROWS] if top else None
    if top and not shown:
        # No row in RAM. The log can have rows: all rows in RAM were deleted.
        rows = m.read_rows(m._log_last + 1, -1, True, PAGE_ROWS + 1)
    if rows and len(rows) > PAGE_ROWS:
        rows.pop()
        more = True
    if rows:
        if more:
            older = "{}.{}".format(rows[-1][1], rows[-1][2])
        if not top:
            newer = "{}.{}".format(rows[0][1], rows[0][3])
        # Which of these rows have their printout text on flash.
        col = m.CSV_FIELDS.index("block_id")
        ids = []
        for row in rows:
            parts = row[0].split(",")
            if len(parts) > col and parts[col].isdigit():
                ids.append(int(parts[col]))
        ids = m.texts_on_flash(ids)
        shown = rows
    else:
        ids = set(m.text_ids())
        if shown:
            # The place of the oldest of these rows in the log: "Older" goes
            # on from there. The rows in RAM are the newest rows on flash.
            rows = m.read_rows(m._log_last + 1, -1, True, len(shown) + 1)
            for i in range(len(rows)):
                if rows[i][0] == shown[-1]:
                    if i + 1 < len(rows):
                        older = "{}.{}".format(rows[i][1], rows[i][2])
                    break
            else:
                if rows:
                    # That row is not on flash: the flash was full. Then
                    # "Older" starts at the newest row on flash.
                    older = "{}.{}".format(rows[0][1], rows[0][3])
    rows = None
    yield from _table_parts(shown, ids)
    yield '<i id="pg" data-older="{}" data-newer="{}" data-top="{}"></i>'.format(older, newer, "1" if top else "")


@app.route("/api/dash/table")
async def dash_table(request):
    """One page of the activity table. No argument: the newest rows.

    before=<part>.<byte>: the rows before that place in the log.
    after=<part>.<byte>: the rows from that place on.
    """
    import gc
    gc.collect()
    return Response(_table_page(_place(request.args.get("before")), _place(request.args.get("after"))),
                    headers={"Content-Type": "text/html"})


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------



_SETTINGS_DEFAULTS = {
    "gauge_model": "3241-C",
    "hostname": "troxler",
    "static_subnet": "255.255.255.0",
    "static_dns": "8.8.8.8",
}


def _settings_parts(c):
    """Give settings.html in parts. [[name]] in a line is the value of a setting."""
    try:
        f = open("settings.html")
    except OSError:
        yield "The file settings.html is not on the Pico. Copy it to the Pico with the other firmware files."
        return
    try:
        part = ""
        while True:
            line = f.readline()
            if not line:
                break
            i = line.find("[[")
            j = line.find("]]", i)
            if i >= 0 and j > i:
                name = line[i + 2:j]
                value = c.get(name, _SETTINGS_DEFAULTS.get(name, ""))
                line = line[:i] + _e(value).replace('"', "&quot;") + line[j + 2:]
            part += line
            if len(part) > 700:
                yield part
                part = ""
        yield part
    finally:
        f.close()


@app.route("/settings")
async def settings_page(request):
    return Response(_settings_parts(_main.config), headers={"Content-Type": "text/html"})


NO_REBOOT_KEYS = {"gauge_serial", "company", "gauge_model"}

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



def _json_parts(rows):
    """Give a JSON list in parts, one row at a time."""
    sep = "["
    for line in rows:
        s = _main._csv_to_session(line)
        if s:
            yield sep + json.dumps(s)
            sep = ","
    yield "]" if sep == "," else "[]"


@app.route("/api/sessions")
async def api_sessions(request):
    return Response(_json_parts(_all_sessions()),
                    headers={"Content-Type": "application/json"})


@app.route("/api/latest")
async def api_latest(request):
    data = _latest_result() or {}
    return Response(
        json.dumps(data),
        headers={"Content-Type": "application/json"},
    )



EXPORT_HTML = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>Readings Export</title>
<style>
  @page {{ size: letter portrait; margin: 0.5in; }}
  body {{ font-family: monospace; font-size: 11pt; margin: 0.5in; max-width: 7.5in; color: #000; }}
  .block {{ white-space: pre-wrap; page-break-inside: avoid; }}
  .block + .block {{ margin-top: 1.5em; }}
  @media print {{
    body {{ margin: 0; max-width: 100%; }}
  }}
</style>
</head>
<body>
{blocks}
</body>
</html>
"""



@app.route("/api/debug/raw")
async def api_debug_raw(request):
    """Capture diagnostics and the stored text of the newest printouts."""
    import gc
    import uos
    import utime
    m = _main

    def parts():
        gc.collect()
        try:
            mem = "{} bytes free, {} bytes used".format(gc.mem_free(), gc.mem_alloc())
        except AttributeError:
            mem = "not known"     # only MicroPython has these figures
        available = set(m.text_ids())
        last = getattr(m, "rx_last_ms", None)
        if last is None:
            ago = "no byte yet"
        else:
            ago = "{} s ago".format(utime.ticks_diff(utime.ticks_ms(), last) // 1000)
        yield "\n".join([
            "memory: " + mem,
            "rows in memory: {}".format(len(_sessions)),
            "bytes from gauge since start: {}".format(getattr(m, "rx_bytes", "?")),
            "last byte from gauge: " + ago,
            "capture errors: {} {}".format(getattr(m, "capture_errors", "?"),
                                           getattr(m, "last_error", "")),
            "",
            "log: closed parts {} to {}, open part {} bytes".format(m._log_first, m._log_last, m._log_size),
            "text store: closed parts {}, open part {} bytes with {} shapes".format(
                [p[0] for p in m._text_firsts], m._text_size, len(m._shapes)),
            "newest printout texts on flash (ids): " + repr(sorted(available)),
            "all flash files: " + repr(sorted(uos.listdir("/"))),
            "",
            "",
        ])
        first = max(0, len(_sessions) - 10)   # newest 10 only: keeps the reply small
        for i in range(first, len(_sessions)):
            s = m._csv_to_session(_sessions[i]) or {}
            bid = s.get("block_id", "?")
            has = str(bid).isdigit() and int(bid) in available
            raw = m.get_raw_block(int(bid)) if str(bid).isdigit() else None
            yield "=== session {} type={} block_id={} has_raw={} ===\n{}\n\n".format(
                i, s.get("type", "?"), bid, has, repr(raw))

    return Response(parts(), headers={"Content-Type": "text/plain"})


def _block_text(raw):
    """A stored printout as text for an HTML page.

    Each character of each line stays, also the spaces at the start of a
    line. Only the line ends after the last line go. A byte that is not
    printable ASCII becomes "?", so noise on the serial line cannot stop the
    page.
    """
    out = []
    for line in raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n").split(b"\n"):
        out.append("".join([chr(b) if 32 <= b < 127 else (" " if b == 9 else "?")
                            for b in line]))
    return _e("\n".join(out).rstrip("\n"))


@app.route("/api/export/selected")
async def api_export_selected(request):
    m = _main
    ids_raw = request.args.get("ids", "")
    try:
        ids = [int(x) for x in ids_raw.split(",") if x.strip()]
    except ValueError:
        ids = []
    def parts():
        head, tail = EXPORT_HTML.format(blocks="\x00").split("\x00")
        yield head
        found = False
        for bid in ids:
            raw = m.get_raw_block(bid)
            if raw:
                found = True
                yield '<div class="block">' + _block_text(raw) + "</div>\n"
        if not found:
            yield "No raw data available for selected readings."
        yield tail

    return Response(parts(), headers={"Content-Type": "text/html"})



@app.route("/api/log/clear", methods=["POST"])
async def api_log_clear(request):
    _main.clear_log()
    return Response('{"status":"ok"}', headers={"Content-Type": "application/json"})


@app.route("/api/log/delete", methods=["POST"])
async def api_log_delete(request):
    """Delete rows. The body is JSON: {"rows": ["12-result", "13-stat_test"]}.

    The status is "ok", or "failed" if the log file could not change (the
    flash is full). A row that could not go out of the file stays.
    """
    rows = (request.json or {}).get("rows")
    count = 0
    stays = False
    if isinstance(rows, list):
        count, stays = _main.delete_rows([r for r in rows if isinstance(r, str)])
    return Response('{"status":"' + ("failed" if stays else "ok") + '","deleted":' + str(count) + "}",
                    headers={"Content-Type": "application/json"})


def _log_parts():
    """Give the log as one CSV file, in pieces of about 1 KB.

    The log is a sequence of files (see main.py). The reply has the header
    line of this firmware one time, then the rows of all parts, oldest first.
    The header lines in the files and the lines of deleted rows (spaces) are
    left out.

    The log can be much larger than the RAM. A file is opened again for each
    piece. So the capture can add a row, close the open part or remove the
    oldest part during a download: the position is a part number and a byte
    count, and _part_name() gives the file of that part at each step.
    """
    m = _main
    yield (m.CSV_HEADER + "\n").encode()
    n = m._log_first
    pos = 0
    rest = b""      # the start of a line whose end is in the next piece
    while True:
        if n < m._log_first:
            n = m._log_first    # the unit removed this part during the download
            pos = 0
            rest = b""
        piece = b""
        try:
            with open(m._part_name(n), "rb") as f:
                f.seek(pos)
                piece = f.read(1024)
        except OSError:
            pass    # no such part: the log was cleared, or it has no row yet
        if not piece:
            if rest.strip():
                yield rest + b"\n"      # a last line with no line end
            if n > m._log_last:
                return                  # that was the open part: the end of the log
            n += 1
            pos = 0
            rest = b""
            continue
        pos += len(piece)
        piece = rest + piece
        i = piece.rfind(b"\n") + 1
        rest = piece[i:]
        piece = piece[:i]
        if b"type," in piece or b"  " in piece:
            piece = b"".join([line + b"\n" for line in piece.split(b"\n")[:-1]
                              if line.strip() and not line.startswith(b"type,")])
        if piece:
            yield piece


@app.route("/api/export")
async def api_export(request):
    headers = {
        "Content-Type": "text/csv",
        "Content-Disposition": "attachment; filename=readings.csv",
    }
    return Response(_log_parts(), headers=headers)
