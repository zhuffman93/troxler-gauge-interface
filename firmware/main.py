import gc
import json
import uasyncio as asyncio
import network
import uos
from machine import UART, Pin

with open("config.json") as f:
    config = json.load(f)

_baud = config.get("uart_baudrate", 1200)

# UART0 — receives serial data from gauge (DB25 input connector)
uart = UART(0, baudrate=_baud, tx=Pin(0), rx=Pin(1),
            bits=8, parity=None, stop=1)

# UART1 — serial pass-through to dot-matrix printer (DB9 output connector)
# Bytes are forwarded in real-time as they arrive from the gauge.
# Handshake lines are looped at the DB9 connector; the printer sees a
# normal RS-232 connection identical to a direct gauge hookup.
# The gauge sends 8 data bits, no parity and 2 stop bits (Troxler manual,
# Appendix B). Send the same format. A printer that is set for 1 stop bit
# accepts it too.
printer_uart = UART(1, baudrate=_baud, tx=Pin(4), rx=Pin(5),
                    bits=8, parity=None, stop=2)

sessions = []   # parsed measurement results, newest last
MAX_SESSIONS = 50
LOG_FILE = "readings.csv"
MAX_RAW_BLOCKS = 50

_raw_blocks = []   # [{"id": int}, ...] newest last
_next_block_id = 0
log_full = False   # set True when a flash write fails due to no space

# Capture diagnostics, shown by /api/debug/raw
rx_bytes = 0          # bytes received from the gauge since start
rx_last_ms = None     # ticks_ms() of the last byte. None: no byte yet
capture_errors = 0    # errors caught in the capture code
last_error = ""

_led = Pin("LED", Pin.OUT)


def _storage_pct():
    try:
        st = uos.statvfs("/")
        total = st[0] * st[2]
        free = st[0] * st[3]
        return int((total - free) * 100 / total) if total else 0
    except OSError:
        return 0


def _blink_warning(times=3, on_ms=80, off_ms=80, pause_ms=600):
    """Blocking LED blink — call once at boot or on write failure."""
    import utime
    for _ in range(times):
        _led.on()
        utime.sleep_ms(on_ms)
        _led.off()
        utime.sleep_ms(off_ms)
    utime.sleep_ms(pause_ms)


# All fields across both block types — empty string for fields that don't apply
CSV_FIELDS = [
    "type",
    "gauge_date", "gauge_time",   # date/time from the gauge printout
    "logged_date", "logged_time", # UTC wall-clock time the Pico received it
    "serial_number", "calibration_number",
    # result-only fields
    "project_number", "sample_number", "counts", "pct_asphalt",
    "weight", "background", "count_time",
    # calibration-only fields
    "mix_id", "num_samples", "shift", "calibration_date",
    "background_count", "offset",
    # raw block reference — kept last for backward compat with old CSV files
    "block_id",
]
CSV_HEADER = ",".join(CSV_FIELDS)


# ---------------------------------------------------------------------------
# Flash logging
# ---------------------------------------------------------------------------

def _session_to_csv(s):
    def clean(v):
        return str(s.get(v, "")).replace(",", ";")
    return ",".join(clean(f) for f in CSV_FIELDS)


def _csv_to_session(line):
    parts = line.split(",")
    if len(parts) < 3:
        return None
    s = {}
    for i, field in enumerate(CSV_FIELDS):
        s[field] = parts[i] if i < len(parts) else ""
    return s


def load_log():
    """Read readings.csv from flash into the sessions list on boot."""
    try:
        with open(LOG_FILE, "r") as f:
            lines = f.read().splitlines()
        for line in lines:
            if line.startswith("type,") or not line.strip():
                continue  # skip header and blank lines
            s = _csv_to_session(line)
            if s:
                sessions.append(s)
        print("loaded", len(sessions), "readings from flash")
    except Exception:
        pass  # file missing or corrupted — start fresh


