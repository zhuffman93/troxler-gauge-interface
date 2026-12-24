# What the gauge prints, and how to read it.
#
# Print functions of the Troxler 3241 (manual, edition 13) and their type here:
#   result             Auto-Print after a measurement. PRINT > project data.
#   calibration        PRINT > calib. data. The review after a new calibration.
#   stat_test          Special > stat test > view data > printout.
#   drift_test         Special > drift test > review data > printout.
#   cross_calibration  Special > calibration transfer > cross calib. > printout.
#   other              All other text. It is stored like the others.
#
# The lines of a printout change with the gauge settings and with the software
# version of the gauge. So each value is found by its label. Upper and lower
# case, spaces, and the position of the line do not matter. The contents of a
# printout set its type, not the way it ends.
#
# This module has no hardware imports. It runs the same on a PC.
#
# The last part of this module packs the text of a printout for the store,
# with no change to the text. See pack().

# Labels are in upper case with no spaces.
_CAL_MARKS = ("CALIBRATIONCONSTANTS", "CALIBRATIONDATE", "CALIBRATIONNUMBER", "MIXID:")
_STAT_MARKS = ("STATISTICAL", "STATTEST", "STAT.TEST", "STABILITYTEST")
_DRIFT_MARKS = ("DRIFTTEST", "DRIFT:", "DRIFT=", "%DRIFT")
_CROSS_MARKS = ("CROSSCAL", "MASTERGAUGE", "FIELDGAUGE")
_RANK = {"": 0, "stat_test": 1, "drift_test": 2, "cross_calibration": 3}

_CAL_FIELDS = (
    ("CALIBRATIONNUMBER:", "calibration_number"),
    ("MIXID:", "mix_id"),
    ("NUMBEROFSAMPLES:", "num_samples"),
    ("COUNTTIMEPERSAMPLE:", "count_time"),
    ("OFFSET:", "offset"),
    ("SHIFT:", "shift"),
    ("CALIBRATIONDATE:", "calibration_date"),
    ("BACKGROUNDCOUNT:", "background_count"),
    ("WEIGHT:", "weight"),
    ("A1:", "a1"),
    ("A2:", "a2"),
    ("A3:", "a3"),
)


def squash(line):
    return line.upper().replace(" ", "")


def after(line, label):
    """The text that follows a label. None if the line does not have the label.

    Give the label in upper case with no spaces. "Mix ID:", "MIX ID :" and
    "MixID:" all match "MIXID:".
    """
    up = line.upper()
    n = len(label)
    end = len(up)
    for i in range(end):
        if up[i] != label[0]:
            continue
        j = i
        k = 0
        while j < end and k < n:
            c = up[j]
            if c == label[k]:
                k += 1
            elif c != " ":
                break
            j += 1
        if k == n:
            return line[j:].lstrip(" :=").strip()
    return None


def first_word(text):
    parts = text.split()
    return parts[0] if parts else ""


def num(text):
    """The first number in the text, as text. "" if there is no number."""
    n = ""
    digit = False
    for c in text:
        if c.isdigit():
            n += c
            digit = True
        elif c == "." and "." not in n:
            n += c
        elif c in "+-" and not n:
            n = c
        elif digit:
            break
        else:
            n = ""
    return n.rstrip(".") if digit else ""


def _clock(word):
    """True for a clock time: 8:10, 08:10:22, 8:10AM."""
    w = word.upper()
    if w.endswith("AM") or w.endswith("PM"):
        w = w[:-2]
    parts = w.split(":")
    if len(parts) < 2:
        return False
    for p in parts:
        if not p.isdigit():
            return False
    return True


def _std_head(lines, head):
    """The number of lines in the standard header: maker, serial number and
    customer name between the first two lines of stars. 0 if the printout
    has no such header (a stat test can start with its title in that place).
    """
    if 0 < head <= len(lines):
        for line in lines[:head]:
            u = line.upper()
            if "TROXLER" in u or "SERIAL" in u:
                return head
    return 0


