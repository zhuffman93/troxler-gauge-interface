# Firmware

This folder holds the MicroPython firmware for the Raspberry Pi Pico W. The firmware runs on MicroPython v1.28.0.

## Install MicroPython

1. Hold the BOOTSEL button on the Pico.
2. Connect the USB cable to the computer.
3. Release the BOOTSEL button. The computer shows a drive with the name RPI-RP2.
4. Copy the MicroPython v1.28.0 UF2 file for the Pico W to the RPI-RP2 drive. The Pico restarts with MicroPython.

## Firmware files

Copy these eight files to the root of the Pico file system:

- `main.py` : serial capture, storage, and start of the web server
- `printouts.py` : reads the gauge printouts and finds their type and their values
- `web.py` : data endpoints of the dashboard
- `dashboard.html` : the dashboard page
- `settings.html` : the settings page
- `captive_portal.py` : access point for the first WiFi setup
- `microdot.py` : web framework (microdot v2.6.2, without its docstrings)
- `config.json` : your WiFi credentials and settings

To make `config.json`, copy `config.example.json` and change the values.

The firmware makes its data files in the same place:

- `readings.csv` and `readings_1.csv`, `readings_2.csv`, and more : the log, with one line for each row of the dashboard
- `texts.bin` and `texts_old.bin` : the texts of the newest printouts, for View and Reprint

An update does not change these files. "Clear log" on the dashboard removes them.

This folder and the release zip include `microdot.py`. You do not need a separate download. It is microdot v2.6.2 by Miguel Grinberg, under the MIT license. `LICENSE-microdot.txt` holds the license notice.

This copy of `microdot.py` has no docstrings. The code is the same as in the original file. MicroPython then needs approximately 24 KB less memory at the start. To make this copy from a different microdot version, use `tools/strip_docstrings.py`.

## Copy the files with Thonny

1. Open Thonny.
2. Select the interpreter "MicroPython (Raspberry Pi Pico)" in the bottom right corner.
3. Open the Files panel (View > Files).
4. Select the eight files in the top panel.
5. Right-click the selection.
6. Select "Upload to /".
7. Press Ctrl+D in the Shell. The Pico restarts and the Shell shows the IP address.

## Update a unit

1. Connect the Pico to the computer with the USB cable.
2. Copy these six files to the Pico with Thonny: `main.py`, `printouts.py`, `web.py`, `dashboard.html`, `settings.html`, and `microdot.py`.
3. Press Ctrl+D in the Shell.

The log, the stored printout texts, and `config.json` stay on the Pico.

A unit with firmware v1.0.0 has no `printouts.py`, no `dashboard.html`, and no `settings.html`. Its `microdot.py` is the copy with docstrings, which needs more memory at the start. Copy all six files:

- If the Shell shows `ImportError: no module named 'printouts'`, `printouts.py` is not on the Pico.
- If the dashboard shows `The file dashboard.html is not on the Pico`, copy that file to the Pico.

Firmware v1.0.0 kept each printout text in a file of its own (`raw_0.bin`, `raw_1.bin`, and more). At the first start after the update, the firmware moves these texts into `texts.bin`. It then removes the old files. That start takes a few seconds longer.

## Memory

A Pico W has little memory (RAM) for the firmware. The largest need is at the start, when MicroPython compiles `microdot.py`. For this reason:

- The two pages are files and not text in `web.py`.
- `microdot.py` has no docstrings.
- The firmware keeps the newest 50 rows in memory as lines of text. All rows are in `readings.csv` on flash.
- Each page goes to the browser in small parts.

The page `http://<IP>/api/debug/raw` shows the free memory and the used memory.

## First WiFi setup

If `config.json` has no WiFi name, the Pico starts a setup access point. It also starts the access point if it cannot connect in 20 seconds.

1. Connect a phone or a computer to the WiFi network **TroxlerSetup**. This network has no password.
2. Wait for the setup page. It opens automatically.
3. Enter the name of your WiFi network.
4. Enter the password of your WiFi network.
5. Enter a hostname for this unit. The default is `troxler`.
6. If you want these values on the dashboard, enter the company name, the gauge model, and the gauge serial number.
7. Select "Save and connect". The Pico restarts and connects to your WiFi network.
8. Connect the phone or the computer to your WiFi network again.
9. Open `http://<hostname>.local` in a browser.

If you have more than one unit on the same network, give each unit a different hostname. Examples: troxler-lab1, troxler-plant2.

If a computer cannot find the `.local` name, use the IP address. A DHCP reservation on the router keeps the IP address the same.

## Dashboard

1. Connect a computer to the same network as the unit.
2. Open `http://<hostname>.local` or `http://<IP address>/` in a browser.

The dashboard gets new data every 30 seconds. Each printout from the gauge is one row. The row shows the type of the printout:

- **Result:** a measurement from Auto-Print or from a project printout
- **Calibration:** the data of a calibration
- **Stat test:** the ratio, the average counts, and PASS or FAIL
- **Drift test:** the drift, the average counts, and PASS or FAIL
- **Cross calib.:** a cross calibration from the calibration transfer function
- **Printout:** all other text from the gauge

Each row has three buttons:

- **View** shows the full text of the printout in a new tab.
- **Reprint** sends that text to a printer of the computer.
- The red **X** at the end of the row deletes that row from the log. "Clear log" deletes all rows.

The storage bar shows the flash space of the readings: the log and the stored printout texts. The firmware files are not in these figures.

The unit keeps the text of the newest 50 printouts or more. All texts are in one file, `texts.bin`. When this file holds 50 texts, the firmware gives it the name `texts_old.bin` and starts a new `texts.bin`. The texts of 50 result printouts use approximately 20 KB of flash.

When you delete a row, the unit also deletes the text of its printout. The flash space of that text becomes free later, when the firmware replaces `texts_old.bin`.

The log holds approximately 5,500 rows. When the storage is full, the unit deletes the oldest part of the log and continues. One part has approximately 290 rows. The storage bar then shows a note. To keep all rows, download the CSV file before the storage is full.

If the dashboard shows "Storage is full", the unit found no old part of the log to delete. Download the CSV file, then use "Clear log".

"Download CSV" gives all rows of the log as one file. `docs/PROTOCOL.md` lists the columns.

The firmware also has data endpoints:

- `http://<IP>/api/sessions` : the newest 50 rows, as JSON
- `http://<IP>/api/latest` : the newest result, as JSON
- `http://<IP>/api/export` : the log, as a CSV file

## If a test does not show on the dashboard

1. Make sure that Auto-Print is on in the gauge. Press SHIFT and 5 on the gauge. If the display shows `AUTO-PRINT: Off`, press 2. With Auto-Print off, the gauge prints a result only when you use the PRINT key.
2. Open `http://<IP>/api/debug/raw` in a browser.
3. Read the line `bytes from gauge since start`. If the number does not increase when the gauge prints, the unit gets no data. Examine the cable, the baud rate, and the gauge print settings.
4. Read the line `capture errors`. If the number is not 0, send that page with your report.

The same page shows the stored text of the newest 10 printouts.
