# Hardware (KiCad)

This folder holds the KiCad 10 project for the interface board.

## Board v2.1 (current)

- The board is 52.5 x 55.5 mm. It has 2 copper layers and is 1.6 mm thick.
- The top silkscreen shows the mark `v2.1`.
- A1 is a Raspberry Pi Pico W. Its castellated edge pads solder directly to the board.
- The USB port of the Pico extends 1.35 mm past the right edge of the board.
- The antenna of the Pico is at the left edge, inside a copper keepout.
- U1 is a MAX3232 (SOIC-16). U1 and five 0603 capacitors are on the bottom face.
- A triangle on the bottom silkscreen marks pin 1 of U1. Hold the board bottom side up, with the DB25 edge away from you. Pin 1 is then the top-right corner of U1.
- J1 is a Winford CNR25M (DB25 male, gauge side). J2 is a Winford CNR9F (DB9 female, printer side).
- J1 and J2 are right-angle parts with plated board-lock holes. Solder the board locks for strength.
- The board has four M3 mounting holes (H1 to H4). The enclosure screws go through these holes.
- The board gets power from the USB port of the Pico only.

## Earlier revisions

This repository keeps only the current board. Do not use these boards:

- v1 (62 x 72 mm, no revision mark) is too large for the space behind the gauge. It has the same circuit as v2.1. It was the prototype for the firmware tests.
- v2 (mark `v2`) has a mirrored MAX3232 footprint. The part moved to the bottom face by a change of layer names only, so KiCad did not mirror the pads. No orientation of a real MAX3232 fits. A soldered part connects 3.3 V and ground to the wrong pins. v2.1 corrects the footprint. The netlist did not change.

## Design rule check

The DRC check `Footprint doesn't match copy in library` is on. It finds a footprint that has a mirror error or a change by mistake. J1, J2, and A1 have intentional changes, so the project excludes their three warnings. Do not exclude a warning for a different footprint before you know its cause.

H1 to H4 are on the board only. The schematic has no symbols for them. The schematic parity check shows four `Extra footprint` warnings for these holes. These warnings are correct. If you use Update PCB from Schematic, do not let KiCad delete footprints that have no symbols.

## Fabrication outputs

The repository ignores `hardware/fab/`. Make the Gerber files and the drill file from the board file:

```bash
kicad-cli pcb export gerbers --output fab/ --layers "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts" troxler-interface-pcb.kicad_pcb
kicad-cli pcb export drill --output fab/ --format excellon --drill-origin absolute --excellon-units mm troxler-interface-pcb.kicad_pcb
```

Order settings: 2 layers, 1.6 mm, 1 oz copper. A HASL finish works. An ENIG finish is flatter for the SOIC pins and the Pico castellations.

## Datasheets

`datasheets/` holds the Winford CNR connector drawing and the D-sub panel cutout drawing.