def flags(lines, head=0):
    """What a printout contains.

    head is the number of lines between the first two lines of stars.

    Returns (pct, res, cal, test, weak):
      pct   it has a %Asphalt value
      res   it has lines of a sample record
      cal   it has calibration lines
      test  "stat_test", "drift_test", "cross_calibration" or ""
      weak  it has a "%AC:" value. That is a result only if the printout
            is nothing else: a calibration can list %AC values too.
    """
    pct = res = cal = weak = False
    test = ""
    skip = _std_head(lines, head)
    n = 0
    for line in lines:
        n += 1
        u = squash(line)
        if "%ASPHALT" in u:
            pct = True
        if "%AC:" in u or "%AC=" in u:
            weak = True
        if "SAMPLE#" in u or u.startswith("COUNTS:"):
            res = True
        for mark in _CAL_MARKS:
            if mark in u:
                cal = True
        if n <= skip:
            continue    # a customer name can hold any word
        found = ""
        for mark in _CROSS_MARKS:
            if mark in u:
                found = "cross_calibration"
        if not found:
            for mark in _DRIFT_MARKS:
                if mark in u:
                    found = "drift_test"
        if not found:
            if u.startswith("RATIO:") or u.startswith("RATIO="):
                found = "stat_test"
            for mark in _STAT_MARKS:
                if mark in u:
                    found = "stat_test"
        if _RANK[found] > _RANK[test]:
            test = found
    return pct, res, cal, test, weak


def is_record(lines, head=0):
    """True if a line of dashes ends this printout.

    A line of dashes ends one sample record. In a stat test or in a
    calibration it is only a separator.
    """
    pct, res, cal, test, weak = flags(lines, head)
    return pct or ((res or weak) and not cal and not test)


def _serial(line, u, d):
    if "serial_number" in d:
        return
    v = None
    if "SERIALNUMBER" in u:
        v = after(line, "SERIALNUMBER")
    elif "SERIAL#" in u:
        v = after(line, "SERIAL#")
    if v:
        parts = v.split()
        d["serial_number"] = parts[0]
        if len(parts) > 1:
            d["print_date"] = parts[1]


def _time(line, d):
    """Read the time line, for example "8:10 AM      7/01/26".

    It is the only line that starts with a clock time. Returns True if
    this line is the time line.
    """
    if "gauge_time" in d:
        return False
    parts = line.split()
    if not parts or not _clock(parts[0]):
        return False
    if len(parts) > 1 and parts[1].upper() in ("AM", "PM"):
        d["gauge_time"] = parts[0] + " " + parts[1]
        rest = parts[2:]
    else:
        d["gauge_time"] = parts[0]
        rest = parts[1:]
    for p in rest:
        if "/" in p:
            d["gauge_date"] = p
            break
    return True


def calibration(lines):
    d = {"type": "calibration"}
    for line in lines:
        u = squash(line)
        _serial(line, u, d)
        for label, field in _CAL_FIELDS:
            # The first match wins: a result that follows in the same
            # printout must not overwrite the calibration values.
            if field not in d and label in u:
                if field != "weight":
                    d[field] = after(line, label) or ""
                elif "BACKGROUND:" not in u:
                    # A line with Background is the sample weight of a result.
                    d[field] = first_word(after(line, label) or "")
        if "fit_coeff" not in d and "FITCOEFF" in u:
            d["fit_coeff"] = num(after(line, "FITCOEFF") or "")
    return d


def result(lines):
    d = {"type": "result"}
    strong = False
    for line in lines:
        u = squash(line)
        _serial(line, u, d)
        if _time(line, d):
            continue
        if "PROJECTNUMBER" in u:
            d["project_number"] = after(line, "PROJECTNUMBER") or ""
        if "SAMPLE#" in u:
            d["sample_number"] = after(line, "SAMPLE#") or ""
            continue
        # A result has Weight and Background on one line. A calibration has
        # a Weight line of its own, which is not the sample weight.
        if "WEIGHT:" in u and "BACKGROUND:" in u:
            d["weight"] = first_word(after(line, "WEIGHT:") or "")
            d["background"] = first_word(after(line, "BACKGROUND:") or "")
        if "CALIB#" in u:
            d["calibration_number"] = after(line, "CALIB#") or ""
        if "COUNTTIME:" in u:
            d["count_time"] = after(line, "COUNTTIME:") or ""
        i = u.find("COUNTS:")
        if i == 0 or (i > 0 and not u[i - 1].isalpha()):
            d["counts"] = first_word(after(line, "COUNTS:") or "")
        if "%ASPHALT" in u:
            d["pct_asphalt"] = first_word(after(line, "%ASPHALT") or "").rstrip("%")
            strong = True
        elif not strong and ("%AC:" in u or "%AC=" in u):
            d["pct_asphalt"] = first_word(after(line, "%AC") or "").rstrip("%")
    return d


