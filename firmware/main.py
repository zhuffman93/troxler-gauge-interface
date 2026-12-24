import binascii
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
LOG_FILE = "readings.csv"       # the open part of the log: a new row goes to its end
LOG_TMP = "readings.tmp"        # a file that older firmware can leave behind
LOG_PART_BYTES = 32700          # readings.csv is closed at this size (8 blocks of flash)
_log_first = 1     # the number of the oldest closed part of the log on flash
_log_last = 0      # the number of the newest closed part. No closed part: below _log_first
_log_size = -1     # the bytes in readings.csv. -1: not read from the flash yet

# The text store: the text of each printout whose row is in the log, for View
# and Reprint. See "Stored printout texts" below.
TEXT_FILE = "texts.bin"         # the open part of the store: a new text goes to its end
TEXT_PART_BYTES = 60000         # the open parts are also closed when texts.bin has this size
SHAPES_MAX = 250                # the shapes of one part: a shape number is one byte,
SHAPES_MAX_BYTES = 4000         # and the shapes of the open part are in RAM
PACK_MAX = 2000                 # a longer text is stored as it is: the packing needs RAM
TEXT_IDS_MAX = 120
_shapes = []       # the shapes of texts.bin, by their numbers (see printouts.pack)
_shape_bytes = 0   # the bytes of these shapes
_text_size = 0     # the bytes in texts.bin
_text_first = -1   # the id of the first text in texts.bin. -1: it has no text
_text_firsts = []  # (part number, id of its first text) for each closed part of the store, oldest first
_text_ids = []     # ids of the newest texts on flash, for the buttons of the dashboard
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
# The largest file that needs no block of its own. MicroPython on the Pico
# mounts its file system (LittleFS) with a program size of 256 bytes. The
# cache is then 1024 bytes, and the limit is an eighth of a block: 512 bytes.
INLINE_MAX = 512


def _file_blocks(size, bs):
    """The blocks of flash that a file of this size uses (above INLINE_MAX).

    LittleFS keeps block numbers in a file: none in its first block, and 1
    to a few in each block behind it. So m blocks hold 8 * (m - 1) bytes
    less than m * bs, plus 4 bytes for each 1 in the binary form of m - 1.
    """
    m = (size + bs - 1) // bs
    if m * bs - 8 * (m - 1) + 4 * bin(m - 1).count("1") < size:
        m += 1
    return m


def _is_v100_text(name):
    """True for a text file of firmware v1.0.0: raw_<id>.bin, one for each printout."""
    return name.startswith("raw_") and name.endswith(".bin")


def _is_text_file(name):
    """True for a file of the text store: texts.bin and the closed parts texts_<n>.bin."""
    return name == TEXT_FILE or (name.startswith("texts_") and name.endswith(".bin"))


def storage():
    """The flash space of the readings: (bytes used, bytes in total).

    Only the log and the stored printout texts count as used. The total is
    that space plus the free space, so the firmware files are in neither
    figure. A file needs whole blocks of flash: a file of 600 bytes uses one
    block of 4 KB. Only a file of 512 bytes or less needs no block: the file
    system of the Pico keeps such a file in the block of its folder.
    """
    global _storage
    if _storage is None:
        try:
            st = uos.statvfs("/")
            bs = st[0]
            used = 0
            for entry in uos.ilistdir("/"):
                name = entry[0]
                if _is_log_file(name) or _is_text_file(name) or _is_v100_text(name):
                    size = entry[3] if len(entry) > 3 else uos.stat(name)[6]
                    used += size if size <= INLINE_MAX else _file_blocks(size, bs) * bs
            _storage = (used, used + bs * st[3])
        except OSError:
            return (0, 0)
    return _storage


def _changed():
    """A file of the readings changed: storage() must count again."""
    global _storage
    _storage = None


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


# The log is a sequence of files (parts). A new row goes to the end of the
# open part, readings.csv. When that file has LOG_PART_BYTES, it gets the name
# readings_<n>.csv, with a number that goes up, and a new readings.csv starts.
# When the flash is full, the firmware removes the closed part with the
# lowest number: these are the oldest rows. So there is always space for a
# new row.
#
# No part is written again. The file system of the Pico cannot take rows
# off the start of a file: it would write all of the file again, and the
# capture of the gauge waits during a write.
#
# The text store has parts with the same numbers: texts.bin holds the texts
# of the rows in readings.csv, and texts_<n>.bin those of readings_<n>.csv.
# The two open files are closed together (_close_parts), and the two files of
# the oldest part go off the flash together.

