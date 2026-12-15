# Troxler gauge interface

A network interface kit for the Troxler 3241-C asphalt content gauge. The gauge normally prints to a dot-matrix printer through an RS-232 port. This kit puts a small board between the gauge and the printer. The board:

- reads the serial output from the gauge
- parses each measurement and calibration
- serves a web dashboard on the local network
- prints readings or saves them as PDF from any browser
- forwards every byte to the original dot-matrix printer in real time

## Status

- Firmware: v1.0.0 released and tested against a real gauge.
- Board: v1 (62 x 72 mm) assembled and tested. Board v2 (52.5 x 55.5 mm) was made, but its MAX3232 footprint is mirrored (see `hardware/README.md`). Board v2.1 corrects the footprint and is ready for fabrication.
- Enclosure: two-piece printed design with an optional stand. The base and lid are printed (PETG-GF) and fit-checked on the board. The stand still needs its height measured on a gauge.

## Repository layout

- `firmware/` : MicroPython firmware for the Raspberry Pi Pico W
- `hardware/` : KiCad project, connector datasheets, fabrication outputs
- `enclosure/` : OpenSCAD enclosure and the ZQC logo source
- `docs/` : gauge protocol notes and wiring reference

## Bill of materials (one unit)

| Ref | Part | Example part number |
|-----|------|---------------------|
| A1 | Raspberry Pi Pico W | SC0918 |
| U1 | MAX3232 transceiver, SOIC-16, ESD protected | MAX3232ECDR |
| C1 to C5 | 100 nF ceramic capacitor, 0603, X7R | CL10B104KO8NNNC |
| J1 | DB25 male, right angle, board lock | Winford CNR25M |
| J2 | DB9 female, right angle, board lock | Winford CNR9F |
| screws | M3 x 20 pan head, self tapping, 4 pieces | |
| power | USB wall adapter and micro-USB cable | |

## License

MIT