def _verdict(line, short):
    """PASS or FAIL on this line, or "". A lone P or F counts only if short is set."""
    words = line.upper().split()
    for w in words:
        w = w.strip(".,:;!()*")
        if w in ("PASS", "PASSED"):
            return "PASS"
        if w in ("FAIL", "FAILED"):
            return "FAIL"
    if short and words:
        if words[-1] == "P":
            return "PASS"
        if words[-1] == "F":
            return "FAIL"
    return ""


def check(lines, kind, head=0):
    """Read a stat test or a drift test."""
    d = {"type": kind}
    avg = avg_drift = ""
    verdict = ""            # from a line with no value
    skip = _std_head(lines, head)
    n = 0
    for line in lines:
        n += 1
        u = squash(line)
        _serial(line, u, d)
        _time(line, d)
        if n <= skip:
            continue    # a customer name can hold any word
        if "count_time" not in d and ("COUNTTIME=" in u or "COUNTTIME:" in u):
            d["count_time"] = after(line, "COUNTTIME") or ""
        word = "AVERAGE" if "AVERAGE" in u else ("AVG" if "AVG" in u else "")
        if word:
            v = num(after(line, word) or "")
            if v and not avg:
                avg = v
            if v and not avg_drift and "DRIFT" in u:
                avg_drift = v
        value_line = False
        if kind == "stat_test" and "ratio" not in d and "RATIO" in u:
            v = num(after(line, "RATIO") or "")
            if v:
                d["ratio"] = v
                value_line = True
        if kind == "drift_test" and "drift" not in d:
            label = "DRIFT:" if "DRIFT:" in u else ("DRIFT=" if "DRIFT=" in u else "")
            v = num(after(line, label) or "") if label else ""
            if v:
                d["drift"] = v
                value_line = True
        v = _verdict(line, value_line)
        if v and value_line:
            d["pass_fail"] = v      # the verdict beside the value is the surest
        elif v and not verdict:
            verdict = v
    if verdict and "pass_fail" not in d:
        d["pass_fail"] = verdict
    # A drift test can print the average of the stat test too.
    if avg_drift or avg:
        d["average_counts"] = avg_drift or avg
    return d


def title(lines, head=0):
    """A short name for a printout: its title line.

    head is the number of lines between the first two lines of stars. If
    those lines are the standard header (maker, serial number, customer),
    the title is the first line after them.
    """
    if not lines:
        return ""
    t = lines[0]
    n = _std_head(lines, head)
    if n:
        t = lines[n] if len(lines) > n else lines[n - 1]
    return " ".join(t.strip("* ").split())[:40]


def _plain(lines, kind, head):
    """A printout with no known values: keep its title and its header data."""
    d = {"type": kind, "note": title(lines, head)}
    for line in lines:
        u = squash(line)
        _serial(line, u, d)
        _time(line, d)
        if "PROJECTNUMBER" in u:
            d["project_number"] = after(line, "PROJECTNUMBER") or ""
    return d


def parse(lines, dashed=False, head=0):
    """Return the log rows for one printout. One printout can give two rows.

    dashed: a line of dashes ended the printout.
    head: the number of lines between the first two lines of stars.
    """
    pct, res, cal, test, weak = flags(lines, head)
    if pct:
        rows = [result(lines)]
        if cal:
            rows.insert(0, calibration(lines))
    elif test == "cross_calibration":
        rows = [_plain(lines, test, head)]
    elif test:
        rows = [check(lines, test, head)]
    elif cal:
        rows = [calibration(lines)]
    elif weak or (dashed and res):
        rows = [result(lines)]
    else:
        rows = [_plain(lines, "other", head)]
    for d in rows:
        # A printout with no time line still has the date of its header.
        if "gauge_date" not in d and d.get("print_date"):
            d["gauge_date"] = d["print_date"]
    return rows