def _is_log_file(name):
    return name == LOG_FILE or name == LOG_TMP or (name.startswith("readings_") and name.endswith(".csv"))


def _part_name(n):
    """The file of part n of the log. A number above the closed parts is the open part."""
    return LOG_FILE if n > _log_last else "readings_{}.csv".format(n)


def _find_log_parts():
    """Read from the flash which parts of the log are there."""
    global _log_first, _log_last, _log_size
    first = last = 0
    try:
        for name in uos.listdir("/"):
            if name.startswith("readings_") and name.endswith(".csv") and name[9:-4].isdigit():
                n = int(name[9:-4])
                if n > last:
                    last = n
                if first == 0 or n < first:
                    first = n
    except OSError:
        pass
    _log_first = first or 1
    _log_last = last
    try:
        _log_size = uos.stat(LOG_FILE)[6]
    except OSError:
        _log_size = 0


def _close_log_part():
    """readings.csv becomes the next closed part. The next row starts a new readings.csv."""
    global _log_last, _log_size
    try:
        uos.rename(LOG_FILE, "readings_{}.csv".format(_log_last + 1))
    except OSError:
        return      # readings.csv stays open and gets the next row too
    _log_last += 1
    _log_size = 0


def _close_parts():
    """The open parts are full: readings.csv and texts.bin get the next number.

    The log file gets its name first. If the power goes off before texts.bin
    has its name, the next start gives it (_fix_text_parts).
    """
    global _text_size, _text_first, _shape_bytes
    n = _log_last + 1
    _close_log_part()
    if _log_last != n:
        return          # readings.csv stays open, so texts.bin stays open too
    try:
        uos.rename(TEXT_FILE, "texts_{}.bin".format(n))
    except OSError:
        return          # this part has no texts.bin, or the file stays open
    if _text_first >= 0:
        _text_firsts.append((n, _text_first))
    del _shapes[:]
    _shape_bytes = 0
    _text_size = 0
    _text_first = -1


def _fit_parts(rows, text_bytes):
    """Close the open parts if a printout with this many rows and this text does not fit.

    A printout then has its text and its rows in parts with the same number.
    """
    if _log_size > 0 and (_log_size + 400 * rows >= LOG_PART_BYTES
                          or _text_size + text_bytes + 400 >= TEXT_PART_BYTES):
        _close_parts()


def _drop_oldest_part():
    """Remove the oldest closed part: its rows and their texts. False if there is none to remove.

    The newest closed part always stays: it can hold rows that the dashboard
    shows.
    """
    global _log_first
    if _log_first >= _log_last:
        return False
    names = ["readings_{}.csv".format(_log_first), "texts_{}.bin".format(_log_first)]
    while _text_firsts and _text_firsts[0][0] <= _log_first:
        n = _text_firsts.pop(0)[0]
        if n < _log_first:
            names.append("texts_{}.bin".format(n))      # texts from before the log had parts
    for name in names:
        try:
            uos.remove(name)
        except OSError:
            pass
    _log_first += 1
    _changed()
    print("the flash is full: the oldest part of the log and its texts are removed")
    return True


def _freed_space(e):
    """A write failed with the error e. True if the flash was full and an old part of the log is now removed."""
    return bool(e.args) and e.args[0] == 28 and _drop_oldest_part()


def _read_part(name, want):
    """The newest rows of one part of the log, at most `want` of them.

    Also gives True if the part has the header line of older firmware. The
    file is read line by line: it can be much larger than the RAM.
    """
    keep = []
    other_header = False
    first = True
    try:
        with open(name, "r") as f:
            while True:
                raw = f.readline()
                if not raw:
                    break
                line = raw.strip()
                if first:
                    first = False
                    other_header = line.startswith("type,") and line != CSV_HEADER
                if not line or line.startswith("type,") or line.count(",") < 2:
                    continue  # a deleted row (spaces), the header, a damaged line
                keep.append(line)
                if len(keep) > want:
                    keep.pop(0)
    except Exception:
        pass  # file missing or damaged: use the rows that were read
    return keep, other_header


