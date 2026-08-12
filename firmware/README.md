# Firmware

MicroPython firmware for the Raspberry Pi Pico W.

The firmware runs on MicroPython v1.28.0 for the Pico W. Flash MicroPython first. Hold the BOOTSEL button, connect the USB cable, and release the button. Drag the MicroPython UF2 file onto the RPI-RP2 drive. The Pico reboots and runs MicroPython.

## Files to deploy

Copy all of these files to the root of the Pico file system with Thonny or mpremote:

- `main.py` : entry point, serial capture loop, web server startup
- `web.py` : dashboard routes and HTML
- `captive_portal.py` : first-boot WiFi setup access point
- `microdot.py` : web framework (bundled, microdot v2.6.2)
- `config.json` : your WiFi credentials and settings (copy `config.example.json`)

`microdot.py` is included in this folder and in the release zip. You do not need a separate download.

## Deploy with Thonny

1. Open Thonny.
2. Select the interpreter "MicroPython (Raspberry Pi Pico)" in the bottom right corner.
3. Open the Files panel (View > Files).
4. Select the five files above in the top panel.
5. Right-click the selection and select "Upload to /".
6. Press Ctrl+D in the Shell to reboot. The Shell shows the IP address.

## First-time WiFi setup

If `config.json` has no valid WiFi credentials, the Pico starts a setup access point:

1. Connect your phone or laptop to the WiFi network **TroxlerSetup** (no password).
2. A setup page opens automatically (captive portal).
3. Enter your WiFi network name, your password, and a unique hostname for this unit.
4. Tap Save. The device reboots and joins your network.
5. Reconnect to your normal WiFi and open `http://<hostname>.local`.

If you have more than one unit on the same network, give each unit a unique hostname. Examples: troxler-lab1, troxler-plant2.

If `.local` names do not resolve on a computer, use the IP address. A DHCP reservation on the router keeps the IP address stable.

## Dashboard access

Open a browser on the same network and go to `http://<IP address>/`.

The page refreshes every 30 seconds. The JSON API endpoints are:

- `http://<IP>/api/sessions` : all stored readings
- `http://<IP>/api/latest` : the most recent reading
