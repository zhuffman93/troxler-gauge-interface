# Hardware (KiCad)

KiCad 10 project for the interface board.

## Board v2 (current)

- 52.5 x 55.5 mm, 2 copper layers, 1.6 mm thick
- Raspberry Pi Pico W soldered on its castellated edge pads. The USB port overhangs the right edge by 1.35 mm. The antenna sits at the left edge inside a copper keepout.
- MAX3232 (SOIC-16) and five 0603 capacitors mount on the bottom face.
- Winford CNR25M (DB25 male, gauge side) and CNR9F (DB9 female, printer side). Both are right-angle parts with plated board-lock holes. Solder the locks for strength.
- Four M3 mounting holes (H1 to H4). The enclosure screws pass through these holes.
- The board gets power from the Pico USB port only.

Board v1 (62 x 72 mm) is preserved at the git tag `pcb-v1`.

## Fabrication outputs

The repository ignores `hardware/fab/`. Regenerate the Gerber and drill files from the board file:

```bash
kicad-cli pcb export gerbers --output fab/ --layers "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts" troxler-interface-pcb.kicad_pcb
kicad-cli pcb export drill --output fab/ --format excellon --drill-origin absolute --excellon-units mm troxler-interface-pcb.kicad_pcb
```

Order settings: 2 layers, 1.6 mm, 1 oz copper. HASL works. ENIG gives a flatter finish for the SOIC pins and the Pico castellations.

## Datasheets

`datasheets/` holds the Winford CNR connector drawing and the D-sub panel cutout drawing.