def load_log():
    """Read the newest rows of the log from flash into the sessions list.

    Only the newest MAX_SESSIONS rows stay in RAM. They are in the open part
    and, if that has fewer rows, in the closed parts before it.
    """
    # A file that firmware before the log had parts can leave behind.
    try:
        uos.stat(LOG_FILE)
    except OSError:
        try:
            uos.rename(LOG_TMP, LOG_FILE)
        except OSError:
            pass
    try:
        uos.remove(LOG_TMP)
    except OSError:
        pass
    _find_log_parts()
    keep = []
    other_header = False
    n = _log_last + 1
    while len(keep) < MAX_SESSIONS and n >= _log_first:
        rows, other = _read_part(_part_name(n), MAX_SESSIONS - len(keep))
        if n > _log_last:
            other_header = other
        keep = rows + keep
        n -= 1
    sessions.extend(keep)
    if other_header:
        # The open part is from older firmware, with other columns. Close it:
        # the rows of this firmware start a new file with their own header.
        _close_log_part()
    print("loaded", len(sessions), "readings from flash")


def append_log(line):
    """Append one row (a CSV line) to the log on flash."""
    global log_full, _log_size
    again = True
    while True:
        try:
            if _log_size < 0:
                _find_log_parts()
            if _log_size and _log_size + len(line) >= LOG_PART_BYTES:
                _close_parts()
            size = len(line) + 1
            with open(LOG_FILE, "a") as f:
                if not _log_size:
                    f.write(CSV_HEADER + "\n")
                    size += len(CSV_HEADER) + 1
                f.write(line + "\n")
            _log_size += size
            log_full = False
            _changed()
            return
        except OSError as e:
            if again and _freed_space(e):
                again = False
                continue
            print("log write error:", e)
            log_full = True
            _blink_warning(times=5, on_ms=60, off_ms=60, pause_ms=0)
            return


# The dashboard shows the log in pages. The newest page is the rows in RAM.
# An older page comes from the flash: read_rows() reads the lines at a place
# in the log. A place is a part number and a byte count in that part. It
# stays right while the gauge prints, because a part only grows at its end
# and never changes its number. So a page needs one small read, also when the
# log is large.

def _add_row(rows, raw, n, start):
    """Add one line of a part of the log to the rows of a page, if it is a row.

    A deleted row (spaces), a header line and a damaged line are not rows.
    """
    line = raw.strip()
    if line and len(raw) <= 1000 and not line.startswith(b"type,") and line.count(b",") >= 2:
        try:
            rows.append((line.decode(), n, start, start + len(raw)))
        except ValueError:
            pass        # bytes that are not text: damage


def read_rows(n, pos, back, want):
    """Rows of the log from flash, at most `want` of them.

    The place is byte `pos` of part `n`. A pos below 0 is the end of the
    part. back True: the rows before that place, the newest first. back
    False: the rows from that place on, the oldest first. A row is (the
    line, its part, the byte where it starts, the byte behind its line).
    """
    rows = []
    if n > _log_last + 1:
        if not back:
            return rows
        n = _log_last + 1
        pos = -1
    if n < _log_first:
        if back:
            return rows
        n = _log_first
        pos = 0
    while len(rows) < want and _log_first <= n <= _log_last + 1:
        try:
            f = open(_part_name(n), "rb")
        except OSError:
            f = None        # the open part has no row yet
        if f:
            try:
                f.seek(0, 2)
                size = f.tell()
                if pos < 0 or pos > size:
                    pos = size
                if back:
                    while pos > 0 and len(rows) < want:
                        # One piece of the file that ends at pos, and its lines from the last to the first.
                        start = max(0, pos - 1024)
                        f.seek(start)
                        buf = f.read(pos - start)
                        end = len(buf)
                        if pos < size and buf[-1:] != b"\n":
                            end = buf.rfind(b"\n") + 1      # pos is in a line: that line is not before pos
                        i = buf.find(b"\n") + 1 if start else 0     # the first line that starts in buf
                        if start and (not i or i >= end):
                            # No full line in this piece: a line that is too long for a row. Go on before it.
                            pos = start + end if 0 < end < len(buf) else start
                            continue
                        while end > i and len(rows) < want:
                            j = max(i, buf.rfind(b"\n", i, end - 1) + 1)
                            _add_row(rows, buf[j:end], n, start + j)
                            end = j
                        pos = start + i
                else:
                    if pos:
                        # A row starts behind a line end. If pos is in a line, the next line is the first one.
                        f.seek(pos - 1)
                        if f.read(1) != b"\n":
                            pos += len(f.readline())
                    else:
                        f.seek(0)
                    while len(rows) < want:
                        raw = f.readline()
                        if not raw:
                            break
                        _add_row(rows, raw, n, pos)
                        pos += len(raw)
            except (OSError, MemoryError):
                pass        # damage: go on with the next part
            finally:
                f.close()
        if back:
            n -= 1
            pos = -1
        else:
            n += 1
            pos = 0
    return rows