def append_log(session):
    """Append a single result row to readings.csv on flash."""
    global log_full
    try:
        try:
            f = open(LOG_FILE, "r")
            f.close()
            write_header = False
        except OSError:
            write_header = True

        with open(LOG_FILE, "a") as f:
            if write_header:
                f.write(CSV_HEADER + "\n")
            f.write(_session_to_csv(session) + "\n")
    except OSError as e:
        print("log write error:", e)
        log_full = True
        _blink_warning(times=5, on_ms=60, off_ms=60, pause_ms=0)


# ---------------------------------------------------------------------------
# Raw block storage (rolling 50, for exact reprints)
# ---------------------------------------------------------------------------

def _raw_block_path(block_id):
    return "raw_{}.bin".format(block_id)


def load_raw_blocks():
    global _raw_blocks, _next_block_id
    try:
        files = uos.listdir("/")
        ids = []
        for fname in files:
            if fname.startswith("raw_") and fname.endswith(".bin"):
                try:
                    ids.append(int(fname[4:-4]))
                except ValueError:
                    pass
        ids.sort()
        _raw_blocks[:] = [{"id": bid} for bid in ids]
        if _raw_blocks:
            _next_block_id = _raw_blocks[-1]["id"] + 1
        print("loaded", len(_raw_blocks), "raw blocks from flash")
    except Exception as e:
        print("load_raw_blocks error:", e)


def save_raw_block(block_id, raw_bytes):
    """Write one printout to flash. Returns True if the file is on flash."""
    try:
        with open(_raw_block_path(block_id), "wb") as f:
            f.write(raw_bytes)
        _raw_blocks.append({"id": block_id})
        if len(_raw_blocks) > MAX_RAW_BLOCKS:
            old = _raw_blocks.pop(0)
            try:
                uos.remove(_raw_block_path(old["id"]))
            except OSError:
                pass
        return True
    except Exception as e:
        print("raw block save error:", e)
        return False


def get_raw_block(block_id):
    try:
        with open(_raw_block_path(block_id), "rb") as f:
            return f.read()
    except OSError:
        return None


def _alloc_block_id():
    global _next_block_id
    bid = _next_block_id
    _next_block_id += 1
    return bid


# ---------------------------------------------------------------------------
# WiFi
# ---------------------------------------------------------------------------

def try_connect_wifi(timeout_s=20):
    """Try to connect to WiFi. Returns IP string on success, None on failure."""
    ssid = config.get("wifi_ssid", "").strip()
    if not ssid:
        return None

    hostname = config.get("hostname", "troxler")
    network.hostname(hostname)

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)

    static_ip = config.get("static_ip", "").strip()
    if static_ip:
        wlan.ifconfig((
            static_ip,
            config.get("static_subnet", "255.255.255.0"),
            config.get("static_gateway", ""),
            config.get("static_dns", "8.8.8.8"),
        ))

    wlan.connect(ssid, config.get("wifi_password", ""))

    import utime
    deadline = utime.ticks_ms() + timeout_s * 1000
    while not wlan.isconnected():
        if utime.ticks_diff(deadline, utime.ticks_ms()) <= 0:
            print("WiFi timeout — starting setup portal")
            return None
        utime.sleep_ms(200)

    ip = wlan.ifconfig()[0]
    print("hostname:", hostname + ".local")
    print("ip:", ip)

    try:
        import ntptime
        ntptime.settime()
        print("NTP sync OK")
    except Exception as e:
        print("NTP sync failed:", e)

    return ip


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
# The gauge has several printouts (calibration data, project data, auto-print
# results, stat test, drift test) and their lines change with the gauge
# settings. So the parser matches on labels, never on line positions, and a
# printout is classified by what it contains, not by how it ends.

def _extract(line, key):
    if key in line:
        return line.split(key, 1)[1].strip()
    return None


def _first_word(text):
    parts = text.split()
    return parts[0] if parts else ""


def _squash(line):
    """Upper case, no spaces: label spacing and case do not matter."""
    return line.upper().replace(" ", "")


