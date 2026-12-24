# Firmware

This folder holds the MicroPython firmware for the Raspberry Pi Pico W. The firmware runs on MicroPython v1.28.0.

## Install MicroPython

1. Hold the BOOTSEL button on the Pico.
2. Connect the USB cable to the computer.
3. Release the BOOTSEL button. The computer shows a drive with the name RPI-RP2.
4. Copy the MicroPython v1.28.0 UF2 file for the Pico W to the RPI-RP2 drive. The Pico restarts with MicroPython.

## Firmware files

The firmware has two forms. The two forms have the same code.

- **Compiled files:** use these files on a unit. They need less flash space, so the unit holds approximately 500 more printouts. The start also needs less memory. A release zip file holds the compiled files in its folder `pico`.
- **Source files:** these are the `.py` files of this folder. Use them when you change the code.

Do not put a source file and its compiled file on the same Pico. MicroPython loads `web.py` before `web.mpy`.

### Compiled files

Copy all files of the folder `pico` to the root of the Pico file system:

- `main.py` : two lines that start the firmware
- `gauge.mpy` : serial capture, storage, and start of the web server
- `printouts.mpy` : reads the gauge printouts and finds their type and their values. It also packs the printout texts for storage.
- `web.mpy` : data endpoints of the dashboard
- `captive_portal.mpy` : access point for the first WiFi setup
- `microdot.mpy` : web framework (microdot v2.6.2)
- `dashboard.html` : the dashboard page
- `settings.html` : the settings page

Then copy `config.json` to the Pico. This file holds your WiFi credentials and settings. To make `config.json`, copy `config.example.json` and change the values.

The compiled files are for MicroPython v1.28.0. Use this version on the Pico. A different version can refuse the files, and then the firmware does not start.

### Source files

Copy these eight files to the root of the Pico file system:

- `main.py` : serial capture, storage, and start of the web server
- `printouts.py` : reads the gauge printouts and finds their type and their values. It also packs the printout texts for storage.
- `web.py` : data endpoints of the dashboard
- `dashboard.html` : the dashboard page
- `settings.html` : the settings page
- `captive_portal.py` : access point for the first WiFi setup
- `microdot.py` : web framework (microdot v2.6.2, without its docstrings)
- `config.json` : your WiFi credentials and settings

`main.py` of this folder is the full program. `gauge.mpy` is the compiled form of this file.

### Data files

The firmware makes its data files in the same place:

- `readings.csv` and `readings_1.csv`, `readings_2.csv`, and more : the log, with one line for each row of the dashboard
- `texts.bin` and `texts_1.bin`, `texts_2.bin`, and more : the text of each printout in the log, for View and Reprint

An update does not change these files. "Clear log" on the dashboard removes them.

### The web framework

This folder and the release zip include microdot. You do not need a separate download. It is microdot v2.6.2 by Miguel Grinberg, under the MIT license. `LICENSE-microdot.txt` holds the license notice.

The copy `microdot.py` has no docstrings. The code is the same as in the original file. When MicroPython compiles this copy on the Pico, it needs approximately 24 KB less memory. To make this copy from a different microdot version, use `tools/strip_docstrings.py`.

## Copy the files with Thonny

1. Open Thonny.
2. Select the interpreter "MicroPython (Raspberry Pi Pico)" in the bottom right corner.
3. Open the Files panel (View > Files).
4. Go to the folder with the files in the top panel.
5. Select the files.
6. Right-click the selection.
7. Select "Upload to /".
8. Press Ctrl+D in the Shell. The Pico restarts and the Shell shows the IP address.

## Update a unit

1. Connect the Pico to the computer with the USB cable.
2. Copy all files of the folder `pico` to the Pico with Thonny.
3. Press Ctrl+D in the Shell.

The log, the stored printout texts, and `config.json` stay on the Pico.

If you use the source files, copy these six files: `main.py`, `printouts.py`, `web.py`, `dashboard.html`, `settings.html`, and `microdot.py`.

### From source files to compiled files

A unit with source files has `.py` files on the Pico. MicroPython loads a source file before the compiled file with the same name. Thus an old `web.py` would run in the place of the new `web.mpy`.

For this reason, the compiled firmware moves these old source files at its start: `web.py`, `printouts.py`, `microdot.py`, and `captive_portal.py`. Each file gets the ending `.old`. Example: `web.py` becomes `web.py.old`. The firmware does not delete them.

After the first start with the compiled files, do these steps:

