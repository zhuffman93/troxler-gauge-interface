# Gauge serial protocol

This document describes what the Troxler 3241-C sends to its printer port and how the firmware reads it. The serial settings and the print functions come from the Troxler manual (3241 Series, Edition 13).

The calibration sample and the result sample come from real gauges. The stat test sample has the layout of the figure in the manual. The manual does not show the drift test printout or the cross calibration printout.

## Serial settings

- **Baud rate:** 1200 in the tests. The gauge can use 110, 300, 600, 1200, or 2400.
- **Data bits:** 8
- **Parity:** none
- **Stop bits:** 2. A receiver that is set for 1 stop bit also reads this data.
- **Flow control:** DSR/DTR. The board connects the handshake pins to each other, so the gauge always sees a ready printer.
- **Line endings:** the firmware accepts CR, LF, and CR+LF.
- **Encoding:** plain ASCII, no printer control codes

To change the baud rate on the gauge, press SHIFT and 9, then 6. Set the same value in `config.json` (`uart_baudrate`).

## Connector

The gauge has a DB25 port (female) on its rear panel.

| DB25 pin | Signal on the gauge | On the board |
|----------|---------------------|--------------|
| 1 | Ground | not connected |
| 2 | Tx (the gauge transmits) | to the MAX3232 receiver |
| 3 | Rx (the gauge receives) | not connected |
| 4 | RTS | connects to pin 5 |
| 5 | CTS | connects to pin 4 |
| 6 | DSR | connects to pins 8 and 20 |
| 7 | Ground | ground |
| 8 | DCD | connects to pins 6 and 20 |
| 20 | DTR | connects to pins 6 and 8 |

## When the gauge prints

The gauge sends data only when a print function starts. The manual describes these print functions:

| Print function | Keys on the gauge | What the gauge prints |
|----------------|-------------------|-----------------------|
| Auto-Print | SHIFT and 5, then 2 | the result of each measurement, immediately after the count |
| Project data | PRINT, then 1 | the stored samples of one project or of all projects |
| Calibration data | PRINT, then 2 | the data of a calibration |
| Calibration review | CALIB, then 3 | the data of a new calibration, after the last sample |
| Stat test | SHIFT and 9, then 1 | the 20 counts, the average, and the ratio |
| Drift test | SHIFT and 9, then 2 | the 5 counts, the average, and the drift |
| Cross calibration | SHIFT and 9, then Calibration Transfer | the data of the cross calibration |

Auto-Print is off until you set it to on. If Auto-Print is off, a measurement sends nothing to the port. The dashboard then shows nothing for that measurement.

After a calibration, a stat test, a drift test, or a cross calibration, the gauge asks how to show the data. The gauge prints only if you select the printout.

## Printouts

The company name and the serial number in these samples are placeholders.

### Calibration

```
********************************
TROXLER ELEC LABS  Model 3241C
Serial Number: 1234      7/01/26
          YOUR COMPANY
*******************************
Calibration Number: 50568/ 1
Mix ID:    301
Number of Samples:   0
Count Time per Sample: 16 min.
Offset: Relative
Shift:  -0.310% AC
Calibration Date:  7/19/25
Background Count: 2136
Weight: 7100
Calibration Constants:
A1:   -5.757861
A2:    3.675874
A3: 0.000000000
*******************************
```

The lines change with the calibration. A second gauge printed a `Fit Coeff= 0.999` line and no `Offset` line and no `Shift` line. Its count time line was `Count Time per Sample: 16`.

### Result

```
********************************
TROXLER ELEC LABS  Model 3241C
Serial Number: 1234      7/01/26
          YOUR COMPANY
PROJECT NUMBER:         2021
********************************
Sample #      0
   8:10 AM      7/01/26
Weight: 7100   Background: 2152
Calib# 50568/ 1
Count Time: 16 minute
Counts: 2895   %Asphalt:   4.57
--------------------------------
```

A line of `-` characters ends each sample. A project printout has one header and then one sample for each stored measurement.

### Stat test

```
*********************************
*  Statistical Stability Test  *
*********************************
Count Time = 1 min.
    10:15 AM   12/22/26
Serial #:  1234
    #   Counts  |    #   Counts
    1    2451   |    2    2466
    3    2459   |    4    2470
   ...
   19    2463   |   20    2455
---------------------------------
Average counts:2460
Ratio:   0.47 PASS
*********************************
```

The title is between two lines of `*` characters. The table has 20 counts. The line of `-` characters is a separator in this printout. It does not end the printout.

### Drift test

The manual does not show this printout. After a drift test, the gauge display shows the average counts, the drift in percent, and a pass or fail mark. The firmware looks for these three values. It reads `Average counts:` and `Avg Cnts:`. It reads `Drift: 0.25% PASS` and `Drift: 0.25% P`.