def _row_key(line):
    """The name of a row for the delete function: "<block id>-<type>"."""
    parts = line.split(",")
    col = CSV_FIELDS.index("block_id")
    return (parts[col] if len(parts) > col else "") + "-" + parts[0]


def _find_in(name, line):
    """The byte where a row starts in one part of the log. -1 if the row is not there.

    The search goes from the end of the file to its start in pieces of 1 KB.
    """
    pat = b"\n" + line.encode()
    n = len(pat)
    try:
        f = open(name, "rb")
    except OSError:
        return -1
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
                    return start + i + 1
                i = buf.rfind(pat, 0, i + n - 1)
            pos = start
        return -1
    finally:
        f.close()


def _find_line(line):
    """The place of a row in the log: (part, byte). None if the row is not there.

    This is for a row in RAM, and such a row is near the end of the log. So
    the search goes from the open part to older parts, and it stops after
    64 KB of log: the rows in RAM are much less than that.
    """
    n = _log_last + 1
    seen = 0
    while n >= _log_first and seen < 65536:
        name = _part_name(n)
        pos = _find_in(name, line)
        if pos >= 0:
            return n, pos
        try:
            seen += uos.stat(name)[6]
        except OSError:
            pass
        n -= 1
    return None


def _row_at(key):
    """The row that a key with a place names: (the line, (part, byte)). None if that row is not at the place."""
    try:
        name, place = key.split("@")
        n, pos = place.split(".")
        n = int(n)
        pos = int(pos)
    except ValueError:
        return None
    rows = read_rows(n, pos, False, 1)
    if rows and rows[0][1] == n and rows[0][2] == pos and _row_key(rows[0][0]) == name:
        return rows[0][0], (n, pos)
    return None


def _blank_at(n, pos, size):
    """Write spaces over a row of the log: `size` bytes from byte `pos` of part `n`."""
    if n >= _log_first:     # if not, the part is gone, and the row with it
        with open(_part_name(n), "r+b") as f:
            f.seek(pos)
            f.write(b" " * size)


def _row_beside(n, pos, bid):
    """True if the row before or the row behind a place in the log is from the printout `bid`.

    The rows of one printout are neighbours in the log.
    """
    col = CSV_FIELDS.index("block_id")
    for back in (True, False):
        rows = read_rows(n, pos, back, 1)
        if rows:
            parts = rows[0][0].split(",")
            if len(parts) > col and parts[col] == bid:
                return True
    return False


def delete_rows(keys):
    """Delete rows of the log. Gives (rows deleted, True if a row stays).

    A key is "<block id>-<type>", for example "12-result": a row in RAM. A
    row of an older page is not in RAM. Its key also has its place in the
    log: "12-result@3.4567" is the row that starts at byte 4567 of part 3.

    The line of the row in its file becomes spaces. Then the row goes out of
    the list in RAM. The text of the printout is deleted too, if no other row
    is from that printout.

    The file system needs a free block to change a file. If the flash is
    full, the oldest part of the log goes first. If there is no part to
    remove, the line cannot change. The row then stays: a row that is only
    out of the list in RAM comes back at the next start.
    """
    col = CSV_FIELDS.index("block_id")
    count = 0
    stays = False
    todo = []       # (the line of a row, its place in the log). False: the place is not known yet
    for key in keys:
        if "@" in key:
            row = _row_at(key)
            if row:
                todo.append(row)
    for i in range(len(sessions) - 1, -1, -1):
        if _row_key(sessions[i]) in keys:
            todo.append((sessions[i], False))
    gone = {}       # block id -> the place of a deleted row of that printout. None: the row was only in RAM
    for line, at in todo:
        try:
            if at is False:
                if line not in sessions:
                    continue        # a key with a place named the same row, and it is deleted
                at = _find_line(line)
            if at:
                size = len(line.encode())
                try:
                    _blank_at(at[0], at[1], size)
                except OSError as e:
                    if not _freed_space(e):
                        raise
                    _blank_at(at[0], at[1], size)
        except OSError as e:
            print("delete: the log file did not change:", e)
            stays = True
            continue
        if line in sessions:
            sessions.remove(line)
        parts = line.split(",")
        bid = parts[col] if len(parts) > col else ""
        if at or bid not in gone:
            gone[bid] = at
        count += 1
    if count:
        # A calibration and a result can come from one printout. Its text
        # stays while one of the two rows is there: in RAM, or beside the
        # deleted row in the log.
        for line in sessions:
            parts = line.split(",")
            if len(parts) > col:
                gone.pop(parts[col], None)
        for bid in gone:
            at = gone[bid]
            if bid.isdigit() and not (at and _row_beside(at[0], at[1], bid)):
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
    names = [TEXT_FILE]
    try:
        # All parts of the log and of the text store. And text files of
        # firmware v1.0.0 that the start did not move to the store.
        names.extend([name for name in uos.listdir("/")
                      if _is_log_file(name) or _is_text_file(name) or _is_v100_text(name)])
    except OSError:
        pass
    for name in names:
        try:
            uos.remove(name)
        except OSError:
            pass
    # Read the state from the flash: no parts of the log, no texts, and the
    # ids start at 0 again. If a file of the store could not be removed, its
    # texts stay known, and no new printout gets one of their ids.
    _find_log_parts()
    load_raw_blocks()
    _changed()