def _pct_asphalt(line):
    """The value after a %Asphalt label on this line, or None if no label."""
    u = line.upper()
    n = 8
    i = u.find("%ASPHALT")
    if i < 0:
        n = 9
        i = u.find("% ASPHALT")
    if i < 0:
        return None
    return _first_word(line[i + n:].lstrip(" :="))


_CAL_MARKS = ("CALIBRATIONCONSTANTS", "CALIBRATIONDATE", "CALIBRATIONNUMBER", "MIXID:")


def _flags(lines):
    """Return (has a %Asphalt value, has result lines, has calibration lines)."""
    pct = res = cal = False
    for line in lines:
        u = _squash(line)
        if "%ASPHALT" in u:
            pct = True
        if "SAMPLE#" in u or u.startswith("COUNTS:"):
            res = True
        for mark in _CAL_MARKS:
            if mark in u:
                cal = True
    return pct, res or pct, cal


def parse_calibration(lines):
    data = {"type": "calibration"}
    for line in lines:
        if "Serial Number:" in line and "serial_number" not in data:
            parts = line.split("Serial Number:", 1)[1].split()
            if parts:
                data["serial_number"] = parts[0]
            if len(parts) > 1:
                data["print_date"] = parts[1]
        for key, field in [
            ("Calibration Number:", "calibration_number"),
            ("Mix ID:", "mix_id"),
            ("Number of Samples:", "num_samples"),
            ("Count Time per Sample:", "count_time"),
            ("Offset:", "offset"),
            ("Shift:", "shift"),
            ("Calibration Date:", "calibration_date"),
            ("Background Count:", "background_count"),
            ("Weight:", "weight"),
            ("A1:", "a1"), ("A2:", "a2"), ("A3:", "a3"),
        ]:
            # The first match wins: a result that follows in the same
            # printout must not overwrite the calibration values.
            if field not in data:
                v = _extract(line, key)
                if v is not None:
                    data[field] = _first_word(v) if field == "weight" else v
    return data


def parse_result(lines):
    data = {"type": "result"}
    for line in lines:
        if "Serial Number:" in line:
            parts = line.split("Serial Number:", 1)[1].split()
            if parts:
                data["serial_number"] = parts[0]
            if len(parts) > 1:
                data["print_date"] = parts[1]

        v = _extract(line, "PROJECT NUMBER:")
        if v is not None:
            data["project_number"] = v

        if "Sample #" in line:
            data["sample_number"] = line.split("Sample #", 1)[1].strip()
            continue

        # Time line, for example "8:10 AM      7/01/26". It is the only
        # line that starts with a clock time.
        if "gauge_time" not in data:
            parts = line.split()
            if parts and parts[0][:1].isdigit() and ":" in parts[0]:
                if len(parts) > 1 and parts[1].upper() in ("AM", "PM"):
                    data["gauge_time"] = parts[0] + " " + parts[1]
                    rest = parts[2:]
                else:
                    data["gauge_time"] = parts[0]
                    rest = parts[1:]
                for p in rest:
                    if "/" in p:
                        data["gauge_date"] = p
                        break
                continue

        # A result has Weight and Background on one line. A calibration has
        # a Weight line of its own, which is not the sample weight.
        if "Weight:" in line and "Background:" in line:
            data["weight"] = _first_word(line.split("Weight:", 1)[1])
            data["background"] = _first_word(line.split("Background:", 1)[1])

        v = _extract(line, "Calib#")
        if v is not None:
            data["calibration_number"] = v

        v = _extract(line, "Count Time:")
        if v is not None:
            data["count_time"] = v

        if "Counts:" in line:
            data["counts"] = _first_word(line.split("Counts:", 1)[1])

        v = _pct_asphalt(line)
        if v is not None:
            data["pct_asphalt"] = v

    return data


def _utc_now():
    import utime
    t = utime.localtime()
    return (
        "{:02d}/{:02d}/{:02d}".format(t[1], t[2], t[0] % 100),
        "{:02d}:{:02d}:{:02d}".format(t[3], t[4], t[5]),
    )


