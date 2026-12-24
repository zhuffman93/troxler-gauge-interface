import gc
import json
import uasyncio as asyncio
import network
import uos
from machine import UART, Pin

# The reader module, printouts.py. It loads on its first use, which main()
# makes after web.py is in. The large modules (the web framework, web.py)
# then compile while the RAM is still empty.
printouts = None


def _reader():
    global printouts
    if printouts is None:
        import printouts as module
        printouts = module
    return printouts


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

# The newest rows of the log, newest last. Each row is one line of text, the
# same line as in readings.csv. A row as text needs about a third of the RAM
# of a dict, and RAM is the scarce part of a Pico. _csv_to_session() gives
# the dict for one row.
sessions = []
MAX_SESSIONS = 50
LOG_FILE = "readings.csv"
LOG_TMP = "readings.tmp"

# The text store: the texts of the newest printouts, for View and Reprint.
# See "Stored printout texts" below.
TEXT_FILE = "texts.bin"         # new texts go to the end of this file
TEXT_OLD = "texts_old.bin"      # the file before it
TEXTS_PER_FILE = 50
_TEXT_NAMES = (TEXT_OLD, TEXT_FILE)
_texts = [[], []]  # ids of the texts on flash: [in texts_old.bin, in texts.bin]
_text_count = 0    # texts in texts.bin, the deleted ones too
_rec = bytearray(16)   # the head line of one record in a file of the store

_next_block_id = 0
_ram_text = {}     # id -> text of a printout that did not go to flash (flash full)
MAX_RAM_TEXT = 8
log_full = False   # set True when a flash write fails due to no space

# Capture diagnostics, shown by /api/debug/raw
rx_bytes = 0          # bytes received from the gauge since start
rx_last_ms = None     # ticks_ms() of the last byte. None: no byte yet
capture_errors = 0    # errors caught in the capture code
last_error = ""

_led = Pin("LED", Pin.OUT)


_storage = None    # the answer of storage(), until a file of the readings changes


def _is_v100_text(name):
    """True for a text file of firmware v1.0.0: raw_<id>.bin, one for each printout."""
    return name.startswith("raw_") and name.endswith(".bin")


