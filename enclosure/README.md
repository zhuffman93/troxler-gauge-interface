# Enclosure

Three-piece printed case for the v2 board. One OpenSCAD file, `troxler-enclosure.scad`, generates all parts. Outer size: 58.35 x 60.5 x 23.1 mm.

## Parts

- **base** : The walls hug the board. The connector openings are open-top slots. The lid closes the slots. No part of the print overhangs.
- **lid** : A flat plate with the raised ZQC logo. The logo centers on the four screw holes.
- **spacers** : Four tubes. They sit between the lid and the board, so the screws clamp the full stack.

## Print

1. Open `troxler-enclosure.scad` in OpenSCAD.
2. Set `part = "base"`. Press F6. Export the STL (File > Export > Export as STL).
3. Repeat for `part = "lid"` and `part = "spacers"`.
4. Slice and print: PLA or PETG, 0.2 mm layers, 20 percent infill, no supports.
5. Print the base open side up. Print the lid logo side up, then rotate it 180 degrees in the slicer so the flat side is on the bed. Print the spacers standing.

Do not mirror the lid in the slicer. The screw pattern is not symmetric. A mirrored lid does not align.

## Assembly

1. Put the board on the floor standoffs.
2. Put one spacer over each mounting hole.
3. Put the lid on.
4. Install four M3 x 20 pan head self-tapping screws. The heads sit about 1 mm proud of the lid.

The compile output shows the screw math. If you change `lid_clear`, check the echo line for the new screw length.

## Fit values

Verify these values against real parts before a final print. The file marks them with `*** VERIFY ***`:

- `lid_clear` : headroom over the board. This value also sets the spacer length.
- `cut_center_z` : height of the D-sub opening center over the board.
- `usb_center_z` : height of the USB opening center over the board.

## Logo

`zqc_logo_poly.scad` is generated from `zqc_logo.svg` by `svg_logo_to_scad.py`. Run the script again if the logo art changes. Do not import the SVG in OpenSCAD directly. The import makes a broken mesh that fails boolean operations.
