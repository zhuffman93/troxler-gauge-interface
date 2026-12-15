# Hardware (KiCad)

KiCad 10 project for the interface board.

## Board v2.1 (current)

- 52.5 x 55.5 mm, 2 copper layers, 1.6 mm thick
- Raspberry Pi Pico W soldered on its castellated edge pads. The USB port overhangs the right edge by 1.35 mm. The antenna sits at the left edge inside a copper keepout.
- MAX3232 (SOIC-16) and five 0603 capacitors mount on the bottom face. A triangle on the bottom silkscreen marks pin 1 of U1. Hold the board bottom side up with the DB25 edge away from you: pin 1 is the top-right corner of U1.
- Winford CNR25M (DB25 male, gauge side) and CNR9F (DB9 female, printer side). Both are right-angle parts with plated board-lock holes. Solder the locks for strength.
- Four M3 mounting holes (H1 to H4). The enclosure screws pass through these holes.
- The board gets power from the Pico USB port only.

Board v1 (62 x 72 mm) is preserved at the git tag `pcb-v1`.

## Board v2: do not fit U1

Boards marked "v2" on the top silkscreen have a mirrored MAX3232 footprint. The part went to the bottom face by a change of layer names only, so KiCad did not mirror the pads. No orientation of a real MAX3232 fits. A soldered part connects 3.3 V and ground to the wrong pins.

Board v2.1 corrects this. U1 and C1 to C5 are the library footprints, flipped to the bottom face by KiCad. C1, C2 and C4 are mirrored to match U1, and the MAX3232 nets are re-routed. The netlist did not change. It is the same as on board v1.

The DRC check "Footprint doesn't match copy in library" is off in this project because J1, J2 and A1 have intentional changes. That check finds this type of error.

## Fabrication outputs

The repository ignores `hardware/fab/`. Regenerate the Gerber and drill files from the board file:

```bash
kicad-cli pcb export gerbers --output fab/ --layers "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts" troxler-interface-pcb.kicad_pcb
kicad-cli pcb export drill --output fab/ --format excellon --drill-origin absolute --excellon-units mm troxler-interface-pcb.kicad_pcb
```

Order settings: 2 layers, 1.6 mm, 1 oz copper. HASL works. ENIG gives a flatter finish for the SOIC pins and the Pico castellations.

## Datasheets

`datasheets/` holds the Winford CNR connector drawing and the D-sub panel cutout drawing.