1. Open the Files panel in Thonny.
2. Delete each file with the ending `.py.old` on the Pico.

The readings then get the flash space of these files, which is approximately 100 KB.

### From firmware v1.0.0

A unit with firmware v1.0.0 has no `dashboard.html` and no `settings.html`. If the dashboard shows `The file dashboard.html is not on the Pico`, copy that file to the Pico.

Firmware v1.0.0 kept each printout text in a file of its own (`raw_0.bin`, `raw_1.bin`, and more). At the first start after the update, the firmware moves these texts into `texts.bin`. It then removes the old files. That start takes a few seconds longer.

## Make the compiled files

The script `tools/build_firmware.py` makes the compiled files from the source files of this folder:

```
python tools/build_firmware.py
```

The script makes the folder `build/firmware`. The folder `pico` in it holds the files for the Pico. With `--zip`, the script also makes a zip file for a release.

The script needs `mpy-cross`, the compiler of MicroPython, in version 1.28.0. This is the MicroPython version on the Pico. The script stops if `mpy-cross` has a different version. The MicroPython source includes `mpy-cross` in its folder `mpy-cross`. The package `mpy-cross` on PyPI also has it. That package does not come from the MicroPython project.

Run the script again after each change of a source file.

## Memory

A Pico W has little memory (RAM) for the firmware. The largest need is at the start. With the source files, MicroPython compiles each file on the Pico then, and the compile of `microdot.py` needs the most memory. For this reason:

- The compiled files need no compile on the Pico. The start then needs approximately 30 KB less memory.
- The two pages are files and not text in `web.py`.
- `microdot.py` has no docstrings.
- The firmware keeps the newest 50 rows in memory as lines of text. All rows are in the log files on flash. The dashboard reads an older page from these files, 20 rows for each page.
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

The unit keeps the text of each printout that has a row in the log. View and Reprint show that text: each character as the gauge sent it.

The unit stores each text in a packed form, as a ZIP file stores a document. The unit does not make a printout from values. These checks make sure that you get the text of the gauge:

- Before the unit stores a packed text, it unpacks the text and compares it with the text from the gauge. If one character is different, the unit stores the text in its original form.
- Each stored text has a checksum. If a stored text is damaged, the unit shows no text for that row.

With the compiled files, the unit holds approximately 3,800 result printouts with their texts. With the source files, it holds approximately 3,300. When the storage is full, the unit deletes the oldest part of the log and the texts of that part, and continues. One part has approximately 280 rows. The storage bar then shows a note. To keep all rows, download the CSV file before the storage is full.

When you delete a row, the unit also deletes the text of its printout. The flash space of that text becomes free later, when the unit removes that part of the log.

A delete changes a file on flash, and that change needs free space. If the storage is full, the unit first deletes the oldest part of the log.

The table shows 20 rows on one page. The first page shows the newest rows. The buttons below the table change the page:

- **Older** shows the 20 rows before the rows of the page.
- **Newer** shows the 20 rows after the rows of the page.
- **Oldest** shows the first rows of the log.
- **Newest** shows the newest rows again.

These buttons show only if the log has more than 20 rows. A row of an older page has the same three buttons as a row of the first page.

An older page stays the same when the gauge prints. The cards above the table always show the newest result. To see new printouts in the table, select "Newest".

If the dashboard shows "Storage is full", the unit found no old part of the log to delete. Download the CSV file, then use "Clear log".

"Download CSV" gives all rows of the log as one file. `docs/PROTOCOL.md` lists the columns.

The firmware also has data endpoints:

- `http://<IP>/api/sessions` : the newest 50 rows, as JSON
- `http://<IP>/api/latest` : the newest result, as JSON
- `http://<IP>/api/export` : the log, as a CSV file
- `http://<IP>/api/export/selected?ids=12,13` : the texts of the printouts with these `block_id` numbers, as a page

## If a test does not show on the dashboard

1. Make sure that Auto-Print is on in the gauge. Press SHIFT and 5 on the gauge. If the display shows `AUTO-PRINT: Off`, press 2. With Auto-Print off, the gauge prints a result only when you use the PRINT key.
2. Open `http://<IP>/api/debug/raw` in a browser.
3. Read the line `bytes from gauge since start`. If the number does not increase when the gauge prints, the unit gets no data. Examine the cable, the baud rate, and the gauge print settings.
4. Read the line `capture errors`. If the number is not 0, send that page with your report.

The same page shows the stored text of the newest 10 printouts.
