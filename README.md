# Troxler gauge interface

This repository holds a network interface kit by ZQC Testing for the Troxler 3241-C asphalt content gauge. The gauge prints to a dot-matrix printer through an RS-232 port. The kit puts a small board between the gauge and the printer.

The board does these tasks:

- It reads the serial output from the gauge.
- It stores each printout: results, calibrations, stat tests, drift tests, and other reports.
- It shows the printouts on a web dashboard on the local network.
- It lets a browser print them again or save them as a PDF file.
- It sends every byte to the dot-matrix printer in real time.

## Status

- Firmware: v1.0.0 is the current release. `firmware/` has newer code that reads more types of printouts and uses less memory. The newer code passes tests on a PC and on MicroPython v1.28.0. It still needs a test on a gauge.
- Board: v2.1 (52.5 x 55.5 mm) works in a complete unit with the enclosure. Do not use an earlier board (see `hardware/README.md`).
- Enclosure: a printed base and lid (PETG-GF) fit the board. The optional stand still needs a height measurement on a gauge.

## Repository layout

- `firmware/` : MicroPython firmware for the Raspberry Pi Pico W
- `hardware/` : KiCad project and connector datasheets
- `enclosure/` : OpenSCAD model, STL files for the base and the lid, and the ZQC logo source
- `docs/` : gauge protocol notes and wiring guide
- `tools/` : scripts that make the compiled firmware files and the copy of the web framework for the Pico

## Bill of materials (one unit)

| Ref | Part | Example part number |
|-----|------|---------------------|
| A1 | Raspberry Pi Pico W | SC0918 |
| U1 | MAX3232 transceiver, SOIC-16, ESD protected | MAX3232ECDR |
| C1 to C5 | 100 nF ceramic capacitor, 0603, X7R | CL10B104KO8NNNC |
| J1 | DB25 male, right angle, board lock | Winford CNR25M |
| J2 | DB9 female, right angle, board lock | Winford CNR9F |
| enclosure | printed base and lid | see `enclosure/` |
| screws | M3 x 20 pan head, self-tapping, 4 pieces | |
| power | USB wall adapter and micro-USB cable | |

For a direct connection to the gauge, you also need two 4-40 socket cap screws and a long 3/32 inch hex key. See `enclosure/README.md`.

## License

The firmware, the board design, and the enclosure design are free and open source under the MIT license. Copyright ZQC Testing. See `LICENSE`.

`firmware/microdot.py` is microdot v2.6.2 by Miguel Grinberg, without its docstrings. It also uses the MIT license. See `firmware/LICENSE-microdot.txt`.
