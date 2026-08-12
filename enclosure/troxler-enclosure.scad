// ================================================================
//  Troxler 3241-C Network Interface -- Enclosure
//  Two-part screw-together box (base + lid) for the 50.3 x 55.5 mm v2 PCB.
//
//  HOW TO USE
//    1. Install OpenSCAD (free): https://openscad.org
//    2. Open this file. Set  part = "base"  (then "lid"), press F6 to
//       render, then  File > Export > Export as STL.
//    3. Slice & print: PLA or PETG, 0.2 mm layers, ~20% infill.
//       Print the BASE open-side-up and the LID top-side-down -- no
//       supports needed.
//
//  *** VERIFY *** these four against the real CNR25M / CNR9F / Pico when
//  your boards + parts arrive -- they drive the fit. Everything else is
//  derived, so you only touch a couple of numbers.
// ================================================================

part = "both";          // "both" (exploded preview) | "base" | "lid"

/* [PCB -- board v2: 50.3 x 55.5, USB on the RIGHT edge, antenna LEFT] */
board_x  = 50.3;        // width  (RIGHT edge = USB, LEFT edge = antenna overhang)
board_y  = 55.5;        // depth  (TOP edge = DB25, BOTTOM = DB9)
board_t  = 1.6;
// The Pico overhangs both side edges (antenna ~1.95mm left, USB 1.35mm
// right) -- the board_gap air around the PCB absorbs this. U1 + caps are
// on the BOTTOM face; standoff_h must clear the SOIC (~1.8mm) and the
// D-sub pin tails (~2.5mm) -- 4mm does.

/* [Fit -- VERIFY against real parts] */
lid_clear    = 16;      // *** VERIFY *** headroom above PCB for tallest part (D-sub body)
cut_center_z = 8;       // *** VERIFY *** D-sub mating-axis height above PCB top surface
usb_center_z = 2;       // *** VERIFY *** USB connector center height above PCB top
usb_y        = 31.38;   //  USB position measured from the TOP (DB25) edge

/* [Shell] */
wall      = 2;
floor_t   = 2;
lid_t     = 2;
board_gap = 6;          // gap: PCB edge -> inner wall (leaves room for corner posts)
standoff_h= 4;          // PCB height above floor (clears the pin tails underneath)
fillet    = 3;          // outer vertical-edge radius

/* [Screws -- M3 self-tapping] */
post_r   = 3;           // corner lid-post radius
pilot_d  = 2.5;         // self-tap pilot hole for M3 into plastic
mstand_r = 3;           // board-standoff radius
m3_free  = 3.4;         // M3 clearance hole (through the lid)
head_d   = 6;           // M3 head counterbore dia
head_h   = 2;

/* [Board mount holes -- x from LEFT edge, y from TOP/DB25 edge]
   H1 (nylon), H4 flanks under the DB25; H2, H3 bottom corners */
mount = [ [7.4, 16.08], [42.9, 16.08], [5.0, 50.5], [45.3, 50.5] ];

/* [Connector cutout sizes -- Winford panel dims + 1 mm clearance] */
db25_w = 43.4;  db25_h = 12.4;
db9_w  = 21.6;  db9_h  = 12.4;
usb_w  = 13;    usb_h  = 9;   // sized for the plug OVERMOLD to pass the wall

/* [Lid logo -- ZQC mark] */
// The mark comes from zqc_logo_poly.scad, GENERATED from zqc_logo.svg by
// svg_logo_to_scad.py (OpenSCAD 2021.01's own SVG import makes a broken
// mesh that fails CSG). Re-run that script if the SVG artwork changes.
logo_w    = 45;         // logo width on the lid (aspect ratio kept)
logo_h    = 0.8;        // raised emboss height
logo_flip = false;      // set true only if the logo renders mirrored

/* [Status-LED light pipe -- turn on once you locate the Pico LED] */
led_pipe   = false;     // set true to add the hole
led_x      = 15;        // *** VERIFY *** LED position from LEFT/USB edge
led_y      = 41.58;     // *** VERIFY *** LED position from TOP/DB25 edge
led_pipe_d = 3;

$fn = 48;

