# Enclosure

This folder holds a printed enclosure for board v2.1. The enclosure has a base and a lid. A stand is optional. One OpenSCAD file, `troxler-enclosure.scad`, makes all parts. The outer size is 58.35 x 57.34 x 23.1 mm.

## Parts

- **base** : The walls are close to the board. The DB25 end is open, so the gauge connector can connect fully. A low wall is below the board edge at that end. The DB9 opening and the USB opening are open at the top, so the print has no bridges.
- **lid** : The lid is a plate with four posts below it. The ZQC logo is a cut in the top face. The posts push on the board, so the screws clamp the full stack. A tab below the lid goes into the USB opening and makes the top of that opening.
- **stand** (optional) : The stand is two brackets. The brackets clip into the grooves on the sides of the base. They support the enclosure when it connects directly to the gauge. A DB25 cable does not need the stand.

## Print

The `stl/` folder has STL files for the base and the lid. These files agree with the values in `troxler-enclosure.scad`. Use OpenSCAD only to change a value or to make the stand.

To make an STL file:

1. Open `troxler-enclosure.scad` in OpenSCAD.
2. Set `part = "base"`.
3. Press F6.
4. Export the STL file (File > Export > Export as STL).
5. Do steps 2 to 4 again with `part = "lid"`.
6. For the stand, set `stand_h` first. Then do steps 2 to 4 again with `part = "stand"`.

`stand_h` is the distance from the top of the gauge to the bottom of the enclosure.

Print settings: PLA or PETG, 0.2 mm layers, 20 percent infill, no supports.

Do not rotate the parts in the slicer. Each file has the correct position for the print. The base has its open side up. The lid has its top face down and its posts up. Each bracket is on its side.

Do not mirror the lid in the slicer. A mirrored lid does not fit the base.

## Assembly

1. Put the board on the standoffs in the base.
2. Align the tab of the lid with the USB opening.
3. Lower the lid straight down to the base. Each post goes to a mounting hole.
4. Install four M3 x 20 pan head self-tapping screws. The screw heads are about 1 mm above the lid.

The OpenSCAD console shows the screw calculation. If you change `lid_clear`, read that line again for the new screw length.

## Connection to the gauge

**With a DB25 cable (female to male):** Keep the hex posts on the DB25 connector of the board. The screws of the cable go into the hex posts. You do not need the stand.

**Direct connection:**

1. Remove the two hex posts from the DB25 connector of the board. If they stay, they hit the hex posts on the gauge.
2. Before you install the lid, put a 4-40 socket cap screw into each threaded DB25 flange hole from behind.
3. Keep the screw tips inside the flange.
4. Push the enclosure fully to the gauge connector.
5. Put a long 3/32 inch hex key through each key slot beside the DB9 opening.
6. Tighten the two screws in turns, a small amount each time.

## Fit values

The current values fit a real board, a micro-USB cable, and a DB9 cable in a PETG-GF print. If you change a part, check these values again:

- `lid_clear` : the space above the board. This value also sets the post length.
- `usb_bot`, `usb_top_drop`, `usb_pocket` : the USB opening and the outside pocket for the plug body.
- `db9_w`, `db9_bot` : the DB9 opening.
- `jack_z` : the height of the DB25 screws above the board. The key slots have their center at this height.
- `stand_h` : no measurement yet. Set this value before you print the stand.

## Logo

`svg_logo_to_scad.py` makes `zqc_logo_poly.scad` from `zqc_logo.svg`. If the logo art changes, run the script again. Do not import the SVG file directly in OpenSCAD. The import makes a mesh with errors, and boolean operations fail.