# ---------------------------------------------------------------------------
# Stored printout texts (for View and Reprint)
# ---------------------------------------------------------------------------
#
# The store keeps the text of each printout whose row is in the log: the
# lines as the gauge sent them, each with CR and LF at its end.
#
# A file of the store is a sequence of records. A record is a head line of 16
# bytes, then its bytes:
#     C00000012 00051\n    the text of printout 12, packed (51 bytes follow)
#     R00000012 00435\n    the text of printout 12 as it is
#     S00000003 00028\n    shape 3 of this file, for its packed texts
#     D00000012 00000\n    the text of printout 12 is deleted
#     T00000012 00431\n    a text from older firmware, as it is and with no CRC
# The bytes of a "C" and of an "R" record start with the CRC-32 of the text.
#
# A packed text is the same text in fewer bytes, as a file in a ZIP archive.
# It is not a printout made new from values: printouts.pack() keeps each
# byte. Three checks make sure that View and Reprint show the text of the
# gauge and no other text:
#   1. Before a packed text goes to flash, save_raw_block() unpacks it and
#      compares it with the text of the gauge. If one byte differs, the text
#      is stored as it is ("R").
#   2. A record starts with the CRC-32 of the text of the gauge.
#      get_raw_block() gives no text if the text that it read, or that it
#      unpacked, has another CRC.
#   3. A text that pack() cannot keep byte for byte is stored as it is.
#
# A file only grows at its end. A change in the middle of a file is slow on
# the file system of the Pico (it writes the rest of the file again), and the
# capture of the gauge waits during a write. So a delete adds a "D" line to
# the file of the text and does not touch the text.

def text_ids():
    """The ids of the newest printouts whose text is on flash (at most TEXT_IDS_MAX)."""
    return _text_ids


def _text_name(n):
    """The file of part n of the store. A number above the closed parts is the open part."""
    return TEXT_FILE if n > _log_last else "texts_{}.bin".format(n)


def _text_part(block_id):
    """The number of the part of the store that can hold the text of a printout. -1: none."""
    if _text_first >= 0 and block_id >= _text_first:
        return _log_last + 1
    n = -1
    for part in _text_firsts:
        if part[1] <= block_id:
            n = part[0]
    return n


def _read_head(f):
    """Read the head line of the next record in a file of the store.

    Gives (kind, id, length of the record). Gives None if no good head line
    follows: the end of the file, or damage.
    """
    if f.readinto(_rec) != 16 or _rec[9] != 32 or _rec[15] != 10:
        return None
    kind = _rec[0]
    if kind != 67 and kind != 82 and kind != 83 and kind != 68 and kind != 84:  # "C", "R", "S", "D", "T"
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