// ---------------- derived geometry ----------------
inX  = board_x + 2*board_gap;
inY  = board_y + 2*board_gap;
inZ  = standoff_h + board_t + lid_clear;
outX = inX + 2*wall;
outY = inY + 2*wall;
baseH   = floor_t + inZ;             // base outer height (walls reach cavity top)
brdZ    = floor_t + standoff_h;      // PCB underside Z
brdTopZ = brdZ + board_t;            // PCB top-surface Z
bx0 = wall + board_gap;              // PCB top-left corner, enclosure X
by0 = wall + board_gap;              // PCB top-left corner, enclosure Y

posts = [ [wall+post_r,        wall+post_r],
          [outX-wall-post_r,   wall+post_r],
          [wall+post_r,        outY-wall-post_r],
          [outX-wall-post_r,   outY-wall-post_r] ];

// rounded rectangular prism (vertical-edge radius r), rising from z=0
module rrect(x, y, z, r){
    hull() for(i=[r, x-r]) for(j=[r, y-r]) translate([i,j,0]) cylinder(r=r, h=z);
}

// ---------------- BASE ----------------
module base(){
    difference(){
        rrect(outX, outY, baseH, fillet);                                  // outer solid
        translate([wall, wall, floor_t])                                   // hollow cavity
            rrect(inX, inY, inZ+1, max(0.5, fillet-wall));
        // DB25 cutout -- top (-Y) wall
        translate([outX/2 - db25_w/2, -0.5, brdTopZ + cut_center_z - db25_h/2])
            cube([db25_w, wall+1, db25_h]);
        // DB9 cutout -- bottom (+Y) wall
        translate([outX/2 - db9_w/2, outY-wall-0.5, brdTopZ + cut_center_z - db9_h/2])
            cube([db9_w, wall+1, db9_h]);
        // USB cutout -- RIGHT (+X) wall (board v2: Pico USB exits right)
        translate([outX-wall-0.5, by0 + usb_y - usb_w/2, brdTopZ + usb_center_z - usb_h/2])
            cube([wall+1, usb_w, usb_h]);
    }
    // corner lid-posts (pilot-drilled from the top)
    for(p = posts)
        translate([p[0], p[1], floor_t])
        difference(){
            cylinder(r=post_r, h=inZ);
            translate([0,0,inZ-14]) cylinder(d=pilot_d, h=14+0.1);
        }
    // board standoffs (pilot-drilled from the top)
    for(m = mount)
        translate([bx0+m[0], by0+m[1], floor_t])
        difference(){
            cylinder(r=mstand_r, h=standoff_h);
            translate([0,0,standoff_h-7]) cylinder(d=pilot_d, h=7+0.1);
        }
}

// centered, scaled 2D logo outline (zqc_logo_2d comes from the generated
// polygon file -- already centered on the origin)
use <zqc_logo_poly.scad>
module logo_2d(){
    resize([logo_w, 0], auto=true)
        zqc_logo_2d();
}

// ---------------- LID ----------------
module lid(){
    union(){
        difference(){
            rrect(outX, outY, lid_t, fillet);
            for(p = posts){
                translate([p[0], p[1], -0.1]) cylinder(d=m3_free, h=lid_t+0.2);        // shaft
                translate([p[0], p[1], lid_t-head_h]) cylinder(d=head_d, h=head_h+0.1);// head recess
            }
            // optional status-LED light pipe (hole through the lid over the Pico LED)
            if(led_pipe)
                translate([bx0+led_x, by0+led_y, -0.1]) cylinder(d=led_pipe_d, h=lid_t+0.2);
        }
        // raised ZQC logo on the lid top. import() has no center option in
        // OpenSCAD 2021.01, so shift the measured artwork center to the
        // origin first; resize then scales about the origin, keeping it
        // centered. (mirror() must never get a zero vector -- it degenerates.)
        translate([outX/2, outY/2, lid_t])
            linear_extrude(logo_h)
                if(logo_flip) mirror([0,1,0]) logo_2d();
                else          logo_2d();
    }
}

// ---------------- layout ----------------
if(part == "base" || part == "both") base();
if(part == "lid")                    lid();
if(part == "both") translate([0, 0, baseH + 15]) lid();   // floating lid = exploded preview

// quick sanity echoes (shown in the OpenSCAD console)
echo(str("Outer box: ", outX, " x ", outY, " x ", baseH+lid_t, " mm"));
echo(str("Cavity:    ", inX,  " x ", inY,  " x ", inZ, " mm"));
