// ================================================================
//  Troxler 3241-C Network Interface -- Enclosure (board v2)
//  Slim two-piece design (plus an optional stand) for the 52.5 x 55.5 mm PCB:
//    BASE     -- walls hug the board. The DB25 end is fully open: only a
//                low wall under the board, set back so the cable can plug
//                in all the way. The DB9 and USB openings are OPEN-TOP
//                slots, so nothing has to bridge. Prints open-side-up,
//                no supports.
//    LID      -- plate with the logo cut into the top and 4 posts under
//                it. The posts press on the PCB, so the screws clamp the
//                whole stack. A tab drops into the USB slot and forms the
//                top of the USB opening. Exported face down, posts up.
//    STAND    -- OPTIONAL. 2 brackets that clip onto the case sides and
//                hold it up when it plugs straight into the gauge. Not
//                needed with a DB25 cable. Set stand_h first.
//
//  SCREWS: 4x M3 x 20 self-tapping (pan head) -- a standard length.
//    stack: 1mm lid shoulder + post 13 + PCB 1.6 + 4.4 thread
//    engagement in the standoff pilot (5.5 available). All-metal screws
//    are fine: every hole clears the antenna keep-out on board v2.
//
//  DB25 SCREWS (direct plug-in only): 2x 4-40 socket cap screws, put
//    through the threaded DB25 flange from BEHIND, into the gauge's hex
//    posts. Turn them with a long 3/32" hex key through the two slots
//    beside the DB9. Take the hex posts off the board's DB25 first; put
//    them back to use a cable.
//
//  HOW TO USE
//    1. part = "base" / "lid" / "stand", F6, export STL each.
//    2. Print: PLA/PETG, 0.2mm, ~20% infill. All parts export the
//       way they print. No supports needed anywhere.
//    3. Assemble: board onto standoffs -> lid on -> 4x M3x20.
//
//  *** VERIFY *** fit values against the real CNR25M / CNR9F / Pico.
// ================================================================

part = "both";          // "both" | "base" | "lid" | "stand"

/* [PCB -- board v2d (52.5 x 55.5): USB RIGHT edge, antenna LEFT, U1+caps on BOTTOM] */
board_x  = 52.5;
board_y  = 55.5;
board_t  = 1.6;

/* [Fit -- VERIFY against real parts] */
lid_clear    = 13;      // *** VERIFY *** headroom above PCB; must exceed the
                        // D-sub body height (~12.5) and sets POST length
usb_y        = 31.38;   // USB position from the TOP (DB25) board edge

/* [Shell] */
wall    = 2;
floor_t = 2;
lid_t   = 2.5;          // thick enough for a 1mm shoulder under the screw heads
gap_l   = 0.5;          // antenna is fully on-board in v2d -- hug it
gap_r   = 1.35;         // = USB overhang -> port face flush with inner wall
gap_t   = 0.5;          // D-sub faces flush with board edges -> hug them
gap_b   = 0.5;
standoff_h = 4;         // clears bottom-side U1 (~1.8) + D-sub tails (~2.5)
fillet  = 2;

/* [Screws -- M3x20 self-tapping] */
pilot_d  = 2.5;         // self-tap pilot in the standoffs
pilot_depth = 5.5;      // stays 0.5 short of breaking through the floor
m3_free  = 3.4;         // clearance bore (lid + posts)
head_d   = 6;  head_h = 1.5;  // recess depth < lid_t: heads sit ~0.9mm proud
post_r   = 3.4;         // lid post outer radius
mstand_r = 3.4;         // floor standoff radius

/* [Board mount holes -- x from LEFT edge, y from TOP edge]
   H1, H4 flanks under the DB25; H2, H3 bottom corners */
mount = [ [8.5, 16.08], [44, 16.08], [6.1, 50.5], [46.4, 50.5] ];

/* [Connector cutouts -- Winford panel dims + 1mm clearance]
   The DB25 end is open from side wall to side wall. The DB9 opening runs to
   the top rim (the lid closes it). The USB opening also runs to the rim: a tab
   on the lid fills it back down to the window top, so the base has no bridge. */