def _list_texts(name, shapes=None):
    """Read all head lines of one file of the store.

    Gives (the ids of its texts that are not deleted, its largest id, the id
    of its first text, the bytes of its good records, False if it has
    damage). If shapes is a list, the shapes of the file are added to it.
    """
    ids = []
    top = first = -1
    pos = 0
    good = True
    try:
        f = open(name, "rb")
    except OSError:
        return ids, top, first, pos, good
    try:
        f.seek(0, 2)
        size = f.tell()
        count = 0       # shapes in the file
        while pos < size:
            f.seek(pos)
            h = _read_head(f)
            if h is None or pos + 16 + h[2] > size or (h[0] == 83 and h[1] != count):
                good = False
                break
            if h[0] == 83:
                count += 1
                if shapes is not None:
                    shapes.append(f.read(h[2]))
            else:
                if h[1] > top:
                    top = h[1]
                if h[0] == 68:
                    if h[1] in ids:
                        ids.remove(h[1])
                else:
                    if first < 0:
                        first = h[1]
                    if h[1] not in ids:
                        ids.append(h[1])
            pos += 16 + h[2]
    finally:
        f.close()
    return ids, top, first, pos, good


def _first_text(name):
    """The id of the first text in a file of the store. -1 if it has no text."""
    try:
        f = open(name, "rb")
    except OSError:
        return -1
    try:
        pos = 0
        while True:
            f.seek(pos)
            h = _read_head(f)
            if h is None:
                return -1
            if h[0] != 83 and h[0] != 68:
                return h[1]
            pos += 16 + h[2]
    finally:
        f.close()


def _fix_text_parts():
    """Give the files of the store the names that this firmware uses. For the start."""
    # Firmware before the store had parts kept the texts before those of
    # texts.bin in texts_old.bin. It becomes a closed part.
    for n in (_log_last, 0):
        name = "texts_{}.bin".format(n)
        try:
            uos.stat("texts_old.bin")
        except OSError:
            break
        try:
            uos.stat(name)      # this number has a file
        except OSError:
            try:
                uos.rename("texts_old.bin", name)
            except OSError:
                pass
    # The power went off in _close_parts(): readings.csv has its number, but
    # texts.bin not yet.
    if _log_last >= _log_first and _log_size <= 0:
        name = "texts_{}.bin".format(_log_last)
        try:
            uos.stat(name)
        except OSError:
            try:
                uos.rename(TEXT_FILE, name)
            except OSError:
                pass


def load_raw_blocks():
    """Read the state of the text store from the flash.

    For the start (after load_log), and after "Clear log".
    """
    global _shapes, _shape_bytes, _text_size, _text_first, _text_ids, _next_block_id
    try:
        _fix_text_parts()
        del _text_firsts[:]
        numbers = []
        for name in uos.listdir("/"):
            if name.startswith("texts_") and name.endswith(".bin") and name[6:-4].isdigit():
                numbers.append(int(name[6:-4]))
        numbers.sort()
        # The lowest id of a row in RAM: the dashboard shows these rows, so
        # their texts must be in the list of ids.
        col = CSV_FIELDS.index("block_id")
        low = 100000000
        for line in sessions:
            parts = line.split(",")
            if len(parts) > col and parts[col].isdigit() and int(parts[col]) < low:
                low = int(parts[col])
        ids = []
        top = -1
        full = True
        for n in reversed(numbers):
            name = "texts_{}.bin".format(n)
            if full:
                # The newest closed part: all of its head lines. It has the
                # largest id if the open part is empty. Then older parts, as
                # long as they can hold texts of rows in RAM.
                part = _list_texts(name)
                ids = part[0] + ids
                if part[1] > top:
                    top = part[1]
                first = part[2]
                full = first > low
            else:
                first = _first_text(name)
            if first >= 0:
                _text_firsts.insert(0, (n, first))
        shapes = []
        part = _list_texts(TEXT_FILE, shapes)
        _shapes = shapes
        _shape_bytes = 0
        for shape in shapes:
            _shape_bytes += len(shape)
        _text_first = part[2]
        # A file with damage gets no more texts: a text behind the damage
        # could not be found again. The next printout then closes the parts.
        _text_size = part[3] if part[4] else TEXT_PART_BYTES
        ids = ids + part[0]
        _text_ids = ids[-TEXT_IDS_MAX:]
        # A new printout never gets an id that is in the store, also not the
        # id of a deleted text.
        _next_block_id = max(top, part[1]) + 1
        # A row can have an id with no text (the flash was full, or the text
        # is gone). Never give such an id to a new printout.
        for line in sessions:
            parts = line.split(",")
            if len(parts) > col and parts[col].isdigit() and len(parts[col]) < 9 and int(parts[col]) >= _next_block_id:
                _next_block_id = int(parts[col]) + 1
        _move_v100_texts()
        print("the text store has", len(_text_firsts), "closed parts,", len(_shapes), "shapes in the open part")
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
        if bid not in _text_ids:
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