# ---------------------------------------------------------------------------
# Packing of a printout text for the store
# ---------------------------------------------------------------------------
#
# The unit keeps the text of each printout exactly as the gauge sent it. To
# keep many of them in the small flash, a text is stored packed, as a ZIP
# file stores a document. unpack() gives each byte back.
#
# Most lines of a printout differ from other printouts only in their
# numbers. So a line is stored as two things:
#   - its shape: the line with each group of digits taken out. Each shape is
#     stored one time in a file of the store, and it has a number there.
#   - its digits.
# A text is the list of the shape numbers of its lines, and all its digits.
#
# This is not a printout made new from values. No value is read here, and
# no layout is known here. Each byte that is not a digit stays in its shape,
# in its place: spaces, line ends inside a line, bytes of noise.
#
# pack() refuses a text that it cannot give back byte for byte, and
# main.save_raw_block() also unpacks each packed text and compares it with
# the text of the gauge before it writes it. A text that is refused is
# stored as it is.

MARK = 1        # in a shape: a group of 1 to 15 digits was here


def pack(text, shapes, room):
    """Pack the text of one printout.

    shapes: the shapes that the file of the store has, in the order of their
    numbers. room: how many more shapes the file can take.
    Gives (packed bytes, list of the new shapes), or None if this text must
    be stored as it is.

    The packed bytes: the number of lines, then one shape number for each
    line, then the digits. Each group of digits is its count (1 to 15) and
    then its digits, each in half a byte.
    """
    if text[-2:] != b"\r\n":
        return None
    lines = text[:-2].split(b"\r\n")
    if len(lines) > 255:
        return None
    new = []
    numbers = bytearray()       # the shape number of each line
    halves = bytearray()        # the digits: one half byte in each item
    for line in lines:
        shape = bytearray()
        count = 0               # digits in the open group
        at = 0                  # the item of halves that gets its count
        for c in line:
            if 48 <= c <= 57:
                if count == 15:
                    halves[at] = 15
                    count = 0
                if count == 0:
                    shape.append(MARK)
                    at = len(halves)
                    halves.append(0)
                halves.append(c - 48)
                count += 1
            elif c == MARK:
                return None     # the text has the byte that marks a group
            else:
                if count:
                    halves[at] = count
                    count = 0
                shape.append(c)
        if count:
            halves[at] = count
        shape = bytes(shape)
        try:
            i = shapes.index(shape)
        except ValueError:
            try:
                i = len(shapes) + new.index(shape)
            except ValueError:
                if len(new) >= room:
                    return None
                i = len(shapes) + len(new)
                new.append(shape)
        if i > 255:
            return None
        numbers.append(i)
    if len(halves) & 1:
        halves.append(0)
    digits = bytearray(len(halves) >> 1)
    for k in range(len(digits)):
        digits[k] = halves[2 * k] << 4 | halves[2 * k + 1]
    return bytes([len(lines)]) + bytes(numbers) + bytes(digits), new


def unpack(packed, shapes):
    """The text of a printout from its packed bytes.

    shapes: the shapes of the file of the store, by their numbers. Gives
    None if the bytes are not a packed text of these shapes.
    """
    try:
        n = packed[0]
        k = 2 * (1 + n)         # the number of the next half byte
        out = bytearray()
        for i in range(n):
            for c in shapes[packed[1 + i]]:
                if c == MARK:
                    count = packed[k >> 1] & 15 if k & 1 else packed[k >> 1] >> 4
                    k += 1
                    if count == 0:
                        return None
                    for _ in range(count):
                        d = packed[k >> 1] & 15 if k & 1 else packed[k >> 1] >> 4
                        k += 1
                        if d > 9:
                            return None
                        out.append(48 + d)
                else:
                    out.append(c)
            out.append(13)
            out.append(10)
        if (k + 1) >> 1 != len(packed) or (k & 1 and packed[k >> 1] & 15):
            return None         # bytes are left over, or bytes are missing
        return bytes(out)
    except (IndexError, TypeError):
        return None