db25_setback = 3.16;              // measured: DB25 end of base AND lid moves in by this
db25_lip_gap = 0.3;               // low DB25 wall stops this far below the board
db9_w  = 31.04; db9_bot  = 1.8;   // bottom = above PCB top; width measured: 4.72 wider per side than the panel cutout
usb_w  = 13;    usb_bot  = 0.5;   // window bottom, above PCB top
usb_top_drop   = 8.5;             // window top, measured DOWN from the base rim
usb_pocket     = 1.1;             // depth of an outside pocket for the cable's plug
                                  // body (0 = none; keep below wall - 0.9)
usb_pocket_h   = 10;              // pocket height, centered on the window
usb_tab_gap    = 0.2;             // lid tab clearance per side in the USB slot

/* [DB25 screw access -- hex key reaches in from the DB9 end] */
jack_x      = 23.55;    // DB25 screw distance from the connector center (47.1 / 2)
jack_z      = 6.3;      // screw height above PCB top
key_w       = 4;  key_h = 7;   // key slots in the DB9 wall (tall: forgives jack_z)
key_clear   = 1.8;      // the DB9-end lid posts stay this far from the key
jackhead_clear = 2.65;  // the DB25-end lid posts stay this far from the screw heads

/* [Optional stand -- clips into grooves on the case sides] */
stand_h     = 25;       // *** SET THIS *** gauge top to case bottom, minus any foot pads
stand_w     = 12;       // bracket width
stand_gap   = 0.25;     // clearance per side around the case
stand_arm_t = 2.2;  stand_arm_h = 15.5;
stand_y     = [14, 51]; // bracket centers along the case
groove_z    = 13;       // groove height above the case bottom
groove_d    = 0.6;  groove_hh = 0.9;   // groove depth, half height
ridge       = 0.7;      // bracket ridge (must beat stand_gap)

/* [Lid logo -- ZQC mark (generated polygons; see svg_logo_to_scad.py)] */
logo_w    = 40;
logo_h    = 0.6;        // how deep the logo is cut into the lid
logo_flip = false;

/* [Status-LED light pipe -- enable once the LED is located] */
led_pipe   = false;
led_x      = 15;        // *** VERIFY *** from LEFT board edge
led_y      = 31.38;     // *** VERIFY *** from TOP board edge
led_pipe_d = 3;

$fn = 48;

// ---------------- derived ----------------
inX  = gap_l + board_x + gap_r;
inY  = gap_t + board_y + gap_b;
inZ  = standoff_h + board_t + lid_clear;
outX = inX + 2*wall;
outY = inY + 2*wall;           // before the DB25 setback
boxL = outY - db25_setback;      // real outer length: box runs y = db25_setback..outY
baseH   = floor_t + inZ;
brdZ    = floor_t + standoff_h;
brdTopZ = brdZ + board_t;
usbZ0   = brdTopZ + usb_bot;     // USB window bottom / top
usbZ1   = baseH - usb_top_drop;
usbPk0  = (usbZ0 + usbZ1 - usb_pocket_h)/2;   // outside plug pocket bottom / top
usbPk1  = usbPk0 + usb_pocket_h;
// Board coords are KiCad style: x from the LEFT edge, y DOWN from the TOP edge.
// OpenSCAD y points UP, so x must run the other way or the box comes out as a
// mirror image (USB opening on the wrong side). bx() does that flip: always
// place board features with bx(x) and by0 + y.
function bx(x) = wall + gap_r + board_x - x;
by0 = wall + gap_t;
bcx = bx(board_x/2);             // board center X (cutouts center on the BOARD)
// hole-pattern center -- logo centers on the 4 screws, not the lid
hpc = [bx((mount[0][0]+mount[1][0]+mount[2][0]+mount[3][0])/4),
       by0 + (mount[0][1]+mount[1][1]+mount[2][1]+mount[3][1])/4];

module rrect(x, y, z, r){
    hull() for(i=[r, x-r]) for(j=[r, y-r]) translate([i,j,0]) cylinder(r=r, h=z);
}