def save_raw_block(block_id, raw_bytes):
    """Put the text of one printout in the store. True if it is on flash.

    The text is stored packed, if the packed text gives back each byte of
    raw_bytes. If not, it is stored as it is.
    """
    global _text_size, _text_first, _shape_bytes
    again = True
    while True:
        try:
            if block_id < 0 or block_id > 99999999 or len(raw_bytes) > 99995:
                return False        # the id or the text is too large for a head line
            out = []                # the records to write, in pieces
            new = ()                # the new shapes of this text
            packed = None
            if len(raw_bytes) <= PACK_MAX:
                try:
                    packed = _reader().pack(raw_bytes, _shapes, SHAPES_MAX - len(_shapes))
                    if packed:
                        new = packed[1]
                        size = _shape_bytes
                        for shape in new:
                            size += len(shape)
                        # The check: the packed text must give back the text of the gauge.
                        if size > SHAPES_MAX_BYTES or _reader().unpack(packed[0], _shapes + new) != raw_bytes:
                            packed = None
                except Exception as e:
                    # No RAM for the packing, or a fault in it: store the text as it is.
                    print("text", block_id, "not packed:", e)
                    packed = None
                if not packed:
                    new = ()
            if packed:
                n = len(_shapes)
                for shape in new:
                    out.append("S{:08d} {:05d}\n".format(n, len(shape)).encode())
                    out.append(shape)
                    n += 1
                out.append("C{:08d} {:05d}\n".format(block_id, len(packed[0]) + 4).encode())
                out.append((binascii.crc32(raw_bytes) & 0xFFFFFFFF).to_bytes(4, "little"))
                out.append(packed[0])
            else:
                out.append("R{:08d} {:05d}\n".format(block_id, len(raw_bytes) + 4).encode())
                out.append((binascii.crc32(raw_bytes) & 0xFFFFFFFF).to_bytes(4, "little"))
                out.append(raw_bytes)
            # If the flash is full, a write fails. The file system then keeps
            # the file as it was: no part of the records stays in it.
            with open(TEXT_FILE, "ab") as f:
                for piece in out:
                    f.write(piece)
            for piece in out:
                _text_size += len(piece)
            for shape in new:
                _shapes.append(shape)
                _shape_bytes += len(shape)
            if _text_first < 0:
                _text_first = block_id
            _text_ids.append(block_id)
            if len(_text_ids) > TEXT_IDS_MAX:
                _text_ids.pop(0)
            _changed()
            return True
        except Exception as e:
            if again and isinstance(e, OSError) and _freed_space(e):
                again = False       # the oldest part gave space: try one more time
                continue
            print("raw block save error:", e)
            return False


def get_raw_block(block_id):
    """The text of a printout, from flash or from RAM. None if it is gone.

    A packed text is unpacked. It is given only if it has the CRC-32 of the
    text that the gauge sent.
    """
    text = _ram_text.get(block_id)
    if text is not None:
        return text
    n = _text_part(block_id)
    if n < 0:
        return None
    try:
        f = open(_text_name(n), "rb")
    except OSError:
        return None
    try:
        found = None
        places = None if n > _log_last else []      # a closed part: where its shapes are
        f.seek(0, 2)
        size = f.tell()
        pos = 0
        while pos < size:
            f.seek(pos)
            h = _read_head(f)
            if h is None or pos + 16 + h[2] > size:
                break               # the end of the records, or damage: no record behind it counts
            if h[0] == 83:
                if places is not None:
                    places.append(pos)
            elif h[1] == block_id:
                found = None if h[0] == 68 else (h[0], pos + 16, h[2])
            pos += 16 + h[2]
        if found is None:
            return None
        f.seek(found[1])
        data = f.read(found[2])
        if found[0] == 84:
            return data         # a text from older firmware: as it is, it has no CRC
        if found[0] == 82:
            text = data[4:]     # stored as it is
        else:
            if places is None:
                shapes = _shapes
            else:
                # Read the shapes that this text uses.
                shapes = [None] * len(places)
                for i in data[5:5 + data[4]]:
                    if shapes[i] is None:
                        f.seek(places[i])
                        shapes[i] = f.read(_read_head(f)[2])
            text = _reader().unpack(data[4:], shapes)
        # The check: this must be the text that the gauge sent.
        if text is None or binascii.crc32(text) & 0xFFFFFFFF != int.from_bytes(data[:4], "little"):
            return None
        return text
    except Exception as e:
        print("text", block_id, "not read:", e)
        return None
    finally:
        f.close()