# ---------------------------------------------------------------------------
# Logging a captured printout
# ---------------------------------------------------------------------------

# Project header from the print job in progress. A project printout has one
# header and then many samples. Each sample becomes a row of its own, and it
# gets the project number from this header. The header is used only for
# samples that follow at once (CTX_MAX_MS), never for a later test.
_ctx = {}
_ctx_ms = 0
CTX_MAX_MS = 15000


def _store(row, bid, saved, raw_bytes):
    row["logged_date"], row["logged_time"] = _utc_now()
    row["block_id"] = bid
    if not saved:
        row["raw_bytes"] = raw_bytes   # flash is full: keep the text in RAM
    sessions.append(row)
    if len(sessions) > MAX_SESSIONS:
        sessions.pop(0)
    append_log(row)


def log_block(lines, raw_bytes, dashed):
    """File one captured printout.

    A printout can hold a calibration, a result, both, or neither. Nothing
    is dropped: a printout that is not a calibration or a result is filed
    as type "other", and its text stays available for a reprint.
    """
    global _ctx, _ctx_ms, capture_errors, last_error
    import utime
    if not lines:
        return
    # The text goes to flash first. It is safe even if the parser fails.
    bid = _alloc_block_id()
    saved = save_raw_block(bid, raw_bytes)
    now = utime.ticks_ms()
    note = lines[0].strip("* ")[:40].replace("&", "&amp;").replace("<", "&lt;")
    rows = []
    try:
        pct, res, cal = _flags(lines)
        is_result = pct or (dashed and res)
        if cal:
            rows.append(parse_calibration(lines))

        row = parse_result(lines)
        if row.get("project_number"):
            _ctx = {"project_number": row["project_number"]}
            if row.get("serial_number"):
                _ctx["serial_number"] = row["serial_number"]
            _ctx_ms = now
        elif is_result and _ctx and utime.ticks_diff(now, _ctx_ms) < CTX_MAX_MS:
            for k in _ctx:
                if not row.get(k):
                    row[k] = _ctx[k]
            _ctx_ms = now

        if is_result:
            rows.append(row)
        elif not cal:
            row["type"] = "other"
            row["note"] = note
            rows.append(row)
    except Exception as e:
        # A printout the parser cannot read still gets a row on the dashboard.
        capture_errors += 1
        last_error = "parse: " + repr(e)
        print("capture error:", last_error)
        if not rows:
            rows = [{"type": "other", "note": note}]

    for row in rows:
        _store(row, bid, saved, raw_bytes)


# ---------------------------------------------------------------------------
# UART capture loop
# ---------------------------------------------------------------------------

BLOCK_TIMEOUT_MS = 3000   # this much silence ends a printout
MAX_LINE = 200            # a longer run with no line end is cut into a line
MAX_BLOCK = 4096          # a longer printout is filed in parts (RAM limit)


def _text(raw_line):
    """Printable ASCII only. A noise byte becomes "?" and cannot stop the capture."""
    return "".join([chr(b) if 32 <= b < 127 else (" " if b == 9 else "?")
                    for b in raw_line]).strip()


def _is_rule(text, ch):
    """True for a line that is only the character ch (spaces allowed)."""
    t = text.replace(" ", "")
    return len(t) > 4 and t == ch * len(t)


def _has_alnum(text):
    for c in text:
        if c.isalpha() or c.isdigit():
            return True
    return False


def _finish(lines, raw, dashed):
    """Log a printout. An error here must not stop the capture loop."""
    global capture_errors, last_error
    try:
        log_block(lines, raw, dashed)
    except Exception as e:
        capture_errors += 1
        last_error = "log: " + repr(e)
        print("capture error:", last_error)
    gc.collect()


