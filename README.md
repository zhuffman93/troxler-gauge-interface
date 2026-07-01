# Troxler gauge interface

Network interface for the Troxler 3241-C asphalt content gauge. Replaces the
gauge's dot-matrix printer with a small board (Raspberry Pi Pico W) that:

- reads the gauge's RS-232 serial output
- parses test readings
- serves a web dashboard for viewing readings from a browser
- forwards print jobs to any network printer (raw socket, port 9100)

## Status

Protocol not yet confirmed — see [docs/PROTOCOL.md](docs/PROTOCOL.md) for the
bench test plan and findings.

## Repo layout

- `firmware/` — MicroPython firmware for the Pico W
- `hardware/` — KiCad PCB design (MAX3232 level shifter, DB25 connector, Pico W carrier)
- `enclosure/` — 3D-printable case files
- `docs/` — protocol notes, wiring diagrams, build instructions

## Hardware needed

- Raspberry Pi Pico W
- MAX3232 RS-232 level shifter (breakout or onboard once PCB exists)
- DB25 connector (mates with the gauge's printer/computer port)

## License

TBD — intended to be fully open source.