### Cross calibration

The manual does not show this printout. The firmware stores the text and shows the title on the dashboard. It does not read values from this printout.

## How the firmware reads the printouts

The printouts are not all the same, so the firmware uses these rules:

- Each line of text belongs to a printout. The firmware does not drop a line.
- A printout starts with the first line of text. That line does not have to be a line of `*` characters.
- A printout ends after 3 seconds with no data.
- A line of `-` characters ends a sample. In all other printouts, that line is only a separator.
- Two lines of `*` characters, one after the other, end one printout and start the next printout.
- The firmware divides a printout that is longer than 4096 bytes.

The contents of a printout set its type. The firmware uses the first line of this table that applies:

| Type | Contents | Dashboard label |
|------|----------|-----------------|
| result | a `%Asphalt` value | Result |
| cross_calibration | `Cross Cal`, `Master Gauge`, or `Field Gauge` | Cross calib. |
| drift_test | `Drift Test`, `Drift:`, `Drift =`, or `% Drift` | Drift test |
| stat_test | `Statistical`, `Stat Test`, `Stability Test`, or a line that starts with `Ratio:` | Stat test |
| calibration | `Calibration Number:`, `Calibration Date:`, `Calibration Constants:`, or `Mix ID:` | Calibration |
| result | sample lines and a line of `-` characters, or a `%AC:` value | Result |
| other | all other text | Printout |

The firmware does not look for the test names in the standard header. A customer name that contains `Stat Test` does not change the type.

A printout that has calibration lines and a `%Asphalt` value gives two rows on the dashboard: a calibration and a result.

A project printout can have one header and many samples. Each sample is one row. A sample with no header gets the project number from the header before it, if the two are less than 15 seconds apart.

The firmware keeps the text of each printout that has a row in the log. The dashboard shows that text and prints it again. See "Printout text files".

## Parsed fields

The firmware finds each value by its label. The position of the line does not matter. Upper case, lower case, and spaces in a label do not matter.

### Fields of all types

| Field | Label | Notes |
|-------|-------|-------|
| Serial number | `Serial Number:` or `Serial #:` | first word after the label |
| Time | none | the line that starts with a clock time, for example `8:10 AM` |
| Date | none | the date on the time line. If there is no time line: the second word after `Serial Number:` |

### Calibration fields

| Field | Label |
|-------|-------|
| Calibration number | `Calibration Number:` |
| Mix ID | `Mix ID:` |
| Number of samples | `Number of Samples:` |
| Count time | `Count Time per Sample:` |
| Offset | `Offset:` |
| Shift | `Shift:` |
| Fit coefficient | `Fit Coeff` |
| Calibration date | `Calibration Date:` |
| Background count | `Background Count:` |
| Weight | `Weight:` |
| A1 / A2 / A3 | `A1:` / `A2:` / `A3:` |

### Result fields

| Field | Label | Notes |
|-------|-------|-------|
| Project number | `PROJECT NUMBER:` | |
| Sample number | `Sample #` | the rest of the line |
| Weight | `Weight:` | on the same line as `Background:` |
| Background | `Background:` | on the same line as `Weight:` |
| Calibration number | `Calib#` | |
| Count time | `Count Time:` | |
| Counts | `Counts:` | |
| **%Asphalt** | `%Asphalt:` | **the primary result.** `% Asphalt` is also accepted. |

### Stat test and drift test fields

| Field | Label | Notes |
|-------|-------|-------|
| Count time | `Count Time =` or `Count Time:` | |
| Average counts | `Average` or `Avg` | first number after the label |
| Ratio | `Ratio` | stat test only. First number after the label. |
| Drift | `Drift:` or `Drift =` | drift test only. First number after the label, in percent. |
| Pass or fail | `PASS` or `FAIL` | a `P` or an `F` at the end of the ratio line or the drift line has the same effect |

## Log file

The firmware adds one line to `readings.csv` for each row on the dashboard. The columns are:

```
type, gauge_date, gauge_time, logged_date, logged_time, serial_number,
calibration_number, project_number, sample_number, counts, pct_asphalt,
weight, background, count_time, mix_id, num_samples, shift,
calibration_date, background_count, offset, block_id, note,
average_counts, ratio, drift, pass_fail, fit_coeff, a1, a2, a3
```

A column stays empty if the printout does not have that value. The `note` column holds the title of a cross calibration or of a printout of type other. The `logged_date` and `logged_time` columns show when the unit got the printout, in UTC.

The log has parts. `readings.csv` is the open part: a new row goes to its end. When this file has 32 KB (approximately 290 rows), the firmware gives it the name `readings_<n>.csv` and starts a new `readings.csv`. The number `<n>` increases by 1 for each part. Each part starts with a header line.