def texts_on_flash(ids):
    """Which of these printouts have their text in the store: a set of ids.

    For a page of older rows: text_ids() has only the newest texts. Each part
    of the store that can hold one of the texts is read one time, its head
    lines only.
    """
    have = set()
    parts = {}      # part of the store -> the ids whose text can be in it
    for bid in ids:
        n = _text_part(bid)
        if n >= 0:
            parts.setdefault(n, []).append(bid)
    for n in parts:
        want = parts[n]
        try:
            f = open(_text_name(n), "rb")
        except OSError:
            continue
        try:
            f.seek(0, 2)
            size = f.tell()
            pos = 0
            while pos < size:
                f.seek(pos)
                h = _read_head(f)
                if h is None or pos + 16 + h[2] > size:
                    break               # the end of the records, or damage: as in get_raw_block()
                if h[0] != 83 and h[1] in want:
                    if h[0] == 68:
                        have.discard(h[1])
                    else:
                        have.add(h[1])
                pos += 16 + h[2]
        except OSError:
            pass
        finally:
            f.close()
    return have


def _delete_text(block_id):
    """Take the text of one printout out of the store."""
    global _text_size
    if block_id in _ram_text:
        del _ram_text[block_id]
    if block_id in _text_ids:
        _text_ids.remove(block_id)
    mark = "D{:08d} 00000\n".format(block_id).encode()
    again = True
    while True:
        n = _text_part(block_id)
        if n < 0:
            return
        try:
            with open(_text_name(n), "ab") as f:
                f.write(mark)
            if n > _log_last:
                _text_size += 16
            return
        except OSError as e:
            if again and _freed_space(e):
                again = False
                continue
            # The flash is full, and there is no part to remove. No row
            # shows this text, but the next start finds it again.
            print("delete: the text store did not change:", e)
            return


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
    bid = _alloc_block_id()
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

    # The text goes to flash before its rows, also if the parser failed.
    _fit_parts(len(rows), len(raw_bytes))
    saved = save_raw_block(bid, raw_bytes)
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
    # web.py needs this module, to read its lists and its settings. An import
    # of this file by its name would run the file a second time and keep a
    # second copy of all its code in RAM. So take the module that runs now.
    # As the start script it has the name __main__. As a compiled file it has
    # the name of that file (see start()).
    if __name__ == "__main__":
        import __main__ as _self
    else:
        import sys
        _self = sys.modules[__name__]
    import web
    _self._reader()
    for name in ("dashboard.html", "settings.html"):
        try:
            uos.stat(name)
        except OSError:
            print("WARNING:", name, "is not on the Pico. Copy it with the other firmware files.")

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


# The modules that the Pico can hold as compiled files (.mpy), with this file.
COMPILED = ("web", "printouts", "microdot", "captive_portal")


def _old_sources():
    """Compiled firmware: move old source files out of the way.

    MicroPython loads web.py before web.mpy. After a change from source
    files to compiled files, an old web.py would run in the place of the new
    web.mpy. Such a file gets the name web.py.old here. MicroPython does not
    load a file with that name, and no file is deleted.
    """
    for name in COMPILED:
        try:
            uos.stat(name + ".mpy")
            uos.stat(name + ".py")
        except OSError:
            continue        # not both files: nothing to do
        try:
            uos.rename(name + ".py", name + ".py.old")
            print("WARNING:", name + ".py", "was beside", name + ".mpy. Its new name is", name + ".py.old.")
        except OSError as e:
            print("WARNING:", name + ".py", "is beside", name + ".mpy and it did not move:", e)


def start():
    """Run the firmware.

    Source files: the Pico runs this file, main.py, as its start script.
    Compiled files: this file is gauge.mpy. The Pico runs a main.py of two
    lines, which imports gauge and calls this function.
    """
    if __name__ != "__main__":
        _old_sources()
    asyncio.run(main())


if __name__ == "__main__":
    start()
