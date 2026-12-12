"""Build the BMO enclosure for the bmo-diy electronics from brenpoly's Printables model 1582055.

The source model ("BMO from Adventure Time - Local AI Agent Project", CC BY-NC 4.0) was made
for a Raspberry Pi 5 with a 5" screen. This script keeps its look at 1:1 scale and changes
only what the bmo-diy parts need:

- body: the inner shelf at y = 0..2.5 is removed, the depth grows by SPLICE_D mm through a
  plain band of the side walls (no feature is scaled or stretched), two speaker cradles face
  the side grilles, five hidden floor vents are cut between the legs and a power-cable
  channel joins the hatch opening to one of the back slots;
- hatch frame: a notch lets the power cable slide into that channel;
- hatch door: four standoffs carry the Raspberry Pi 3 A+ with the WM8960 HAT;
- faceplate: untouched (its mesh is not manifold); the new pieces that sit on its back
  (screen-mask bosses and the camera pocket) are separate meshes that Bambu Studio merges
  with it, because they are parts of the same object in the project;
- new parts: the screen mask that fills the 109.5 x 65.5 face window and holds the
  Waveshare 2.4" LCD, and two retainers that keep the decorative buttons in place.

Every part is also checked against envelope dummies of the electronics in the assembled
pose (see `check_fit`). The report goes to <out>/build_report.json.

Frame of the source files, kept here: x to BMO's right as seen from the front, y up,
z towards the viewer; the face of the faceplate is at z = +3. Units: mm (the source STLs
are in metres).

Usage: python build_case.py <original_dir> <out_dir>
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, Manifold, Mesh

SEG = 48

# --------------------------------------------------------------------------------------
# Source model, measured on the STLs (mm)
# --------------------------------------------------------------------------------------
WALL_IN = 68.5            # inner face of the side walls, |x|
FLOOR_IN = -87.5          # inner face of the floor
BACK_IN = -54.3           # inner face of the back plate (before the splice)
DOOR_IN = -56.5           # inner face of the hatch door (before the splice)
FACE_BACK = -3.0          # back face of the faceplate plate (button flanges are flush with it)
WIN_C = (0.0, 38.75)      # centre of the 109.5 x 65.5 face window, corner radius 8
WIN_W, WIN_H, WIN_R = 109.5, 65.5, 8.0
CAM_HOLE = (38.75, -12.0)  # 8 x 8 camera hole right of the slot; 8.9 x 8.9 x 2 counterbore behind
VENT_SLOT_X = (18.8, 29.8)  # one of the five 11 x 50 back slots (y 16.8..66.7)
HATCH_TOP = -3.8          # top edge of the hatch opening in the back plate
HATCH_FRAME_TOP = -54.0   # inner end of the hatch frame (before the splice)
ROSETTE = (50.6, -30.2)   # centre (y, z) of the 8-hole grille on each side wall

# --------------------------------------------------------------------------------------
# Changes
# --------------------------------------------------------------------------------------
SPLICE_Z = -50.0          # plain band of the side walls: nothing crosses it
SPLICE_D = 10.0           # extra depth

# Raspberry Pi 3 Model A+ (RP-008330 mechanical drawing), mounted on the hatch door,
# component side towards the face, turned 180 deg: GPIO header at the bottom, micro-USB on top.
PI_W, PI_H, PI_T = 65.0, 56.0, 1.4
PI_X0, PI_YB = -32.5, -62.0  # world x of the board's left edge, world y of the header edge
STANDOFF_H, STANDOFF_D, PILOT_D = 6.0, 5.6, 2.2   # M2.5 x 6 self-tapping screws
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]
USB_PX = 10.6             # micro-USB centre on the board's long edge (drawing x)
CSI_PX, CSI_PY = 45.0, (0.0, 22.0)
HAT_GAP = 11.0            # Pi board top to HAT board bottom (2x20 header); 20 = worst case checked
HAT_W, HAT_H, HAT_T = 65.0, 30.0, 1.6   # Waveshare WM8960 Audio HAT (pHAT size, holes 58 x 23)

# Waveshare 8 ohm 5 W speaker: box 92 x 36 x 21, mounting ears at the back corners (100 x 45)
SPK_L, SPK_W, SPK_T = 92.0, 36.0, 21.0
CORNER_Y = 66.0          # above |y| = 66 the inner cavity narrows into the thick rounded corners
SPK_YC = CORNER_Y - 0.3 - SPK_L / 2   # box top just under the upper corner: upper driver ~7 mm under
SPK_ZC = -33.5                        # the side-grille centre; front edge clear of the camera pocket
SPK_CL = 0.4

# Waveshare 2.4" LCD module (18366): PCB 70.5 x 43.3, holes 2.5 from the sides,
# 3.0 from the top and 2.5 from the bottom edge, panel 60.26 x 42.72 x 3.85,
# active area 48.96 x 36.72, 2.15 mm right of and 0.58 mm above the PCB centre
# (pins on the left, front view).
LCD_W, LCD_H, LCD_PCB_T, LCD_GLASS_T = 70.5, 43.3, 1.6, 3.85
LCD_ACT_OFF = (2.15, 0.58)
MASK_VIEW = (47.6, 35.4)  # opening: active area minus 0.68 mm a side, hides the edge pixels
MASK_FRONT = 2.0          # mask face 1 mm behind the faceplate face
MASK_PLATE_T = 1.2
MASK_SKIRT_T = 1.6
MASK_BACK = -9.1          # back edge of the skirt = tip of the faceplate bosses
MASK_BOSSES = [(-40.0, 74.5), (40.0, 74.5), (-18.0, 2.8), (18.0, 2.8)]
BOSS_D = 6.0

# OV5647 camera (25 x 24, 8 x 8 lens holder), turned 180 deg so its flat leaves upwards.
CAM_W, CAM_H = 25.0, 24.0
CAM_LENS_FROM_EDGE = (9.5, 12.6)   # lens centre from the board's top edge: range accepted

OUT_PARTS = {}


# --------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------
def load_tm(src, name):
    tm = trimesh.load(Path(src) / f"{name}_bmo.stl", process=True)
    tm.apply_scale(1000.0)
    return tm


def to_m(tm):
    return Manifold(Mesh(vert_properties=np.asarray(tm.vertices, np.float32),
                         tri_verts=np.asarray(tm.faces, np.uint32)))


def to_tm(m):
    mesh = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)


def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def cyl(x, y, z0, z1, d, seg=SEG):
    return Manifold.cylinder(z1 - z0, d / 2, d / 2, seg).translate((x, y, z0))


def rrect(cx, cy, w, h, r, z0, z1):
    cs = CrossSection.square((w - 2 * r, h - 2 * r), center=True).offset(r, join_type=_round(), quality=SEG)
    return Manifold.extrude(cs.translate((cx, cy)), z1 - z0).translate((0, 0, z0))


def _round():
    from manifold3d import JoinType
    return JoinType.Round


def poly(points):
    """CrossSection from one contour; turned counter-clockwise (manifold fills the positive side)."""
    pts = [tuple(map(float, q)) for q in points]
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    return CrossSection([pts if area > 0 else pts[::-1]])


def prism_xy(points, z0, z1):
    """Extrude a polygon given in the xy plane."""
    return Manifold.extrude(poly(points), z1 - z0).translate((0, 0, z0))


def hull_circles(pts, d, z0, z1):
    return Manifold.batch_hull([cyl(x, y, z0, z1, d) for x, y in pts])


def union(ms):
    ms = [m for m in ms if m is not None]
    return Manifold.batch_boolean(ms, _op_add())


def _op_add():
    from manifold3d import OpType
    return OpType.Add


def pi_to_world(px, py):
    """Pi drawing coordinates (component side up, header at the top) -> world, board turned 180 deg."""
    return PI_X0 + PI_W - px, PI_YB + PI_H - py


def back_shift(z):
    return z - SPLICE_D if z < SPLICE_Z else z


USB_X = pi_to_world(USB_PX, 0)[0]
PI_Z0 = back_shift(DOOR_IN) + STANDOFF_H          # underside of the Pi board
BACK_IN_S = back_shift(BACK_IN)


# --------------------------------------------------------------------------------------
# body
# --------------------------------------------------------------------------------------
def speaker_cradle(side):
    """Cradle against one side wall: two end walls and four z stops.

    The box goes in sideways (towards the wall) with the faceplate off and is held there with
    double-sided foam tape on its front face. There are no snap fingers: the position of the
    speaker's mounting ears is not known, and fingers behind the box would be in their way.
    The end walls start 3 mm in front of the box's back face, so ears up to 3 mm thick at
    the back corners clear them (the insertion sweep in check_fit tests this)."""
    s = 1 if side > 0 else -1
    yc, zc = SPK_YC, SPK_ZC
    half_l = SPK_L / 2 + SPK_CL / 2
    xw = WALL_IN + 0.3                     # into the wall for a clean union
    x_back = WALL_IN - SPK_T               # back face of the box
    z_floor = BACK_IN_S - 0.3
    parts = []
    for e in (1, -1):
        y_in = yc + e * half_l             # inner face of the end wall
        y_out = y_in + e * 2.4
        over_hatch = y_in < HATCH_TOP
        # the lower end stands over the hatch opening: start it just above the hatch frame
        z_floor = back_shift(HATCH_FRAME_TOP) + 0.4 if over_hatch else BACK_IN_S - 0.3

        def yy(a, b):
            return (min(a, b), max(a, b))
        # end wall, from the back plate to just above the box
        y0, y1 = yy(y_in, y_out)
        parts.append(box(x_back + 3.0, xw, y0, y1, z_floor, zc + SPK_W / 2 + 2.6))
        # lower z stop (a pillar from the back plate) and upper z stop (2 mm ledge)
        y0, y1 = yy(y_in, y_in - e * 2.0)
        parts.append(box(x_back + 3.0, xw, y0, y1, z_floor, zc - SPK_W / 2 - SPK_CL / 2))
        parts.append(box(x_back + 3.0, xw, y0, y1, zc + SPK_W / 2 + SPK_CL / 2, zc + SPK_W / 2 + 2.6))
    cradle = union(parts)
    return cradle if s > 0 else cradle.mirror((1, 0, 0))


def build_body(src):
    body = to_m(load_tm(src, "body"))
    # 1. remove the inner shelf (y 0..2.5, with its gussets up to y 5.9): it splits the
    #    cavity and blocks the cables and the speakers
    body = body - box(-WALL_IN + 0.01, WALL_IN - 0.01, -0.1, 6.0, BACK_IN + 0.05, -0.9)
    # 2. splice: add SPLICE_D of plain wall at SPLICE_Z
    section = body.slice(SPLICE_Z)
    assert section.num_contour() == 2, f"splice section must be one ring, got {section.num_contour()} contours"
    front, back = body.split_by_plane((0, 0, 1), SPLICE_Z)
    band = Manifold.extrude(section, SPLICE_D + 0.02).translate((0, 0, SPLICE_Z - SPLICE_D - 0.01))
    body = union([front, back.translate((0, 0, -SPLICE_D)), band])
    # 3. hidden floor vents between the legs (5 x 3 x 24 mm = 360 mm2)
    for xc in (-16, -8, 0, 8, 16):
        body = body - box(xc - 1.5, xc + 1.5, -90.0, FLOOR_IN + 0.1, -44.0, -20.0)
    # 4. power-cable channel: hatch opening -> back slot, 6 mm wide, through the back plate
    body = body - box(USB_X - 3.0, USB_X + 3.0, HATCH_TOP - 0.8, 17.6, BACK_IN_S - 8.0, BACK_IN_S + 0.4)
    # 5. speaker cradles; first clear the original's inner bosses inside the speakers' room
    #    (a 4 mm thickening at y 6..32 and a 1 mm one at y 62..66 on the right wall)
    for s in (1, -1):
        xa, xb = WALL_IN - SPK_T - 1.0, WALL_IN - 0.05
        clear = box(xa, xb, SPK_YC - SPK_L / 2 - 0.6, CORNER_Y - 0.1,
                    SPK_ZC - SPK_W / 2 - 1.0, SPK_ZC + SPK_W / 2 + 1.0)
        body = body - (clear if s > 0 else clear.mirror((1, 0, 0)))
    body = union([body, speaker_cradle(+1), speaker_cradle(-1)])
    return body


# --------------------------------------------------------------------------------------
# hatch
# --------------------------------------------------------------------------------------
def build_door(src):
    door = to_m(load_tm(src, "hatchdoor")).translate((0, 0, -SPLICE_D))
    z_in = back_shift(DOOR_IN)
    posts, pilots = [], []
    for px, py in PI_HOLES:
        x, y = pi_to_world(px, py)
        posts.append(cyl(x, y, z_in - 0.5, z_in + STANDOFF_H, STANDOFF_D))
        pilots.append(cyl(x, y, z_in + 0.4, z_in + STANDOFF_H + 0.1, PILOT_D))
    return union([door] + posts) - union(pilots)


def build_frame(src):
    frame = to_m(load_tm(src, "hatchframe")).translate((0, 0, -SPLICE_D))
    return frame - box(USB_X - 3.0, USB_X + 3.0, -6.6, -2.0, -80.0, -55.0)


# --------------------------------------------------------------------------------------
# faceplate add-ons and new parts
# --------------------------------------------------------------------------------------
def lcd_frame():
    """PCB rectangle and hole centres of the LCD, active area centred on the face window."""
    cx = WIN_C[0] - LCD_ACT_OFF[0]
    cy = WIN_C[1] - LCD_ACT_OFF[1]
    x0, x1 = cx - LCD_W / 2, cx + LCD_W / 2
    y0, y1 = cy - LCD_H / 2, cy + LCD_H / 2
    holes = [(x0 + 2.5, y0 + 2.5), (x1 - 2.5, y0 + 2.5), (x0 + 2.5, y1 - 3.0), (x1 - 2.5, y1 - 3.0)]
    return (x0, x1, y0, y1), holes


def build_mask():
    w, h = WIN_W - 0.4, WIN_H - 0.4
    z_plate = MASK_FRONT - MASK_PLATE_T
    outer = rrect(WIN_C[0], WIN_C[1], w, h, WIN_R - 0.2, MASK_BACK, MASK_FRONT)
    inner = rrect(WIN_C[0], WIN_C[1], w - 2 * MASK_SKIRT_T, h - 2 * MASK_SKIRT_T,
                  WIN_R - 0.2 - MASK_SKIRT_T, MASK_BACK - 1, z_plate)
    mask = outer - inner
    mask = mask - box(WIN_C[0] - MASK_VIEW[0] / 2, WIN_C[0] + MASK_VIEW[0] / 2,
                      WIN_C[1] - MASK_VIEW[1] / 2, WIN_C[1] + MASK_VIEW[1] / 2, z_plate - 1, MASK_FRONT + 1)
    (x0, x1, y0, y1), holes = lcd_frame()
    z_pcb_front = z_plate - LCD_GLASS_T - 0.1
    add, cut = [], []
    for x, y in holes:                      # posts the PCB rests on; screws from behind
        add.append(cyl(x, y, z_pcb_front, z_plate + 0.1, 4.6))
        cut.append(cyl(x, y, z_pcb_front - 0.1, z_plate - 0.5, 2.1))
    c, t, zr = 0.3, 1.2, z_pcb_front - LCD_PCB_T + 0.4   # locating ribs around the PCB
    for a, b in ((x0 + 10, x0 + 25), (x1 - 25, x1 - 10)):
        add.append(box(a, b, y0 - c - t, y0 - c, zr, z_plate + 0.1))
        add.append(box(a, b, y1 + c, y1 + c + t, zr, z_plate + 0.1))
    add.append(box(x1 + c, x1 + c + t, y0 + 10, y1 - 10, zr, z_plate + 0.1))
    add.append(box(x0 - c - t, x0 - c, y0 + 12, y1 - 12, zr, z_plate + 0.1))
    # ears on the faceplate bosses, each carried by two 45-deg webs (prints face down)
    sk_y0, sk_y1 = WIN_C[1] - h / 2, WIN_C[1] + h / 2
    for bx, by in MASK_BOSSES:
        e = -1 if by < WIN_C[1] else 1
        y_sk = sk_y0 + MASK_SKIRT_T if e < 0 else sk_y1 - MASK_SKIRT_T
        far = by + e * BOSS_D / 2
        ear = hull_circles([(bx, by), (bx, y_sk)], BOSS_D + 1.0, MASK_BACK - 1.5, MASK_BACK)
        add.append(ear)
        cut.append(cyl(bx, by, MASK_BACK - 2, MASK_BACK + 1, 2.9))
        for wx in (bx - BOSS_D / 2 - 1.4, bx + BOSS_D / 2 + 0.4):
            # 45 deg past the skirt, under the faceplate's back face: the ear is self-supporting
            # when the mask prints face-down (it overhangs the web by < 1 mm)
            y_out = y_sk + e * MASK_SKIRT_T
            rise = FACE_BACK - 0.4 - MASK_BACK
            web = [(y_sk, MASK_BACK), (y_out + e * rise, MASK_BACK), (y_out, FACE_BACK - 0.4),
                   (y_sk, FACE_BACK - 0.4)]
            # polygon in (y, z), extruded along x
            cs = poly(web)
            m = Manifold.extrude(cs, 1.0)            # along local z = world x
            m = m.transform([[0, 0, 1, wx], [1, 0, 0, 0], [0, 1, 0, 0]])
            add.append(m)
    return union([mask] + add) - union(cut)


def build_face_addons():
    """Bosses for the screen mask and the camera pocket, merged with the faceplate by the slicer."""
    bosses = union([cyl(x, y, MASK_BACK, FACE_BACK + 0.3, BOSS_D) for x, y in MASK_BOSSES])
    bosses = bosses - union([cyl(x, y, MASK_BACK - 0.1, MASK_BACK + 5.0, 2.1) for x, y in MASK_BOSSES])
    cx, cy = CAM_HOLE
    x_in0, x_in1 = cx - CAM_W / 2 - 0.2, cx + CAM_W / 2 + 0.2
    y_bot = cy - CAM_LENS_FROM_EDGE[1] - 0.1        # board turned 180: its top edge is at the bottom
    z0, z1 = -9.0, FACE_BACK + 0.3
    walls = [box(x_in0 - 1.5, x_in0, y_bot - 1.5, cy + 15.5, z0, z1),
             box(x_in1, x_in1 + 1.5, y_bot - 1.5, cy + 15.5, z0, z1),
             box(x_in0 - 1.5, x_in1 + 1.5, y_bot - 1.5, y_bot, z0, z1)]
    for yy in (cy - 8.0, cy + 2.0, cy + 10.0):      # crush ribs: 25.0 mm between them
        walls.append(box(x_in0 - 0.01, x_in0 + 0.2, yy, yy + 2.0, z0, z1))
        walls.append(box(x_in1 - 0.2, x_in1 + 0.01, yy, yy + 2.0, z0, z1))
    return bosses, union(walls)


def faceplate_pegs(face_tm):
    """Pegs left by the original switch board: centre, top z of the 4 mm shoulder."""
    sec = face_tm.section(plane_origin=(0, 0, -9.0), plane_normal=(0, 0, 1))
    p2, T = sec.to_2D()
    pegs = []
    for poly in p2.polygons_full:
        if poly.area < 8.0:
            c = trimesh.transform_points([[poly.centroid.x, poly.centroid.y, 0]], T)[0]
            pegs.append((float(c[0]), float(c[1])))
    shoulder = None
    for z in np.arange(-5.0, -8.6, -0.1):
        s = face_tm.section(plane_origin=(0, 0, z), plane_normal=(0, 0, 1))
        q, T2 = s.to_2D()
        areas = []
        for pl in q.polygons_full:
            c = trimesh.transform_points([[pl.centroid.x, pl.centroid.y, 0]], T2)[0]
            if min(np.hypot(c[0] - x, c[1] - y) for x, y in pegs) < 1.5:
                areas.append(pl.area)
        if areas and max(areas) < 8.0:
            shoulder = float(z) + 0.1          # last level where the 4 mm part was still there
            break
    return sorted(pegs), shoulder


def button_centre(tm):
    s = tm.section(plane_origin=(0, 0, -2.5), plane_normal=(0, 0, 1))
    p, T = s.to_2D()
    poly = max(p.polygons_full, key=lambda q: q.area)
    c = trimesh.transform_points([[poly.centroid.x, poly.centroid.y, 0]], T)[0]
    return float(c[0]), float(c[1])


def build_retainers(face_tm, buttons):
    pegs, shoulder = faceplate_pegs(face_tm)
    assert len(pegs) == 4 and shoulder is not None, (pegs, shoulder)
    zt = shoulder - 0.3
    z0 = zt - 2.0
    zf = FACE_BACK - 0.3                              # fingers stop 0.3 mm behind the flanges
    left_pegs = [p for p in pegs if p[0] < 0]
    right_pegs = sorted([p for p in pegs if p[0] > 0], key=lambda p: -p[1])   # small-circle peg first
    dpad, tri, small, big = buttons["dpad"], buttons["buttontriangle"], buttons["buttoncircle"], buttons["buttonbigcircle"]
    left = union([hull_circles(left_pegs, 6.0, z0, zt), hull_circles([left_pegs[0], dpad], 6.0, z0, zt),
                  hull_circles([left_pegs[1], dpad], 6.0, z0, zt), cyl(*dpad, z0, zf, 9.0)])
    left = left - union([cyl(x, y, z0 - 1, zt + 1, 2.9) for x, y in left_pegs])
    p1, p2 = right_pegs
    right = union([cyl(*p1, z0, zt, 6.0), hull_circles([p1, small], 5.0, z0, zt),
                   hull_circles([small, p2], 5.0, z0, zt), hull_circles([p2, big], 6.0, z0, zt),
                   hull_circles([big, tri], 5.0, z0, zt),
                   cyl(*small, z0, zf, 7.0), cyl(*big, z0, zf, 10.0), cyl(*tri, z0, zf, 6.0)])
    right = right - union([cyl(x, y, z0 - 1, zt + 1, 2.9) for x, y in right_pegs])
    return left, right, {"pegs": pegs, "shoulder_z": shoulder}


# --------------------------------------------------------------------------------------
# electronics dummies (assembled pose) and fit checks
# --------------------------------------------------------------------------------------
def pi_box(px0, px1, py0, py1, z0, z1):
    (xa, ya), (xb, yb) = pi_to_world(px0, py0), pi_to_world(px1, py1)
    return box(min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), z0, z1)


def dummies(hat_gap=HAT_GAP):
    d = {}
    z0 = PI_Z0
    zt = z0 + PI_T
    pi = pi_box(0, PI_W, 0, PI_H, z0, zt)
    pi = union([pi, pi_box(7.1, 57.9, 49.0, 55.5, z0 - 2.0, z0),          # header solder tails
                pi_box(0.0, 15.0, 20.0, 36.0, z0 - 1.5, z0),               # microSD socket
                pi_box(-2.5, 0.0, 22.0, 34.0, z0 - 1.5, z0),               # microSD card
                pi_box(52.0, 66.5, 25.0, 38.0, zt, zt + 7.0),              # USB-A (overhang 1.5)
                pi_box(5.0, 64.0, 2.0, 50.0, zt, zt + 6.5),                # HDMI, jack, CSI, SoC
                pi_box(7.1, 57.9, 50.0, 55.2, zt, zt + 8.5)])              # 2x20 header
    d["pi"] = pi
    hz = zt + hat_gap
    hat = union([pi_box(0, HAT_W, PI_H - HAT_H, PI_H, hz, hz + HAT_T),
                 pi_box(2, 63, PI_H - HAT_H, PI_H, hz + HAT_T, hz + HAT_T + 10.0)])   # terminal block, jack
    d["hat"] = hat
    top = hz + HAT_T
    # Dupont housings on the pins that stand above the HAT, plus a 8 mm bend zone
    d["dupont"] = pi_box(7.1, 57.9, 49.5, 55.5, top + 0.5, top + 0.5 + 14.0 + 8.0)
    # micro-USB plug (overmold + strain relief) and the cable bend into the channel
    ux, uy = pi_to_world(USB_PX, 0.0)
    d["usb_plug"] = box(ux - 6.0, ux + 6.0, uy, uy + 18.0, zt - 2.0, zt + 6.0)
    d["usb_cable"] = box(ux - 2.2, ux + 2.2, uy + 12.0, uy + 22.0, BACK_IN_S - 7.0, zt + 2.0)
    # camera flat leaving the CSI connector towards the face
    cx, _ = pi_to_world(CSI_PX, 0)
    _, cy0 = pi_to_world(0, CSI_PY[1])
    _, cy1 = pi_to_world(0, CSI_PY[0])
    d["csi_flat"] = box(cx - 3.0, cx + 3.0, cy0, cy1, zt, zt + 14.0)
    # speakers
    for s, name in ((1, "speaker_r"), (-1, "speaker_l")):
        d[name] = union(speaker_boxes(s))
    # LCD: panel, PCB and the PH2.0 plug at the back of the pin side
    (x0, x1, y0, y1), _ = lcd_frame()
    zp = MASK_FRONT - MASK_PLATE_T - 0.1
    pcx, pcy = (x0 + x1) / 2, (y0 + y1) / 2
    d["lcd"] = union([box(pcx - 30.13 + 0.2, pcx + 30.13 + 0.2, pcy - 21.36, pcy + 21.36, zp - LCD_GLASS_T, zp),
                      box(x0, x1, y0, y1, zp - LCD_GLASS_T - LCD_PCB_T, zp - LCD_GLASS_T),
                      box(x0 + 0.5, x0 + 7.0, (y0 + y1) / 2 - 9, (y0 + y1) / 2 + 9,
                          zp - LCD_GLASS_T - LCD_PCB_T - 14.0, zp - LCD_GLASS_T - LCD_PCB_T)])
    # camera: board, lens holder in the counterbore, parts and flat connector at the back
    cx, cy = CAM_HOLE
    lens_t = CAM_LENS_FROM_EDGE[0]
    yb0, yb1 = cy - lens_t, cy + (CAM_H - lens_t)
    zf = FACE_BACK - 0.1 - 3.6                       # holder 8 x 8 x ~4 sits in the 2 mm counterbore
    d["camera"] = union([box(cx - 4.0, cx + 4.0, cy - 4.0, cy + 4.0, zf, -1.0),
                         box(cx - CAM_W / 2, cx + CAM_W / 2, yb0, yb1, zf - 1.0, zf),
                         box(cx - 11.0, cx + 11.0, yb0 + 0.5, yb1 - 0.5, zf - 3.5, zf - 1.0),
                         box(cx - 8.0, cx + 8.0, yb1 - 1.0, yb1 + 3.5, zf - 3.5, zf - 1.0),     # flat leaves upwards
                         box(cx - 8.0, cx + 8.0, yb1 + 0.5, yb1 + 3.5, zf - 25.0, zf - 3.5)])   # and bends back
    return d


def speaker_boxes(s, dx=0.0):
    """Speaker box and its assumed ear zone (3 mm at the back, 100 x 45), seated; dx moves it along x."""
    def mx(x0, x1):
        return (x0, x1) if s > 0 else (-x1, -x0)
    xa, xb = mx(WALL_IN - 0.1 - SPK_T, WALL_IN - 0.1)
    ea, eb = mx(WALL_IN - SPK_T, WALL_IN - SPK_T + 3.0)
    return [box(xa + dx, xb + dx, SPK_YC - SPK_L / 2, SPK_YC + SPK_L / 2, SPK_ZC - SPK_W / 2, SPK_ZC + SPK_W / 2),
            box(ea + dx, eb + dx, SPK_YC - 50.0, SPK_YC + 50.0, SPK_ZC - 22.5, SPK_ZC + 22.5)]


def insertion_sweeps():
    """Volume each speaker crosses going 25 mm sideways into its cradle (each box hulled separately)."""
    out = {}
    for s, name in ((1, "speaker_r"), (-1, "speaker_l")):
        seated, start = speaker_boxes(s), speaker_boxes(s, dx=-25.0 * s)
        out[name] = union([Manifold.batch_hull([a, b]) for a, b in zip(seated, start)])
    return out


def overlap(a, b):
    return (a ^ b).volume()


def face_points_inside(face_tm, m, step=1.0):
    """Approximate overlap with the (non-manifold) faceplate: sample the part's volume."""
    tm = to_tm(m)
    pts = trimesh.sample.volume_mesh(tm, 4000, seed=1)
    if len(pts) == 0:
        return 0
    inside = int(face_tm.contains(pts).sum())
    return inside if inside >= 5 else 0      # the faceplate mesh is not manifold: 1-4 hits are noise