async def capture_loop():
    global rx_bytes, rx_last_ms, capture_errors, last_error
    import utime
    buf = b""           # bytes with no line end yet
    lines = []          # text lines of the open printout
    raw = b""           # the open printout exactly as received
    in_block = False
    after_stars = False  # the last line with text in the printout was a star line
    skip_lf = False     # the last read ended with CR: drop a LF that follows
    last_ms = utime.ticks_ms()

    while True:
        try:
            got = uart.read() if uart.any() else None
            if got:
                printer_uart.write(got)   # pass-through first, always
                rx_bytes += len(got)
                last_ms = rx_last_ms = utime.ticks_ms()
                if skip_lf and got[:1] == b"\n":
                    got = got[1:]
                skip_lf = got[-1:] == b"\r"
                # CR+LF, bare CR and bare LF all end a line.
                buf += got.replace(b"\r\n", b"\n").replace(b"\r", b"\n")

            quiet = utime.ticks_diff(utime.ticks_ms(), last_ms) > BLOCK_TIMEOUT_MS
            while True:
                i = buf.find(b"\n")
                if i >= 0:
                    raw_line = buf[:i]
                    buf = buf[i + 1:]
                elif buf and (quiet or len(buf) > MAX_LINE):
                    raw_line = buf       # last line with no line end
                    buf = b""
                else:
                    break

                text = _text(raw_line)
                stars = _is_rule(text, "*")
                dashes = _is_rule(text, "-")

                if not in_block:
                    # Any text starts a printout. A printout does not have
                    # to start with a row of stars.
                    if dashes or not (stars or _has_alnum(text)):
                        continue
                    in_block = True
                    after_stars = False
                    lines = []
                    raw = b""
                elif stars and after_stars and lines:
                    # Two star lines in a row: the first one closed a
                    # printout and this one starts the next (a print job
                    # with several calibrations, or a result header that
                    # follows a calibration).
                    _finish(lines, raw, False)
                    lines = []
                    raw = b""

                raw += raw_line + b"\r\n"
                if dashes:
                    after_stars = False
                    # A dash line ends one sample record. In other printouts
                    # (stat test) it is only a separator, so go on.
                    if _flags(lines)[1]:
                        _finish(lines, raw, True)
                        lines = []
                        raw = b""
                        in_block = False
                elif stars:
                    after_stars = True
                elif text:
                    after_stars = False
                    lines.append(text)

                if in_block and len(raw) > MAX_BLOCK:
                    _finish(lines, raw, False)
                    lines = []
                    raw = b""
                    in_block = False

            # No end marker: silence ends the printout.
            if in_block and quiet:
                _finish(lines, raw, False)
                lines = []
                raw = b""
                in_block = False
        except Exception as e:
            capture_errors += 1
            last_error = "loop: " + repr(e)
            print("capture error:", last_error)
            buf = b""
            lines = []
            raw = b""
            in_block = False

        await asyncio.sleep_ms(50)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def main():
    # Import web and re-import this module FIRST. In MicroPython the entry
    # script runs as __main__ and is not cached in sys.modules as 'main', so
    # 'import main' re-executes the file and resets all globals to []/0/etc.
    # By doing the import before load_log/load_raw_blocks, we then populate
    # state into _self — the namespace that web.py actually holds a reference
    # to — rather than into __main__ which gets discarded.
    import web
    import main as _self

    # Warn physically if storage is critically full
    pct = _self._storage_pct()
    if pct >= 90:
        for _ in range(3):
            _self._blink_warning(times=3, on_ms=80, off_ms=80, pause_ms=600)

    ip = _self.try_connect_wifi()

    if ip is None:
        import captive_portal
        print("no WiFi config — starting captive portal")
        await captive_portal.run()
        return  # machine.reset() called inside portal after save

    _self.load_log()
    _self.load_raw_blocks()

    import utime
    utime.sleep_ms(1000)
    web.init(_self.sessions, _self)
    asyncio.create_task(_self.capture_loop())
    await web.app.start_server(host="0.0.0.0", port=80, debug=False)


if __name__ == "__main__":
    asyncio.run(main())
