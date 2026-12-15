# Enclosure

Two-piece printed case for the v2 board, plus an optional stand. One OpenSCAD file, `troxler-enclosure.scad`, generates all parts. Outer size: 58.35 x 57.34 x 23.1 mm.

## Parts

- **base** : The walls hug the board. The DB25 end is open so that the cable can plug in fully. A low wall sits under the board edge there. The DB9 and USB openings are open-top slots, so nothing in the print has to bridge.
- **lid** : A plate with the ZQC logo cut into the top and four posts under it. The posts press on the board, so the screws clamp the full stack. A tab under the lid drops into the USB slot and forms the top of the USB opening. Line the tab up with the slot and put the lid straight down.
- **stand** (optional) : Two brackets. They clip into the grooves on the sides of the base and hold the case up when it plugs straight into the gauge. You do not need the stand with a DB25 cable.

## Print

1. Open `troxler-enclosure.scad` in OpenSCAD.
2. Set `part = "base"`. Press F6. Export the STL (File > Export > Export as STL).
3. Repeat for `part = "lid"`. For the stand, set `stand_h` first, then use `part = "stand"`. `stand_h` is the distance from the gauge top to the bottom of the case.
4. Slice and print: PLA or PETG, 0.2 mm layers, 20 percent infill, no supports.
5. Do not rotate the parts. They export the way they print: base open side up, lid face down with the posts up, stand brackets on their sides.

Do not mirror the lid in the slicer. The screw pattern is not symmetric. A mirrored lid does not align.

## Assembly

1. Put the board on the floor standoffs.
2. Put the lid on. The posts sit over the mounting holes.
3. Install four M3 x 20 pan head self-tapping screws. The heads sit about 1 mm proud of the lid.

The compile output shows the screw math. If you change `lid_clear`, check the echo line for the new screw length.

## Connect to the gauge

**With a DB25 cable (female to male):** Keep the hex posts on the DB25 of the board. The cable screws into them. You do not need the stand.

**Directly:**

1. Remove the two hex posts from the DB25 of the board. They would hit the hex posts on the gauge.
2. Before you put the lid on, put a 4-40 socket cap screw in each threaded hole of the DB25 flange, from behind. Keep the tips inside the flange.
3. Push the case fully onto the gauge connector.
4. Put a long 3/32 inch hex key through the slots beside the DB9. Tighten each screw a little at a time.

## Fit values

The current values fit a real board, a micro-USB cable and a DB9 cable on a PETG-GF print. Check them again if you change parts:

- `lid_clear` : headroom over the board. This value also sets the post length.
- `usb_bot`, `usb_top_drop`, `usb_pocket` : the USB opening and the outside pocket for the plug body.
- `db9_w`, `db9_bot` : the DB9 opening.
- `jack_z` : height of the DB25 screws over the board. The key slots are centered on it.
- `stand_h` : not measured yet. Set it before you print the stand.

## Logo

`zqc_logo_poly.scad` is generated from `zqc_logo.svg` by `svg_logo_to_scad.py`. Run the script again if the logo art changes. Do not import the SVG in OpenSCAD directly. The import makes a broken mesh that fails boolean operations.