def check_fit(parts, face_tm, report):
    checks = {}
    shell = union([parts["body"], parts["hatch_frame"], parts["hatch_door"]])
    for gap in (HAT_GAP, 20.0):
        d = dummies(gap)
        tag = f"hat_gap_{gap:g}"
        res = {}
        for k, m in d.items():
            res[f"{k} vs shell"] = round(overlap(m, shell), 2)
            res[f"{k} vs mask"] = round(overlap(m, parts["screen_mask"]), 2)
            res[f"{k} vs face add-ons"] = round(overlap(m, parts["_face_addons"]), 2)
            res[f"{k} vs retainers"] = round(overlap(m, union([parts["button_retainer_left"],
                                                                parts["button_retainer_right"]])), 2)
            res[f"{k} in faceplate (points)"] = face_points_inside(face_tm, m)
        names = list(d)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if {a, b} in ({"pi", "hat"}, {"hat", "dupont"}, {"pi", "usb_plug"}, {"usb_plug", "usb_cable"},
                              {"pi", "csi_flat"}, {"pi", "dupont"}):
                    continue                      # touching by construction
                v = overlap(d[a], d[b])
                if v > 0.01:
                    res[f"{a} vs {b}"] = round(v, 2)
        checks[tag] = res
    for k, m in insertion_sweeps().items():
        checks.setdefault("speaker insertion", {})[f"{k} sweep vs shell"] = round(overlap(m, shell), 2)
    new_parts = {k: v for k, v in parts.items() if k in ("screen_mask", "button_retainer_left",
                                                         "button_retainer_right", "_face_addons")}
    for k, m in new_parts.items():
        checks.setdefault("new parts", {})[f"{k} vs shell"] = round(overlap(m, shell), 2)
    checks["new parts"]["mask vs face add-ons"] = round(overlap(parts["screen_mask"], parts["_face_addons"]), 2)
    checks["new parts"]["mask in faceplate (points)"] = face_points_inside(face_tm, parts["screen_mask"])
    checks["new parts"]["retainers in faceplate (points)"] = face_points_inside(
        face_tm, union([parts["button_retainer_left"], parts["button_retainer_right"]]))
    report["fit"] = checks
    bad = []
    for tag, res in checks.items():
        for k, v in res.items():
            if v and v > 0.05:
                bad.append((tag, k, v))
    report["fit_problems"] = bad
    return bad


