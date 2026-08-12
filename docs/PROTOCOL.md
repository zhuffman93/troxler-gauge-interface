# Gauge serial protocol

## Confirmed settings

- **Baud rate:** 1200
- **Data bits:** 8
- **Parity:** None
- **Stop bits:** 1
- **Flow control:** handshake lines are required. Short DB25 pins 4 and 5. Tie pins 6, 8, and 20 together.
- **Line endings:** CRLF
- **Encoding:** plain ASCII, no printer control codes

## Connector

Gauge rear panel, DB25 port (female).

| DB25 pin | Signal |
|----------|--------|
| 2 | TD (gauge transmits) |
| 3 | RD (gauge receives) |
| 4 | RTS, short to pin 5 |
| 5 | CTS, short to pin 4 |
| 6 | DSR, tie to pins 8 and 20 |
| 7 | GND |
| 8 | DCD, tie to pins 6 and 20 |
| 20 | DTR, tie to pins 6 and 8 |

## Output format

Each test print produces two blocks in sequence.

### Block 1: calibration header

Lines of `*` characters delimit the block. The gauge prints it when a test starts.

```
********************************
TROXLER ELEC LABS  Model 3241C
Serial Number: 1132      7/01/26
         MAR-ZANE INC.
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

### Block 2: measurement result

The block starts with a line of `*` characters and ends with a line of `-` characters. It contains the result.

```
********************************
TROXLER ELEC LABS  Model 3241C
Serial Number: 1132      7/01/26
         MAR-ZANE INC.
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

## Parsed fields

### Calibration header fields

| Field | Key string |
|-------|------------|
| Serial number | `Serial Number:` first token after the colon |
| Print date | `Serial Number:` second token after the colon |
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

### Measurement result fields

| Field | Key string | Notes |
|-------|------------|-------|
| Project number | `PROJECT NUMBER:` | |
| Sample number | `Sample #` | value is the rest of the line |
| Time | line after `Sample #` | format "H:MM AM/PM" |
| Date | same line as the time | format M/DD/YY |
| Weight | `Weight:` | same line as Background |
| Background | `Background:` | same line as Weight |
| Calibration number | `Calib#` | |
| Count time | `Count Time:` | |
| Counts | `Counts:` | same line as %Asphalt |
| **%Asphalt** | `%Asphalt:` | **primary result, same line as Counts** |

### Block type detection

- A line of `*` characters is a block boundary. It starts or ends a calibration header. It also starts a result block.
- A line of `-` characters ends a result block.
