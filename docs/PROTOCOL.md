# Gauge serial protocol

This document describes what the Troxler 3241-C sends to its printer port and how the firmware reads it. The serial settings and the print functions come from the Troxler manual (3241 Series, Edition 13). The sample printouts come from real gauges.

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

The gauge sends data only when a print function starts:

- **PRINT key, project data:** the stored samples of one project or of all projects.
- **PRINT key, calibration data:** the data of a calibration.
- **Auto-Print:** the result of each measurement, immediately after the count. Auto-Print is off until you set it to on. Press SHIFT and 5, then 2.
- **Stat test and drift test:** the count data, if you select the printout after the test.

If Auto-Print is off, a measurement sends nothing to the port. The dashboard then shows nothing for that measurement.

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

A line of `-` characters ends each sample.

### Stat test

The stat test printout has a title between two lines of `*` characters. Then it has the count time, the time and date, the serial number, and a table of 20 counts. A line of `-` characters follows the table. The average and the ratio follow that line. The drift test has a printout of its own.

## How the firmware reads the printouts

The printouts are not all the same, so the firmware uses these rules:

- Each line of text belongs to a printout. The firmware does not drop a line.
- A printout starts with the first line of text. That line does not have to be a line of `*` characters.
- A printout ends after 3 seconds with no data.
- A line of `-` characters ends a printout that has sample data. In other printouts, that line is only a separator.
- Two lines of `*` characters, one after the other, end one printout and start the next printout.
- The firmware divides a printout that is longer than 4096 bytes.

The contents of a printout set its type:

| Type | Contents | Dashboard label |
|------|----------|-----------------|
| result | a `%Asphalt` value, or sample lines and a line of `-` characters | Result |
| calibration | calibration lines, for example `Calibration Number:` or `Mix ID:` | Calibration |
| other | all other text, for example a stat test | Printout |

A printout that has a calibration and a result gives two rows on the dashboard. The firmware keeps the text of each printout on flash for a reprint.

A project printout can have one header and many samples. Each sample is one row. A sample with no header gets the project number from the header before it, if the two are less than 15 seconds apart.

## Parsed fields

The firmware finds each value by its label. The position of the line does not matter.

### Calibration fields

| Field | Label |
|-------|-------|
| Serial number | `Serial Number:` first word after the label |
| Print date | `Serial Number:` second word after the label |
| Calibration number | `Calibration Number:` |
| Mix ID | `Mix ID:` |
| Number of samples | `Number of Samples:` |
| Count time | `Count Time per Sample:` |
| Offset | `Offset:` |
| Shift | `Shift:` |
| Calibration date | `Calibration Date:` |
| Background count | `Background Count:` |
| Weight | `Weight:` |
| A1 / A2 / A3 | `A1:` / `A2:` / `A3:` |

### Result fields

| Field | Label | Notes |
|-------|-------|-------|
| Project number | `PROJECT NUMBER:` | |
| Sample number | `Sample #` | the rest of the line |
| Time and date | none | the line that starts with a clock time, for example `8:10 AM` |
| Weight | `Weight:` | on the same line as `Background:` |
| Background | `Background:` | on the same line as `Weight:` |
| Calibration number | `Calib#` | |
| Count time | `Count Time:` | |
| Counts | `Counts:` | |
| **%Asphalt** | `%Asphalt:` | **the primary result.** `% Asphalt` is also accepted. |
