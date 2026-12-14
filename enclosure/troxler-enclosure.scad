// ================================================================
//  Troxler 3241-C Network Interface -- Enclosure (board v2)
//  Slim three-piece design for the 52.5 x 55.5 mm PCB:
//    BASE     -- walls hug the board; connector openings are OPEN-TOP
//                slots (the lid closes them), so there are no bridges
//                or overhangs anywhere. Prints open-side-up.
//    LID      -- flat plate, logo up, screw counterbores. Prints flat.
//    SPACERS  -- 4 separate tubes (print standing) that sit between the
//                lid and the PCB so the screws clamp the whole stack.
//
//  SCREWS: 4x M3 x 20 self-tapping (pan head) -- a standard length.
//    stack: 1mm lid shoulder + spacer 13 + PCB 1.6 + 4.4 thread
//    engagement in the standoff pilot (5.5 available). All-metal screws
//    are fine: every hole clears the antenna keep-out on board v2.
//
//  HOW TO USE
//    1. part = "base" / "lid" / "spacers", F6, export STL each.
//    2. Print: PLA/PETG, 0.2mm, ~20% infill. Base open-side-up, lid as
//       modeled (logo up -- flip in the slicer if you prefer it on the
//       bed), spacers standing. No supports needed anywhere.
//    3. Assemble: board onto standoffs -> spacers over the holes ->
//       lid on -> 4x M3x20.
//
//  *** VERIFY *** fit values against the real CNR25M / CNR9F / Pico.
// ================================================================

part = "both";          // "both" | "base" | "lid" | "spacers"

/* [PCB -- board v2d (52.5 x 55.5): USB RIGHT edge, antenna LEFT, U1+caps on BOTTOM] */
board_x  = 52.5;
board_y  = 55.5;
board_t  = 1.6;

/* [Fit -- VERIFY against real parts] */
lid_clear    = 13;      // *** VERIFY *** headroom above PCB; must exceed the
                        // D-sub body height (~12.5) and sets SPACER length
cut_center_z = 8;       // *** VERIFY *** D-sub mating-axis height above PCB top
usb_center_z = 2;       // *** VERIFY *** USB center height above PCB top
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
m3_free  = 3.4;         // clearance bore (lid + spacers)
head_d   = 6;  head_h = 1.5;  // recess depth < lid_t: heads sit ~0.9mm proud
spacer_r = 3.4;         // spacer tube outer radius
mstand_r = 3.4;         // floor standoff radius

/* [Board mount holes -- x from LEFT edge, y from TOP edge]
   H1, H4 flanks under the DB25; H2, H3 bottom corners */
mount = [ [8.5, 16.08], [44, 16.08], [6.1, 50.5], [46.4, 50.5] ];

/* [Connector cutouts -- Winford panel dims + 1mm clearance]
   All wall openings run to the top rim (open slots closed by the lid). */
db25_w = 43.4;  db25_bot = 1.8;   // opening bottom = center - h/2 above PCB
db9_w  = 21.6;  db9_bot  = 1.8;
usb_w  = 13;    usb_bot  = -2.5;  // below PCB top: plug overmold droops

/* [Lid logo -- ZQC mark (generated polygons; see svg_logo_to_scad.py)] */
logo_w    = 40;
logo_h    = 0.8;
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
outY = inY + 2*wall;
baseH   = floor_t + inZ;
brdZ    = floor_t + standoff_h;
brdTopZ = brdZ + board_t;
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
        rrect(outX, outY, baseH, fillet);
        translate([wall, wall, floor_t])
            rrect(inX, inY, inZ+1, max(0.5, fillet-wall));
        // DB25 slot -- top (-Y) wall, open to the rim
        translate([bcx - db25_w/2, -0.5, brdTopZ + db25_bot])
            cube([db25_w, wall+1, baseH]);
        // DB9 slot -- bottom (+Y) wall
        translate([bcx - db9_w/2, outY-wall-0.5, brdTopZ + db9_bot])
            cube([db9_w, wall+1, baseH]);
        // USB slot -- board RIGHT edge = box -X wall (see bx()); port face
        // flush with inner wall
        translate([-0.5, by0 + usb_y - usb_w/2, brdTopZ + usb_bot])
            cube([wall+1, usb_w, baseH]);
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

// ---------------- LID (flat plate -- no overhangs) ----------------
module lid(){
    union(){
        difference(){
            rrect(outX, outY, lid_t, fillet);
            for(m = mount){
                translate([bx(m[0]), by0+m[1], -0.1])
                    cylinder(d=m3_free, h=lid_t+0.2);
                translate([bx(m[0]), by0+m[1], lid_t-head_h])
                    cylinder(d=head_d, h=head_h+0.1);
            }
            if(led_pipe)
                translate([bx(led_x), by0+led_y, -0.1])
                    cylinder(d=led_pipe_d, h=lid_t+0.2);
        }
        // raised ZQC logo, right-reading, centered on the screw pattern
        translate([hpc[0], hpc[1], lid_t])
            linear_extrude(logo_h)
                if(logo_flip) mirror([0,1,0]) logo_2d();
                else          logo_2d();
    }
}

// ---------------- SPACERS (print 4, standing) ----------------
module spacer(){
    difference(){
        cylinder(r=spacer_r, h=lid_clear);
        translate([0,0,-0.1]) cylinder(d=m3_free, h=lid_clear+0.2);
    }
}
module spacers(){
    for(i=[0:3]) translate([i*10, 0, 0]) spacer();
}

// ---------------- layout ----------------
if(part == "base" || part == "both") base();
if(part == "lid")     lid();
if(part == "spacers") spacers();
if(part == "both"){
    // spacers shown assembled on the board plane (solid so F6 shows them)
    for(m = mount)
        translate([bx(m[0]), by0+m[1], brdTopZ]) spacer();
    translate([0, 0, baseH + 14]) lid();
    echo("NOTE: part=\"both\" is a preview. Export STLs from base/lid/spacers.");
}

echo(str("Outer box: ", outX, " x ", outY, " x ", baseH+lid_t, " mm"));
echo(str("Cavity:    ", inX,  " x ", inY,  " x ", inZ, " mm"));
echo(str("Screws: 4x M3x20 pan head (shoulder ", lid_t - head_h,
         "mm, engagement ", 20 - (lid_t - head_h) - lid_clear - board_t,
         "mm of ", pilot_depth, "mm pilot)"));