# --------------------------------------------------------------------------------------
def drop_slivers(tm, report, name):
    """Remove the zero-thickness scraps some source meshes carry (legs, text): slicers choke on them."""
    comps = tm.split(only_watertight=False)
    keep = [c for c in comps if c.extents.min() >= 0.3]
    if len(keep) < len(comps):
        report.setdefault("slivers_removed", {})[name] = len(comps) - len(keep)
        return trimesh.util.concatenate(keep)
    return tm


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    report = {"splice": {"z": SPLICE_Z, "extra_depth": SPLICE_D}}

    face_tm = load_tm(src, "faceplate")
    buttons_tm = {n: load_tm(src, n) for n in ("dpad", "buttontriangle", "buttoncircle", "buttonbigcircle")}
    buttons = {n: button_centre(tm) for n, tm in buttons_tm.items()}
    report["button_centres"] = buttons

    parts = {}
    parts["body"] = build_body(src)
    parts["hatch_door"] = build_door(src)
    parts["hatch_frame"] = build_frame(src)
    parts["screen_mask"] = build_mask()
    bosses, cam = build_face_addons()
    parts["face_mask_bosses"] = bosses
    parts["face_camera_pocket"] = cam
    parts["_face_addons"] = union([bosses, cam])
    left, right, info = build_retainers(face_tm, buttons)
    parts["button_retainer_left"], parts["button_retainer_right"] = left, right
    report["retainers"] = info

    for k, m in parts.items():
        assert m.status().name == "NoError", (k, m.status())
    bad = check_fit(parts, face_tm, report)

    # meshes in the assembled pose
    for k, m in parts.items():
        if k.startswith("_"):
            continue
        tm = to_tm(m)
        report.setdefault("parts", {})[k] = {"watertight": bool(tm.is_watertight),
                                             "volume_cm3": round(tm.volume / 1000, 2),
                                             "bounds": np.round(tm.bounds, 2).tolist()}
        tm.export(out / f"{k}.stl")
    # untouched originals, assembled pose (same frame)
    for n in ("faceplate", "dpad", "buttontriangle", "buttoncircle", "buttonbigcircle", "arms", "legs", "text"):
        tm = load_tm(src, n)
        (drop_slivers(tm, report, n) if n in ("legs", "text") else tm).export(out / f"{n}.stl")
    # a view-only assembly with the electronics dummies, for Bambu Studio
    dm = dummies()
    asm = [to_tm(parts[k]) for k in ("body", "hatch_door", "hatch_frame", "screen_mask",
                                     "button_retainer_left", "button_retainer_right", "_face_addons")]
    asm += [load_tm(src, n) for n in ("faceplate", "dpad", "buttontriangle", "buttoncircle",
                                      "buttonbigcircle", "arms", "legs", "text")]
    trimesh.util.concatenate(asm).export(out / "assembly_view_only.stl")
    trimesh.util.concatenate([to_tm(m) for m in dm.values()]).export(out / "electronics_dummies_view_only.stl")

    report["constants"] = {"usb_x": USB_X, "pi_underside_z": PI_Z0, "back_inner_z": BACK_IN_S}
    (out / "build_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report["fit_problems"], indent=1))
    print("parts:", {k: v["volume_cm3"] for k, v in report["parts"].items()})
    if bad:
        print(f"FIT PROBLEMS: {len(bad)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