def storage():
    """The flash space of the readings: (bytes used, bytes in total).

    Only the log and the stored printout texts count as used. The total is
    that space plus the free space, so the firmware files are in neither
    figure. A file needs whole blocks of flash: a file of 300 bytes uses one
    block of 4 KB. Only a file of 128 bytes or less needs no block.
    """
    global _storage
    if _storage is None:
        try:
            st = uos.statvfs("/")
            bs = st[0]
            used = 0
            for entry in uos.ilistdir("/"):
                name = entry[0]
                if name in (LOG_FILE, LOG_TMP, TEXT_FILE, TEXT_OLD) or _is_v100_text(name):
                    size = entry[3] if len(entry) > 3 else uos.stat(name)[6]
                    used += size if size <= 128 else ((size + bs - 1) // bs) * bs
            _storage = (used, used + bs * st[3])
        except OSError:
            return (0, 0)
    return _storage


def _changed():
    """A file of the readings changed: storage() must count again."""
    global _storage
    _storage = None


def _storage_pct():
    used, total = storage()
    return used * 100 // total if total else 0


def _blink_warning(times=3, on_ms=80, off_ms=80, pause_ms=600):
    """Blocking LED blink — call once at boot or on write failure."""
    import utime
    for _ in range(times):
        _led.on()
        utime.sleep_ms(on_ms)
        _led.off()
        utime.sleep_ms(off_ms)
    utime.sleep_ms(pause_ms)


# One CSV column for each field. A field that a printout does not have stays
# empty.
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
    # raw block reference
    "block_id",
    # Put new columns at the end: a log from older firmware then still loads.
    "note",                                           # title of a printout of no known type
    "average_counts", "ratio", "drift", "pass_fail",  # stat test and drift test
    "fit_coeff", "a1", "a2", "a3",                    # calibration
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
    """One line of the log as a dict. A field with no value is not in it."""
    parts = line.split(",")
    if len(parts) < 3:
        return None
    s = {}
    for i, field in enumerate(CSV_FIELDS):
        if i < len(parts) and parts[i]:
            s[field] = parts[i]
    try:
        s["block_id"] = int(s["block_id"])
    except (KeyError, ValueError):
        pass
    return s


def _rewrite_log():
    """Write the log file again: the current header line, then all rows.

    The new file has no lines of deleted rows (a deleted row is a line of
    spaces), and a log from older firmware gets the current header line.
    """
    with open(LOG_FILE, "r") as f:
        with open(LOG_TMP, "w") as out:
            out.write(CSV_HEADER + "\n")
            while True:
                line = f.readline()
                if not line:
                    break
                line = line.strip()
                if line and not line.startswith("type,"):
                    out.write(line + "\n")
    try:
        uos.rename(LOG_TMP, LOG_FILE)
    except OSError:
        uos.remove(LOG_FILE)
        uos.rename(LOG_TMP, LOG_FILE)
    _changed()


def load_log():
    """Read the newest rows of readings.csv from flash into the sessions list.

    The file can hold many more rows than the RAM can. It is read line by
    line, and only the newest MAX_SESSIONS rows stay in the list.
    """
    try:
        uos.stat(LOG_FILE)
    except OSError:
        try:
            uos.rename(LOG_TMP, LOG_FILE)   # a rewrite that did not finish
        except OSError:
            pass
    keep = []
    stale = False    # the file has lines of deleted rows, or an old header line
    first = True
    try:
        with open(LOG_FILE, "r") as f:
            while True:
                raw = f.readline()
                if not raw:
                    break
                line = raw.strip()
                if first:
                    first = False
                    if line.startswith("type,") and line != CSV_HEADER:
                        stale = True
                if not line:
                    if raw.strip("\r\n"):
                        stale = True    # only spaces: a deleted row
                    continue
                if line.startswith("type,") or line.count(",") < 2:
                    continue  # skip the header and damaged lines
                keep.append(line)
                if len(keep) > MAX_SESSIONS:
                    keep.pop(0)
    except Exception:
        pass  # file missing or damaged: use the rows that were read
    sessions.extend(keep)
    if stale:
        try:
            _rewrite_log()
            print("log file written again")
        except Exception as e:
            print("log file not written again:", e)
            try:
                uos.remove(LOG_TMP)
            except OSError:
                pass
    print("loaded", len(sessions), "readings from flash")


def append_log(line):
    """Append one row (a CSV line) to readings.csv on flash."""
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
            f.write(line + "\n")
        log_full = False    # the flash has space again (after a delete)
        _changed()
    except OSError as e:
        print("log write error:", e)
        log_full = True
        _blink_warning(times=5, on_ms=60, off_ms=60, pause_ms=0)


def _blank_line(line):
    """Write spaces over one row in the log file. True if the row was there.

    The search goes from the end of the file to its start in parts of 1 KB:
    a row that the dashboard shows is near the end.
    """
    pat = b"\n" + line.encode()
    n = len(pat)
    try:
        f = open(LOG_FILE, "r+b")
    except OSError:
        return False
    try:
        f.seek(0, 2)
        end = f.tell()
        pos = end
        while pos > 0:
            start = max(0, pos - 1024)
            f.seek(start)
            buf = f.read(pos - start + n + 1)
            i = buf.rfind(pat)
            while i >= 0:
                # A full line: the next byte is a line end, or the file ends.
                nxt = buf[i + n:i + n + 1]
                if nxt == b"\n" or nxt == b"\r" or (not nxt and start + i + n == end):
                    f.seek(start + i + 1)
                    f.write(b" " * (n - 1))
                    return True
                i = buf.rfind(pat, 0, i + n - 1)
            pos = start
        return False
    finally:
        f.close()


def delete_rows(keys):
    """Delete rows of the log. Gives (rows deleted, True if a row stays).

    A key is "<block id>-<type>", for example "12-result". The line of the
    row in readings.csv becomes spaces, and the next start removes such
    lines from the file. Then the row goes out of the list in RAM. The text
    of the printout is deleted too, if no other row is from that printout.

    The file system needs a free block to change a file. If the flash is
    full, the line cannot change. The row then stays: a row that is only out
    of the list in RAM comes back at the next start.
    """
    col = CSV_FIELDS.index("block_id")
    count = 0
    stays = False
    gone = []       # the block ids of the deleted rows
    for i in range(len(sessions) - 1, -1, -1):
        parts = sessions[i].split(",")
        bid = parts[col] if len(parts) > col else ""
        if bid + "-" + parts[0] in keys:
            try:
                _blank_line(sessions[i])
            except OSError as e:
                print("delete: the log file did not change:", e)
                stays = True
                continue
            sessions.pop(i)
            gone.append(bid)
            count += 1
    if count:
        # A calibration and a result can come from one printout. Its text
        # stays while one of the two rows is there.
        for line in sessions:
            parts = line.split(",")
            if len(parts) > col and parts[col] in gone:
                gone = [bid for bid in gone if bid != parts[col]]
        for bid in gone:
            if bid.isdigit():
                _delete_text(int(bid))
        _changed()
        gc.collect()
    return count, stays


def clear_log():
    """Delete all rows and all stored printout texts."""
    global log_full
    sessions.clear()
    log_full = False
    _ram_text.clear()
    names = [LOG_FILE, LOG_TMP, TEXT_FILE, TEXT_OLD]
    try:
        # Text files of firmware v1.0.0 that the start did not move to the store.
        names.extend([name for name in uos.listdir("/") if _is_v100_text(name)])
    except OSError:
        pass
    for name in names:
        try:
            uos.remove(name)
        except OSError:
            pass
    # Read the state of the store from the flash: no texts, and the ids
    # start at 0 again. If a file of the store could not be removed, its
    # texts stay known, and no new printout gets one of their ids.
    load_raw_blocks()
    _changed()


# ---------------------------------------------------------------------------
# Stored printout texts (for View and Reprint)
# ---------------------------------------------------------------------------
#
# The text of each printout (its lines as the gauge sent them) goes to the
# end of one file, texts.bin. When that file holds TEXTS_PER_FILE texts, it
# gets the name texts_old.bin and a new texts.bin starts. The texts_old.bin
# before it goes off the flash. So the flash always has the newest
# TEXTS_PER_FILE texts, and at most two times as many.
#
# One file for many texts saves flash. A file above 128 bytes uses whole
# blocks of 4 KB, also when the printout has only 400 bytes.
#
# A record in the file is a head line of 16 bytes, then the text:
#     T00000012 00431\n    the text of printout 12 follows, 431 bytes
#     D00000012 00000\n    the text of printout 12 is deleted
#
# A file only grows at its end. A change in the middle of a file is slow on
# the file system of the Pico (it writes the rest of the file again), and
# the capture of the gauge waits during a write. So a delete adds a "D" line
# to the file of the text and does not touch the text. The text goes off the
# flash with its file.

def text_ids():
    """The ids of the printouts whose text is on flash."""
    return _texts[0] + _texts[1]


def _read_head(f):
    """Read the head line of the next record in a file of the store.

    Gives (kind, id, length of the text). Gives None if no good head line
    follows: the end of the file, or damage.
    """
    if f.readinto(_rec) != 16 or _rec[9] != 32 or _rec[15] != 10:
        return None
    kind = _rec[0]
    if kind != 84 and kind != 68:       # "T" and "D"
        return None
    bid = n = 0
    for i in range(1, 15):
        if i != 9:
            digit = _rec[i] - 48
            if digit < 0 or digit > 9:
                return None
            if i < 9:
                bid = bid * 10 + digit
            else:
                n = n * 10 + digit
    return kind, bid, n


def _list_texts(name):
    """Read all head lines of one file of the store.

    Gives the ids of its texts (not the deleted ones), the number of its
    text records, its largest id, and False if the file has damage.
    """
    ids = []
    count = 0
    top = -1
    good = True
    try:
        f = open(name, "rb")
    except OSError:
        return ids, count, top, good
    try:
        f.seek(0, 2)
        size = f.tell()
        pos = 0
        while pos < size:
            f.seek(pos)
            h = _read_head(f)
            if h is None or pos + 16 + h[2] > size:
                good = False
                break
            if h[1] > top:
                top = h[1]
            if h[0] == 84:
                count += 1
                if h[1] not in ids:
                    ids.append(h[1])
            elif h[1] in ids:
                ids.remove(h[1])
            pos += 16 + h[2]
    finally:
        f.close()
    return ids, count, top, good


def load_raw_blocks():
    """Read the state of the text store from the flash.

    For the start, and after "Clear log".
    """
    global _text_count, _next_block_id
    try:
        old = _list_texts(TEXT_OLD)
        new = _list_texts(TEXT_FILE)
        _texts[0] = old[0]
        _texts[1] = new[0]
        # A file with damage gets no more texts: a text behind the damage
        # could not be found again. The next text then starts a new file.
        _text_count = new[1] if new[3] else TEXTS_PER_FILE
        # A new printout never gets an id that is in the store, also not the
        # id of a deleted text.
        _next_block_id = max(old[2], new[2]) + 1
        # A row can have an id with no text (the flash was full, or the text
        # is gone). Never give such an id to a new printout.
        col = CSV_FIELDS.index("block_id")
        for line in sessions:
            parts = line.split(",")
            if len(parts) > col and parts[col].isdigit() and len(parts[col]) < 9 and int(parts[col]) >= _next_block_id:
                _next_block_id = int(parts[col]) + 1
        _move_v100_texts()
        print("loaded", len(_texts[0]) + len(_texts[1]), "printout texts from flash")
    except Exception as e:
        print("load_raw_blocks error:", e)


def _move_v100_texts():
    """Move the texts of firmware v1.0.0 to the store.

    That firmware has one file for each text, raw_<id>.bin. This runs at the
    first start after an update from v1.0.0.
    """
    global _next_block_id
    found = []
    for name in uos.listdir("/"):
        if _is_v100_text(name) and name[4:-4].isdigit() and len(name) < 17:
            found.append((int(name[4:-4]), name))
    if not found:
        return
    found.sort()
    if found[-1][0] >= _next_block_id:
        _next_block_id = found[-1][0] + 1
    moved = 0
    for bid, name in found:
        if bid not in _texts[0] and bid not in _texts[1]:
            try:
                with open(name, "rb") as f:
                    raw = f.read(min(uos.stat(name)[6], TEXT_MAX))
            except Exception as e:
                print("text file", name, "not moved:", e)
                continue
            if not save_raw_block(bid, raw):
                if uos.statvfs("/")[3] > 3:
                    break       # not a full flash: stop. The next start tries again.
                # The flash is full. The file of this text gives a free block,
                # so remove it first. If the write fails again, the text is lost.
                uos.remove(name)
                if save_raw_block(bid, raw):
                    moved += 1
                continue
            moved += 1
        # The text is in the store (also after a move that a power cut stopped).
        uos.remove(name)
    _changed()
    gc.collect()
    print("moved", moved, "printout texts of firmware v1.0.0 to", TEXT_FILE)


def _next_text_file():
    """texts.bin is full: it becomes texts_old.bin, and a new texts.bin starts."""
    global _text_count
    try:
        uos.rename(TEXT_FILE, TEXT_OLD)     # this takes the place of the old file
    except OSError:
        # A file system that does not put a file in the place of another one.
        try:
            uos.remove(TEXT_OLD)
        except OSError:
            pass
        try:
            uos.rename(TEXT_FILE, TEXT_OLD)
        except OSError:
            return      # texts.bin stays as it is, and it gets the next text too
    _texts[0] = _texts[1]
    _texts[1] = []
    _text_count = 0


def save_raw_block(block_id, raw_bytes):
    """Put the text of one printout in the store. True if it is on flash."""
    global _text_count
    try:
        head = "T{:08d} {:05d}\n".format(block_id, len(raw_bytes)).encode()
        if len(head) != 16:
            return False        # the id or the text is too large for a head line
        if _text_count >= TEXTS_PER_FILE:
            _next_text_file()
        # If the flash is full, a write fails. The file system then keeps the
        # file as it was: no part of the record stays in it.
        with open(TEXT_FILE, "ab") as f:
            f.write(head)
            f.write(raw_bytes)
        _text_count += 1
        _texts[1].append(block_id)
        _changed()
        return True
    except Exception as e:
        print("raw block save error:", e)
        return False


def get_raw_block(block_id):
    """The text of a printout, from flash or from RAM. None if it is gone."""
    text = _ram_text.get(block_id)
    if text is not None:
        return text
    for k in (1, 0):
        if block_id in _texts[k]:
            try:
                f = open(_TEXT_NAMES[k], "rb")
            except OSError:
                continue
            try:
                pos = 0
                while True:
                    h = _read_head(f)
                    if h is None:
                        break
                    if h[0] == 84 and h[1] == block_id:
                        return f.read(h[2])
                    pos += 16 + h[2]
                    f.seek(pos)
            except OSError:
                pass
            finally:
                f.close()
    return None


def _delete_text(block_id):
    """Take the text of one printout out of the store."""
    if block_id in _ram_text:
        del _ram_text[block_id]
    for k in (0, 1):
        if block_id in _texts[k]:
            _texts[k].remove(block_id)
            try:
                mark = "D{:08d} 00000\n".format(block_id).encode()
                with open(_TEXT_NAMES[k], "ab") as f:
                    f.write(mark)
            except OSError as e:
                # The flash is full. The text is out of the list in RAM, and
                # no row shows it. The next start lists it again.
                print("delete: the text store did not change:", e)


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
    if not saved and bid not in _ram_text:
        # Flash is full: keep the text of the newest printouts in RAM.
        _ram_text[bid] = raw_bytes
        if len(_ram_text) > MAX_RAM_TEXT:
            del _ram_text[min(_ram_text)]
    line = _session_to_csv(row)
    sessions.append(line)
    if len(sessions) > MAX_SESSIONS:
        sessions.pop(0)
    append_log(line)


def log_block(lines, raw_bytes, dashed, head=0):
    """File one captured printout.

    The reader module reads it and gives the rows. A printout can hold a
    calibration and a result, which gives two rows. Nothing is dropped: a
    printout of no known type is filed as type "other", and its text stays
    available for a reprint.
    """
    global _ctx, _ctx_ms, capture_errors, last_error
    import utime
    if not lines:
        return
    # The text goes to flash first. It is safe even if the parser fails.
    bid = _alloc_block_id()
    saved = save_raw_block(bid, raw_bytes)
    now = utime.ticks_ms()
    try:
        rows = _reader().parse(lines, dashed, head)
        for row in rows:
            if row.get("project_number"):
                _ctx = {"project_number": row["project_number"]}
                if row.get("serial_number"):
                    _ctx["serial_number"] = row["serial_number"]
                _ctx_ms = now
            elif (row.get("type") == "result" and _ctx
                  and utime.ticks_diff(now, _ctx_ms) < CTX_MAX_MS):
                for k in _ctx:
                    if not row.get(k):
                        row[k] = _ctx[k]
                _ctx_ms = now
    except Exception as e:
        # A printout the parser cannot read still gets a row on the dashboard.
        capture_errors += 1
        last_error = "parse: " + repr(e)
        print("capture error:", last_error)
        rows = [{"type": "other", "note": lines[0].strip("* ")[:40]}]

    for row in rows:
        _store(row, bid, saved, raw_bytes)


# ---------------------------------------------------------------------------
# UART capture loop
# ---------------------------------------------------------------------------

BLOCK_TIMEOUT_MS = 3000   # this much silence ends a printout
MAX_LINE = 200            # a longer run with no line end is cut into a line
MAX_BLOCK = 4096          # a longer printout is filed in parts (RAM limit)
TEXT_MAX = MAX_BLOCK + 512    # a longer text of firmware v1.0.0 is cut to this (RAM limit)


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


def _finish(lines, raw, dashed, head=0):
    """Log a printout. An error here must not stop the capture loop."""
    global capture_errors, last_error
    try:
        log_block(lines, raw, dashed, head)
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
    star_n = 0          # lines of stars in the open printout
    head = 0            # text lines between its first two lines of stars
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
                    star_n = head = 0
                elif stars and after_stars and lines:
                    # Two star lines in a row: the first one closed a
                    # printout and this one starts the next (a print job
                    # with several calibrations, or a result header that
                    # follows a calibration).
                    _finish(lines, raw, False, head)
                    lines = []
                    raw = b""
                    star_n = head = 0

                raw += raw_line + b"\r\n"
                if dashes:
                    after_stars = False
                    # A dash line ends one sample record. In other printouts
                    # (stat test, calibration) it is only a separator, so go on.
                    if _reader().is_record(lines, head):
                        _finish(lines, raw, True, head)
                        lines = []
                        raw = b""
                        in_block = False
                elif stars:
                    after_stars = True
                    # The lines between the first two star lines are the
                    # header box. It gives the printout its title.
                    star_n += 1
                    if star_n == 1 and lines:
                        star_n = 3      # the printout did not start with stars
                    elif star_n == 2:
                        head = len(lines)
                elif text:
                    after_stars = False
                    lines.append(text)

                if in_block and len(raw) > MAX_BLOCK:
                    _finish(lines, raw, False, head)
                    lines = []
                    raw = b""
                    in_block = False

            # No end marker: silence ends the printout.
            if in_block and quiet:
                _finish(lines, raw, False, head)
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
    # web.py needs this module, to read its lists and its settings. The Pico
    # runs this file as the start script, so the module has the name __main__
    # and not "main". "import main" would run the file a second time and
    # keep a second copy of all its code in RAM.
    if __name__ == "__main__":
        import __main__ as _self
    else:
        import main as _self
    import web
    _self._reader()
    for name in ("dashboard.html", "settings.html"):
        try:
            uos.stat(name)
        except OSError:
            print("WARNING:", name, "is not on the Pico. Copy it with the other firmware files.")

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
