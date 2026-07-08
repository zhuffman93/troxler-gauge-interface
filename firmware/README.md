# Firmware

MicroPython firmware for the Raspberry Pi Pico W.

Tested against MicroPython **v1.28.0** for the Raspberry Pi Pico W. Flash the
MicroPython UF2 first (hold BOOTSEL, drag the UF2 onto the RPI-RP2 drive),
then copy the firmware files below.

## Files to deploy to the Pico W

Copy all of these to the Pico W's root filesystem (via Thonny or mpremote):

- `main.py` — entry point, UART capture loop + web server startup
- `web.py` — microdot routes and dashboard HTML
- `captive_portal.py` — first-boot WiFi setup access point
- `microdot.py` — web framework (bundled; pinned to microdot v2.0.6)
- `config.json` — your WiFi credentials and settings (copy from config.example.json)

`microdot.py` is included in this folder and in the release zip — no separate
download needed.

## Deploying with Thonny

1. Open Thonny, connect to the Pico W (bottom-right interpreter selector → MicroPython (Raspberry Pi Pico))
2. File → Open each file from this folder, then File → Save as → save to Pico W
3. Copy config.example.json to config.json on the Pico W and fill in your WiFi details
4. Press the green Run button (or reset the Pico W) — the REPL will print the assigned IP address

## First-time WiFi setup

On first boot (or if WiFi credentials are missing/wrong), the Pico W starts
a setup access point instead of the normal dashboard:

1. On your phone or laptop, connect to the WiFi network **TroxlerSetup** (no password)
2. A setup page should open automatically (captive portal)
3. Enter your WiFi network name, password, and a unique hostname for this unit
4. Tap Save — the device reboots and joins your network
5. Reconnect your device to your normal WiFi and open **http://&lt;hostname&gt;.local**

If multiple units are on the same network, give each a unique hostname
(e.g. troxler-lab1, troxler-plant2) during setup.

## Accessing the dashboard

Open a browser on any device on the same WiFi network and go to:
  http://<IP printed in REPL>/

The page auto-refreshes every 30 seconds. The JSON API is at:
  http://<IP>/api/sessions   — all stored readings
  http://<IP>/api/latest     — most recent reading only
