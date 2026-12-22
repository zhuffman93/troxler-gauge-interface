# Firmware

This folder holds the MicroPython firmware for the Raspberry Pi Pico W. The firmware runs on MicroPython v1.28.0.

## Install MicroPython

1. Hold the BOOTSEL button on the Pico.
2. Connect the USB cable to the computer.
3. Release the BOOTSEL button. The computer shows a drive with the name RPI-RP2.
4. Copy the MicroPython v1.28.0 UF2 file for the Pico W to the RPI-RP2 drive. The Pico restarts with MicroPython.

## Firmware files

Copy these five files to the root of the Pico file system:

- `main.py` : serial capture, storage, and start of the web server
- `web.py` : dashboard pages and data endpoints
- `captive_portal.py` : access point for the first WiFi setup
- `microdot.py` : web framework (microdot v2.6.2)
- `config.json` : your WiFi credentials and settings

To make `config.json`, copy `config.example.json` and change the values.

This folder and the release zip include `microdot.py`. You do not need a separate download. It is microdot v2.6.2 by Miguel Grinberg, under the MIT license. `LICENSE-microdot.txt` holds the license notice.

## Copy the files with Thonny

1. Open Thonny.
2. Select the interpreter "MicroPython (Raspberry Pi Pico)" in the bottom right corner.
3. Open the Files panel (View > Files).
4. Select the five files in the top panel.
5. Right-click the selection.
6. Select "Upload to /".
7. Press Ctrl+D in the Shell. The Pico restarts and the Shell shows the IP address.

## Update a unit

1. Connect the Pico to the computer with the USB cable.
2. Copy the new `main.py` and `web.py` to the Pico with Thonny.
3. Press Ctrl+D in the Shell.

The stored printouts and `config.json` stay on the Pico.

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

The dashboard gets new data every 30 seconds. Each printout from the gauge is one row: a result, a calibration, or a different printout such as a stat test. Each row has a Reprint button.

The firmware also has data endpoints:

- `http://<IP>/api/sessions` : all stored printouts, as JSON
- `http://<IP>/api/latest` : the newest result, as JSON
- `http://<IP>/api/export` : the log, as a CSV file

## If a test does not show on the dashboard

1. Make sure that Auto-Print is on in the gauge. Press SHIFT and 5 on the gauge. If the display shows `AUTO-PRINT: Off`, press 2. With Auto-Print off, the gauge prints a result only when you use the PRINT key.
2. Open `http://<IP>/api/debug/raw` in a browser.
3. Read the line `bytes from gauge since start`. If the number does not increase when the gauge prints, the unit gets no data. Examine the cable, the baud rate, and the gauge print settings.
4. Read the line `capture errors`. If the number is not 0, send that page with your report.

The same page shows the stored text of the newest 10 printouts.