// ---------------- BASE ----------------
module base_shell(){
    difference(){
        translate([0, db25_setback, 0])
            rrect(outX, boxL, baseH, fillet);
        translate([wall, db25_setback+wall, floor_t])
            rrect(inX, boxL - 2*wall, inZ+1, max(0.5, fillet-wall));
        // DB25 end -- top (-Y) side, open between the side walls; the low
        // wall that is left sits UNDER the board edge
        translate([wall, db25_setback-0.5, brdZ - db25_lip_gap])
            cube([inX, wall+1.5, baseH]);
        // DB9 slot -- bottom (+Y) wall
        translate([bcx - db9_w/2, outY-wall-0.5, brdTopZ + db9_bot])
            cube([db9_w, wall+1, baseH]);
        // USB slot -- board RIGHT edge = box -X wall (see bx()); port face
        // flush with inner wall. Open to the rim; the lid tab closes the top.
        translate([-0.5, by0 + usb_y - usb_w/2, usbZ0])
            cube([wall+1, usb_w, baseH]);
        if(usb_pocket > 0)
            translate([-0.5, by0 + usb_y - usb_w/2, usbPk0])
                cube([usb_pocket+0.5, usb_w, baseH]);
        // hex key slots for the DB25 screws, beside the DB9
        for(s = [-1, 1])
            translate([bcx + s*jack_x - key_w/2, outY-wall-0.5, brdTopZ + jack_z - key_h/2])
                cube([key_w, wall+1, key_h]);
        // stand grooves, both long sides
        for(y = stand_y) for(k = [0, 1])
            translate([k*outX, y + stand_w/2 + 0.5, groove_z]) mirror([k, 0, 0])
                rotate([90, 0, 0]) linear_extrude(stand_w + 1)
                    polygon([[groove_d, 0], [-groove_d, 2*groove_hh], [-groove_d, -2*groove_hh]]);
    }
}

module base(){
    // Pilots are cut last, from the whole base: they are deeper than the
    // standoffs are tall, so they must continue into the floor.
    difference(){
        union(){
            base_shell();
            // floor standoffs under the board mount holes
            for(m = mount)
                translate([bx(m[0]), by0+m[1], floor_t])
                    cylinder(r=mstand_r, h=standoff_h);
        }
        // self-tap pilots
        for(m = mount)
            translate([bx(m[0]), by0+m[1], brdZ-pilot_depth])
                cylinder(d=pilot_d, h=pilot_depth+0.1);
    }
}

// centered, scaled 2D logo outline (from generated polygon file)
use <zqc_logo_poly.scad>
module logo_2d(){
    resize([logo_w, 0], auto=true)
        zqc_logo_2d();
}

// ---------------- LID (assembly orientation: logo up, posts down) ----------------
// One post, with a flat where the DB25 screw or its hex key passes by.
module post(m){
    x = bx(m[0]);
    half = jack_x - (m[1] < board_y/2 ? jackhead_clear : key_clear);
    translate([0, 0, -lid_clear]) intersection(){
        translate([x, by0+m[1], 0]) cylinder(r=post_r, h=lid_clear + 0.01);
        translate([bcx-half, 0, 0]) cube([2*half, outY, lid_clear + 1]);
    }
}

// Screw hole. The lid prints face down, so the recess ceiling is built from
// two thin bridging steps instead of a ring in mid-air.
module screw_hole(){
    step = 0.2;
    translate([0, 0, -lid_clear-0.1]) cylinder(d=m3_free, h=lid_clear+lid_t+0.2);
    translate([0, 0, lid_t-head_h]) cylinder(d=head_d, h=head_h+0.1);
    intersection(){
        translate([0, 0, lid_t-head_h-step]) cylinder(d=head_d, h=step+0.1);
        translate([-head_d, -m3_free/2, 0]) cube([2*head_d, m3_free, lid_t]);
    }
    translate([-m3_free/2, -m3_free/2, lid_t-head_h-2*step]) cube([m3_free, m3_free, 2*step+0.1]);
}

