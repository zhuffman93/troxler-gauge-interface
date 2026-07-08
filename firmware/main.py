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
printer_uart = UART(1, baudrate=_baud, tx=Pin(4), rx=Pin(5),
                    bits=8, parity=None, stop=1)

sessions = []   # parsed measurement results, newest last
MAX_SESSIONS = 50
LOG_FILE = "readings.csv"
MAX_RAW_BLOCKS = 50

_raw_blocks = []   # [{"id": int}, ...] newest last
_next_block_id = 0
log_full = False   # set True when a flash write fails due to no space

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
    except Exception as e:
        print("raw block save error:", e)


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

def _extract(line, key):
    if key in line:
        return line.split(key, 1)[1].strip()
    return None


def parse_calibration(lines):
    data = {"type": "calibration"}
    for line in lines:
        if "Serial Number:" in line:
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
            v = _extract(line, key)
            if v is not None:
                data[field] = v
    return data


def parse_result(lines):
    data = {"type": "result"}
    prev_was_sample = False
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
            prev_was_sample = True
            continue

        if prev_was_sample:
            parts = line.split()
            if len(parts) >= 3:
                data["gauge_time"] = parts[0] + " " + parts[1]
                data["gauge_date"] = parts[2]
            prev_was_sample = False
            continue

        if "Weight:" in line and "Background:" in line:
            data["weight"] = line.split("Weight:", 1)[1].split()[0]
            data["background"] = line.split("Background:", 1)[1].strip()

        v = _extract(line, "Calib#")
        if v is not None:
            data["calibration_number"] = v

        v = _extract(line, "Count Time:")
        if v is not None:
            data["count_time"] = v

        if "Counts:" in line and "%Asphalt:" in line:
            data["counts"] = line.split("Counts:", 1)[1].split()[0]
            data["pct_asphalt"] = line.split("%Asphalt:", 1)[1].strip()

    return data


def _utc_now():
    import utime
    t = utime.localtime()
    return (
        "{:02d}/{:02d}/{:02d}".format(t[1], t[2], t[0] % 100),
        "{:02d}:{:02d}:{:02d}".format(t[3], t[4], t[5]),
    )


def parse_block(lines, raw_bytes, ends_with_dashes):
    if ends_with_dashes:
        result = parse_result(lines)
    else:
        result = parse_calibration(lines)
    result["raw"] = "\n".join(lines)
    result["raw_bytes"] = raw_bytes
    return result


# ---------------------------------------------------------------------------
# UART capture loop
# ---------------------------------------------------------------------------

async def capture_loop():
    import utime
    buf = b""
    block_lines = []
    block_raw = b""
    in_block = False
    last_data_ms = 0
    # Calibrations have no definitive end marker, so flush after this many
    # milliseconds of serial silence following the last received byte.
    BLOCK_TIMEOUT_MS = 3000

    while True:
        now = utime.ticks_ms()

        # Timeout flush — calibration blocks have no definitive end marker;
        # close the block after 3 s of serial silence.
        if in_block and block_lines and utime.ticks_diff(now, last_data_ms) > BLOCK_TIMEOUT_MS:
            parsed = parse_block(block_lines, block_raw, ends_with_dashes=False)
            parsed["logged_date"], parsed["logged_time"] = _utc_now()
            bid = _alloc_block_id()
            parsed["block_id"] = bid
            save_raw_block(bid, block_raw)
            sessions.append(parsed)
            if len(sessions) > MAX_SESSIONS:
                sessions.pop(0)
            append_log(parsed)
            block_lines = []
            block_raw = b""
            in_block = False

        if uart.any():
            chunk = uart.read()
            printer_uart.write(chunk)  # real-time pass-through to dot-matrix
            buf += chunk
            last_data_ms = utime.ticks_ms()
            # Normalize CR+LF and bare CR to LF so the parser works
            # regardless of which line ending the gauge uses.
            buf = buf.replace(b"\r\n", b"\n").replace(b"\r", b"\n")

            while b"\n" in buf:
                raw_line, buf = buf.split(b"\n", 1)
                line = raw_line.decode("ascii", "replace").strip()

                is_stars  = len(line) > 4 and line.startswith("*") and set(line) <= {"*"}
                is_dashes = len(line) > 4 and line.startswith("-") and set(line) <= {"-"}

                if is_stars:
                    if not in_block:
                        # First star line — start of a new block
                        in_block = True
                        block_raw = raw_line + b"\r\n"
                    else:
                        # Additional star line — section separator within the
                        # same print job; keep accumulating.
                        block_raw += raw_line + b"\r\n"

                elif is_dashes and in_block:
                    # Dash line is the definitive result terminator — close now.
                    block_raw += raw_line + b"\r\n"
                    parsed = parse_block(block_lines, block_raw, ends_with_dashes=True)
                    parsed["logged_date"], parsed["logged_time"] = _utc_now()
                    bid = _alloc_block_id()
                    parsed["block_id"] = bid
                    save_raw_block(bid, block_raw)
                    sessions.append(parsed)
                    if len(sessions) > MAX_SESSIONS:
                        sessions.pop(0)
                    append_log(parsed)
                    block_lines = []
                    block_raw = b""
                    in_block = False

                elif in_block:
                    block_lines.append(line)
                    block_raw += raw_line + b"\r\n"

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