When the flash is full, the firmware removes the part with the lowest number. These are the oldest rows. The firmware always keeps the part with the highest number. The firmware does not write a part again.

The CSV download gives all parts as one file: one header line, then all rows, with the oldest row first.

When you delete a row on the dashboard, the firmware writes spaces over its line in the file. The CSV download does not include these lines.

### Pages of the dashboard

The dashboard shows 20 rows on one page. The first page shows the newest rows, which the firmware keeps in memory. The firmware reads the rows of an older page from the files of the log.

A row in a file has a place: the number of its part and the byte where its line starts. Example: `3.4567` is byte 4567 of `readings_3.csv`. The open part has the number after the newest closed part. A place stays correct when the gauge prints, because a part increases only at its end and keeps its number. Thus the firmware reads only the lines of one page, also when the log is large.

`/api/dash/table` gives one page of the table:

| Request | Page |
|---------|------|
| `/api/dash/table` | The newest rows. |
| `/api/dash/table?before=3.4567` | The 20 rows before that place. |
| `/api/dash/table?after=3.4567` | The 20 rows from that place on. |
| `/api/dash/table?after=0.0` | The oldest rows. |

The reply ends with an element that holds the place for the "Older" button and the place for the "Newer" button. If 20 rows or fewer follow a place, the reply is the first page.

`/api/log/delete` gets the names of the rows to delete. The name of a row in memory is its `block_id` and its type: `12-result`. The name of a row of an older page also has its place: `12-result@3.4567`. The firmware deletes that row only if the row with this name starts at this place.

A log from older firmware has a header line with fewer columns. The firmware does not change that file. It gives the file the next part number and starts a new `readings.csv`. The new columns are at the end of a row, so rows with fewer columns stay correct in the CSV download.

## Printout text files

The firmware keeps the text of each printout that has a row in the log. A text holds the lines of the printout as the gauge sent them. Each line ends with CR and LF.

The text store has parts with the same numbers as the parts of the log. `texts.bin` holds the texts for the rows in `readings.csv`. `texts_<n>.bin` holds the texts for the rows in `readings_<n>.csv`. The firmware closes the two open files together. When the flash is full, it removes the two files of the oldest part together.

A file is a sequence of records. Each record starts with a head line of 16 bytes. The head line has these items:

1. One letter for the type of the record.
2. The number of the printout: 8 digits.
3. A space.
4. The number of bytes that follow the head line: 5 digits.
5. A line feed.

| Letter | Record |
|--------|--------|
| `C` | The text of a printout, packed. The bytes start with the CRC-32 of the text. |
| `R` | The text of a printout in its original form. The bytes start with the CRC-32 of the text. |
| `S` | One shape of this file. The number in the head line is the shape number: 0, 1, 2, and more. |
| `D` | The text of this printout is deleted. No bytes follow. |
| `T` | A text from older firmware, in its original form and with no CRC-32. |

The number of a printout is its `block_id` in the log. The firmware does not change a record. To delete a text, it adds a `D` record to the file that holds the text.

### Packed texts

A packed text is the same text in fewer bytes. It is not a printout that the firmware makes from values. The firmware does not use the values or the layout of a printout to pack it.

Most lines of a printout are different from other printouts only in their digits. Thus the firmware stores a line as two items:

- The shape of the line. This is the line with each group of digits replaced by the byte 1. One group has 1 to 15 digits. Each shape is in the file one time, as an `S` record.
- The digits of the line.

The bytes of a `C` record are, in this sequence:

1. The CRC-32 of the text: 4 bytes, the low byte first.
2. The number of lines: 1 byte.
3. The shape number of each line: 1 byte for each line.
4. The digits: 4 bits for each item. For each group of digits, the items are the number of digits and then the digits. If the number of items is odd, one item with the value 0 follows.

To get the text, replace each byte 1 in the shape of each line with the digits of the next group. Then put CR and LF after each line.

The firmware does these checks:

- It packs a text only if the text ends with CR and LF, has no byte 1, and has 255 lines or fewer.
- It does not pack a text of more than 2000 bytes. The usual printouts have fewer than 700 bytes.
- If the packing fails for any reason, it writes an `R` record.
- Before it writes a `C` record, it unpacks the packed text and compares all bytes with the text from the gauge. If they are not the same, it writes an `R` record.
- When it reads a `C` record or an `R` record, it calculates the CRC-32 of the text. If the CRC-32 is not the one in the record, it gives no text.

### Texts from older firmware

Firmware v1.0.0 kept each text in a file of its own, `raw_<block_id>.bin`. The firmware moves these texts to `texts.bin` at its first start.

Older firmware from this repository kept the newest texts in `texts.bin` and `texts_old.bin`, with `T` records. The firmware reads these records as they are. It gives `texts_old.bin` the name of a closed part.