// Tab that fills the USB slot down to the window top. Full wall thickness
// down to the plug pocket, then only the inner skin (wall - usb_pocket).
// The lid prints face down, so the tab just grows upward: no overhang.
module usb_tab(){
    y0 = by0 + usb_y - usb_w/2 + usb_tab_gap;
    w  = usb_w - 2*usb_tab_gap;
    translate([0, y0, usbPk1 - baseH]) cube([wall, w, baseH - usbPk1 + 0.01]);
    translate([usb_pocket, y0, usbZ1 - baseH]) cube([wall - usb_pocket, w, baseH - usbZ1 + 0.01]);
}

module lid(){
    difference(){
        union(){
            translate([0, db25_setback, 0])
                rrect(outX, boxL, lid_t, fillet);
            for(m = mount) post(m);
            usb_tab();
        }
        for(m = mount)
            translate([bx(m[0]), by0+m[1], 0]) screw_hole();
        if(led_pipe)
            translate([bx(led_x), by0+led_y, -0.1])
                cylinder(d=led_pipe_d, h=lid_t+0.2);
        // ZQC logo, cut in, right-reading, centered on the screw pattern
        translate([hpc[0], hpc[1], lid_t-logo_h])
            linear_extrude(logo_h + 0.1)
                if(logo_flip) mirror([0,1,0]) logo_2d();
                else          logo_2d();
    }
}

// ---------------- OPTIONAL STAND (print 2, on their sides) ----------------
// Side profile: y = 0 is the case bottom, y = -stand_h the gauge top.
module stand_profile(){
    plate = 3;  leg = 3.5;  foot_w = 12;  foot_t = 2.5;  gusset = 6;
    hw = outX/2 + stand_gap;            // inside half width
    ow = hw + stand_arm_t;
    assert(stand_h >= plate + foot_t, "stand_h is too small for this stand");
    g  = min(gusset, stand_h - plate - foot_t);
    translate([-ow, -plate]) square([2*ow, plate]);
    for(s = [0, 1]) mirror([s, 0]){
        // arm, with a lead-in at the top and a ridge that clips in the groove
        polygon([[hw, -0.1], [ow, -0.1], [ow, stand_arm_h], [hw+1, stand_arm_h],
                 [hw, stand_arm_h-1]]);
        translate([hw, groove_z]) polygon([[0.1, ridge+0.1], [-ridge, 0], [0.1, -ridge-0.1]]);
        // leg, foot, and a corner brace
        translate([ow-leg, -stand_h]) square([leg, stand_h]);
        translate([ow-foot_w+4, -stand_h]) square([foot_w, foot_t]);
        polygon([[ow-leg+0.1, -plate+0.1], [ow-leg-g, -plate+0.1], [ow-leg-g, -plate],
                 [ow-leg, -plate-g], [ow-leg+0.1, -plate-g]]);
    }
}
module stand_bracket(){ linear_extrude(stand_w) stand_profile(); }

// ---------------- layout ----------------
if(part == "base" || part == "both") base();
if(part == "lid")                       // face down, the way it prints
    translate([0, outY + db25_setback, lid_t]) rotate([180, 0, 0]) lid();
if(part == "stand")                     // print both
    for(i = [0, 1]) translate([0, i*(stand_h + stand_arm_h + 6), 0]) stand_bracket();
if(part == "both"){
    translate([0, 0, baseH + 22]) lid();
    for(y = stand_y)
        translate([outX/2, y + stand_w/2, 0]) rotate([90, 0, 0]) stand_bracket();
    echo("NOTE: part=\"both\" is a preview. Export STLs from base/lid/stand.");
}

echo(str("Outer box: ", outX, " x ", boxL, " x ", baseH+lid_t, " mm"));
echo(str("Cavity:    ", inX,  " x ", boxL - 2*wall,  " x ", inZ, " mm"));
echo(str("Screws: 4x M3x20 pan head (shoulder ", lid_t - head_h,
         "mm, engagement ", 20 - (lid_t - head_h) - lid_clear - board_t,
         "mm of ", pilot_depth, "mm pilot)"));
