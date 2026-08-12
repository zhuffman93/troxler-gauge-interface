// ================================================================
//  Troxler 3241-C Network Interface -- Enclosure (board v2)
//  Slim two-part box for the 50.3 x 55.5 mm PCB. The FOUR LID SCREWS
//  pass through lid bosses, through the PCB's own mounting holes, and
//  bite into the floor standoffs -- one screw set clamps lid + board +
//  base. No corner posts, so the walls hug the board:
//    left  gap 2.5  (antenna overhang ~1.95)
//    right gap 1.35 (USB face lands FLUSH with the inner wall)
//    top/bottom gap 0.5 (D-sub flanges seat against the wall, panel-style)
//
//  HOW TO USE
//    1. Set part = "base" (then "lid"), F6, File > Export > STL.
//    2. Print: PLA/PETG, 0.2mm layers, ~20% infill.
//       BASE open-side-up, LID top-side-down -- no supports.
//    3. Assemble: board onto standoffs, lid on, 4x M3 self-tap screws
//       (~M3x25). The FIRST mount position (H1, antenna side) takes the
//       NYLON screw.
//
//  *** VERIFY *** the fit values against the real CNR25M / CNR9F / Pico.
// ================================================================

part = "both";          // "both" (exploded preview) | "base" | "lid"

/* [PCB -- board v2: USB RIGHT edge, antenna LEFT, U1+caps on BOTTOM] */
board_x  = 50.3;
board_y  = 55.5;
board_t  = 1.6;

/* [Fit -- VERIFY against real parts] */
lid_clear    = 16;      // *** VERIFY *** headroom above PCB (D-sub body)
cut_center_z = 8;       // *** VERIFY *** D-sub mating-axis height above PCB top
usb_center_z = 2;       // *** VERIFY *** USB center height above PCB top
usb_y        = 31.38;   // USB position from the TOP (DB25) board edge

/* [Shell] */
wall    = 2;
floor_t = 2;
lid_t   = 2;
gap_l   = 2.5;          // antenna overhang lives here
gap_r   = 1.35;         // = USB overhang -> port face flush with inner wall
gap_t   = 0.5;          // D-sub faces flush with board edges -> hug them
gap_b   = 0.5;
standoff_h = 4;         // clears bottom-side U1 (~1.8) + D-sub tails (~2.5)
fillet  = 2;

/* [Screws -- M3 self-tapping, ~25mm; nylon at mount[0]] */
pilot_d  = 2.5;         // self-tap pilot in the standoffs
m3_free  = 3.4;         // clearance bore through lid boss + board hole
head_d   = 6;  head_h = 2;
boss_r   = 3.4;         // lid boss around the screw
mstand_r = 3.4;         // floor standoff radius

/* [Board mount holes -- x from LEFT edge, y from TOP edge]
   H1 (NYLON, antenna side), H4 flanks; H2, H3 bottom corners */
mount = [ [7.4, 16.08], [42.9, 16.08], [5.0, 50.5], [45.3, 50.5] ];

/* [Connector cutouts -- Winford panel dims + 1mm clearance] */
db25_w = 43.4;  db25_h = 12.4;
db9_w  = 21.6;  db9_h  = 12.4;
usb_w  = 13;    usb_h  = 9;   // overmold passes the wall to reach the port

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
bx0 = wall + gap_l;              // board top-left corner in box coords
by0 = wall + gap_t;
bcx = bx0 + board_x/2;           // board center X (cutouts center on the BOARD)

module rrect(x, y, z, r){
    hull() for(i=[r, x-r]) for(j=[r, y-r]) translate([i,j,0]) cylinder(r=r, h=z);
}

// ---------------- BASE ----------------
module base(){
    difference(){
        rrect(outX, outY, baseH, fillet);
        translate([wall, wall, floor_t])
            rrect(inX, inY, inZ+1, max(0.5, fillet-wall));
        // DB25 -- top (-Y) wall, centered on the board
        translate([bcx - db25_w/2, -0.5, brdTopZ + cut_center_z - db25_h/2])
            cube([db25_w, wall+1, db25_h]);
        // DB9 -- bottom (+Y) wall
        translate([bcx - db9_w/2, outY-wall-0.5, brdTopZ + cut_center_z - db9_h/2])
            cube([db9_w, wall+1, db9_h]);
        // USB -- RIGHT (+X) wall; port face is flush with the inner wall
        translate([outX-wall-0.5, by0 + usb_y - usb_w/2, brdTopZ + usb_center_z - usb_h/2])
            cube([wall+1, usb_w, usb_h]);
    }
    // floor standoffs under the board mount holes (self-tap pilots)
    for(m = mount)
        translate([bx0+m[0], by0+m[1], floor_t])
        difference(){
            cylinder(r=mstand_r, h=standoff_h);
            translate([0,0,standoff_h-7]) cylinder(d=pilot_d, h=7+0.1);
        }
}

// centered, scaled 2D logo outline (from generated polygon file)
use <zqc_logo_poly.scad>
module logo_2d(){
    resize([logo_w, 0], auto=true)
        zqc_logo_2d();
}

// ---------------- LID ----------------
// Modeled in ASSEMBLY orientation: plate on top, bosses hanging DOWN to
// the PCB, logo raised on the outward (top) face. Screws drop in from
// the top, pass boss + board hole, and bite into the base standoffs.
// (No flips in the model -- the asymmetric side gaps mean a mirrored lid
// would NOT align. To print, rotate 180deg in the SLICER so the flat top
// lies on the bed and the bosses point up.)
module lid(){
    // hole-pattern center -- the logo centers on the 4 screws, not the lid
    hpc = [bx0 + (mount[0][0]+mount[1][0]+mount[2][0]+mount[3][0])/4,
           by0 + (mount[0][1]+mount[1][1]+mount[2][1]+mount[3][1])/4];
    union(){
        difference(){
            union(){
                rrect(outX, outY, lid_t, fillet);
                for(m = mount)
                    translate([bx0+m[0], by0+m[1], -lid_clear])
                        cylinder(r=boss_r, h=lid_clear+0.01);
            }
            for(m = mount){
                translate([bx0+m[0], by0+m[1], -lid_clear-0.1])
                    cylinder(d=m3_free, h=lid_clear+lid_t+0.2);    // screw bore
                translate([bx0+m[0], by0+m[1], lid_t-head_h])
                    cylinder(d=head_d, h=head_h+0.1);              // head recess
            }
            if(led_pipe)
                translate([bx0+led_x, by0+led_y, -lid_clear-0.1])
                    cylinder(d=led_pipe_d, h=lid_clear+lid_t+0.2);
        }
        // raised ZQC logo, right-reading, centered on the screw pattern
        translate([hpc[0], hpc[1], lid_t])
            linear_extrude(logo_h)
                if(logo_flip) mirror([0,1,0]) logo_2d();
                else          logo_2d();
    }
}

// ---------------- layout ----------------
if(part == "base" || part == "both") base();
if(part == "lid")                    lid();
if(part == "both") translate([0, 0, baseH + lid_clear + 18]) lid();

echo(str("Outer box: ", outX, " x ", outY, " x ", baseH+lid_t, " mm"));
echo(str("Cavity:    ", inX,  " x ", inY,  " x ", inZ, " mm"));
