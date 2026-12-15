# Base box: one flat bin for spare printed bases (the blender-bases set,
# all 4mm tall), piled flat, with a hinged lid that rests open at STOP_DEG.
# Footprint is the largest that prints on the bed (see BED / BED_MARGIN);
# the lid skirt only locates the lid on the box.
#
# Three printed parts plus a pin:
#   box  -- prints upright, open side up.
#   lid  -- built in its assembled pose, exported flipped 180 deg about X so
#           the top face prints on the bed (no bridging over the skirt
#           cavity, smooth finish on the decorated face).
#   text -- flush inlay in the lid top, second colour (LID_LINES). Exported
#           as its own STL and together with the lid in one Anycubic Slicer
#           Next project 3MF with an extruder slot per part (separate STLs
#           get auto-centred by the slicer and lose their alignment).
#   pin  -- 2mm stainless rod, HINGE_LEN long, through all knuckles. Snug in
#           the box knuckles, free in the lid knuckles.
#
# Hinge: alternating box / lid knuckles on a pin axis just behind the back
# wall. A cam lobe on each lid knuckle swings down behind the axis as the
# lid opens and lands on the back wall's outer face at STOP_DEG, so the lid
# rests leaning back. The stop angle is checked numerically in 2D before
# any geometry is built.
#
# Run headless:
#   blender --background --python base_box.py              # full box
#   blender --background --python base_box.py -- --test    # hinge test piece

import bpy
import bmesh
import math
import mathutils
import os
import sys
import zipfile

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

# ----------------------------
# CONFIG
# ----------------------------
# TEST_PIECE builds a small box with the real hinge cross-section (same
# wall, lid and knuckle dimensions, 3 knuckles) for a fast fit check of the
# pin clearances and the stop angle before printing the full box.
TEST_PIECE = "--test" in ARGV

# Anycubic Kobra X build plate; every part must fit inside it with
# BED_MARGIN left on each side for brim and purge line.
BED        = 260.0  # mm
BED_MARGIN =   5.0  # mm

INNER_L = 230.0   # mm -- X
INNER_W = 230.0   # mm -- Y
INNER_H =  35.0   # mm -- Z, 8 layers of 4mm bases + headroom

WALL  = 2.4       # mm -- box walls
FLOOR = 2.4       # mm -- box floor
BOX_R = 4.0       # mm -- outer vertical corner radius

LID_T    = 2.4    # mm -- lid top slab
LID_WALL = 2.4    # mm -- lid skirt wall
LID_CLR  = 1.0    # mm -- skirt-to-box gap per side
SKIRT    =  6.0   # mm -- skirt depth below the rim, locates the lid

# Hinge (all knuckle geometry is relative to the pin axis)
HINGE_LEN   = 150.0   # mm -- total knuckle span, centred on X
HINGE_SEGS  = 5       # odd: box, lid, box, lid, box
KN_R        = 4.0     # mm -- knuckle outer radius
KN_GAP      = 0.8     # mm -- knuckle to back-wall outer face
KN_TOPCLR   = 0.4     # mm -- knuckle top below the lid top face
KN_CLR      = 0.4     # mm -- axial gap between knuckles
KN_EMBED    = 0.8     # mm -- box knuckle web into the back wall
TAB_INSET   = 0.2     # mm -- lid slab tab edges inset from knuckle ends
PIN_HOLE_BOX = 2.2    # mm -- 2mm pin, snug
PIN_HOLE_LID = 2.6    # mm -- 2mm pin, free running
STOP_DEG    = 110.0   # deg -- lid rest angle when open
CAM_R       = KN_R + 2.5   # mm -- cam lobe tip radius

# Text inlay on the lid top, read from the front. Each line: (text, width as
# a fraction of the lid top width). Lines are scaled to that width by their
# measured mesh bounds (nominal font size is not the visual width), then
# stacked with TEXT_GAP and the block centred on the lid top.
SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
FONT_PATH   = os.path.join(SCRIPT_DIR, "..", "assets", "fonts", "BarlowCondensed-SemiBold.ttf")
LID_LINES   = [
    ("Bases",                 0.62),
    ("... for those in need", 0.62),
    ("— Manfred",        0.30),
]
TEXT_GAP    = 0.08    # fraction of the lid top depth, between lines
INLAY_DEPTH = 0.8     # mm -- recess depth = inlay thickness (4 layers @ 0.2)

# Render colours only; the slicer takes the colour from the extruder slot.
BOX_RGBA    = (0.06, 0.06, 0.06, 1.0)
LID_RGBA    = (0.06, 0.06, 0.06, 1.0)
INLAY_RGBA  = (0.92, 0.92, 0.90, 1.0)
LID_EXTRUDER_SLOT   = 1
INLAY_EXTRUDER_SLOT = 2

if TEST_PIECE:
    INNER_L, INNER_W, INNER_H = 50.0, 30.0, 25.0
    HINGE_LEN, HINGE_SEGS = 40.0, 3
    LID_LINES = [("Bases", 0.6)]

CORNER_SEGS = 8
CIRCLE_SEGS = 48
OVERSHOOT   = 1.0     # mm -- cutters poke past the surface they cut

TRACK_LABEL = "base_box_test" if TEST_PIECE else "base_box"

EXPORT_DIR    = os.path.join(SCRIPT_DIR, "output")
EXPORT_STL    = True
EXPORT_RENDER = True
RENDER_RES    = (1600, 900)

# ----------------------------
# DERIVED
# ----------------------------
RIM = FLOOR + INNER_H
OUT_L = INNER_L + 2 * WALL
OUT_W = INNER_W + 2 * WALL
Y_WALL_OUT = INNER_W / 2 + WALL            # back wall outer face

# Pin axis, and the hinge cross-section relative to it (y back, z up)
Y_AXIS = Y_WALL_OUT + KN_R + KN_GAP
RIM_REL = KN_R + KN_TOPCLR - LID_T         # rim / lid underside
TOP_REL = RIM_REL + LID_T                  # lid top face
Z_AXIS = RIM - RIM_REL
WALL_REL = -(KN_R + KN_GAP)                # back wall outer face
TAB_END = KN_R                             # lid slab tab covers the knuckle top

LID_X = OUT_L / 2 + LID_CLR + LID_WALL
LID_Y_FRONT = -(OUT_W / 2 + LID_CLR + LID_WALL)
LID_R_FRONT = BOX_R + LID_CLR + LID_WALL

SEG_LEN = (HINGE_LEN - (HINGE_SEGS - 1) * KN_CLR) / HINGE_SEGS
SEGS = []
for i in range(HINGE_SEGS):
    a = -HINGE_LEN / 2 + i * (SEG_LEN + KN_CLR)
    SEGS.append((a, a + SEG_LEN, "box" if i % 2 == 0 else "lid"))
LID_SEGS = [s for s in SEGS if s[2] == "lid"]
BOX_SEGS = [s for s in SEGS if s[2] == "box"]
TAB_X0 = LID_SEGS[0][0] + TAB_INSET
TAB_X1 = LID_SEGS[-1][1] - TAB_INSET

assert HINGE_SEGS % 2 == 1, "HINGE_SEGS must be odd (box knuckles at both ends)"
assert HINGE_LEN < INNER_L, "hinge wider than the box"
assert SKIRT < RIM, "skirt reaches the table"
LID_DEPTH = Y_AXIS + TAB_END - LID_Y_FRONT        # lid Y extent incl. hinge tab
BOX_DEPTH = Y_AXIS + KN_R + OUT_W / 2             # box Y extent incl. knuckles
assert max(2 * LID_X, LID_DEPTH, BOX_DEPTH) <= BED - 2 * BED_MARGIN, "part exceeds the bed"
assert KN_EMBED < WALL
assert 0.0 < RIM_REL, "pin axis must sit below the rim"

# ----------------------------
# 2D HELPERS
# ----------------------------
def circle(r, n=CIRCLE_SEGS, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(2 * math.pi * i / n),
             cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]

def convex_hull(points):
    """Andrew's monotone chain, CCW, no collinear points."""
    pts = sorted(set(points))
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]

def rect(u0, v0, u1, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

def corner_arc(cx, cy, r, start_deg, segs=CORNER_SEGS):
    if r <= 0:
        return [(cx, cy)]
    return [(cx + r * math.cos(math.radians(start_deg + 90 * i / segs)),
             cy + r * math.sin(math.radians(start_deg + 90 * i / segs)))
            for i in range(segs + 1)]

def rounded_rect(x0, x1, y0, y1, r_front, r_back, back_inserts=()):
    """CCW outline, front = -Y. back_inserts: extra points spliced into the
    straight back edge, ordered from +X to -X."""
    pts = []
    pts += corner_arc(x1 - r_back, y1 - r_back, r_back, 0)
    pts += list(back_inserts)
    pts += corner_arc(x0 + r_back, y1 - r_back, r_back, 90)
    pts += corner_arc(x0 + r_front, y0 + r_front, r_front, 180)
    pts += corner_arc(x1 - r_front, y0 + r_front, r_front, 270)
    return pts

def to_global_yz(pts):
    return [(Y_AXIS + y, Z_AXIS + z) for y, z in pts]

# ----------------------------
# HINGE PROFILES (axis-relative, y back, z up)
# ----------------------------
def cam_tip():
    # The tip lands on the wall face (y = WALL_REL) after opening by STOP_DEG.
    # Opening rotates points clockwise (front goes up), so the tip's final
    # angle is its start angle minus STOP_DEG.
    final = -(180.0 - math.degrees(math.acos(-WALL_REL / CAM_R)))
    start = math.radians(final + STOP_DEG)
    assert CAM_R * math.sin(math.radians(final)) < RIM_REL, "cam lands above the rim"
    return (CAM_R * math.cos(start), CAM_R * math.sin(start))

def box_knuckle_profile():
    # Knuckle + web into the back wall. The web's underside follows the
    # knuckle's 45 deg tangent, so the box prints upright without supports.
    yw = WALL_REL - KN_EMBED
    bottom = (yw, yw - KN_R * math.sqrt(2))
    return convex_hull(circle(KN_R) + [(yw, 0.0), bottom])

def lid_knuckle_profile():
    # Knuckle + cam lobe, joined to the lid slab tab through a point inside
    # the slab that stays clear of the back wall.
    return convex_hull(circle(KN_R) + [cam_tip(), (WALL_REL + 0.4, RIM_REL + 1.0)])

def tab_profile():
    return rect(WALL_REL, RIM_REL, TAB_END, TOP_REL)

def slab_profile():
    return rect(WALL_REL - 40.0, RIM_REL, WALL_REL, TOP_REL)

def wall_profile():
    return rect(WALL_REL - WALL, RIM_REL - 60.0, WALL_REL, RIM_REL)

# ----------------------------
# HINGE KINEMATICS CHECK (2D)
# ----------------------------
EPS = 1e-6

def rotate_open(pts, deg):
    a = math.radians(-deg)
    c, s = math.cos(a), math.sin(a)
    return [(y * c - z * s, y * s + z * c) for y, z in pts]

def inside_convex(p, poly):
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        if (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax) <= EPS:
            return False
    return True

def segments_cross(p1, p2, q1, q2):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = orient(q1, q2, p1), orient(q1, q2, p2)
    d3, d4 = orient(p1, p2, q1), orient(p1, p2, q2)
    return (d1 > EPS and d2 < -EPS or d1 < -EPS and d2 > EPS) and \
           (d3 > EPS and d4 < -EPS or d3 < -EPS and d4 > EPS)

def polys_overlap(a, b):
    if any(inside_convex(p, b) for p in a) or any(inside_convex(p, a) for p in b):
        return True
    for i in range(len(a)):
        for j in range(len(b)):
            if segments_cross(a[i], a[(i + 1) % len(a)], b[j], b[(j + 1) % len(b)]):
                return True
    return False

def first_collision(lid_polys, box_polys, step=0.25):
    deg = 0.0
    while deg <= 180.0:
        moved = [rotate_open(p, deg) for p in lid_polys]
        if any(polys_overlap(m, b) for m in moved for b in box_polys):
            return deg
        deg += step
    return None

def check_hinge():
    # Lid-knuckle sections: lid knuckle + tab + slab vs back wall.
    # Box-knuckle sections: slab (tab cut away) vs back wall + box knuckle.
    at_lid = first_collision([lid_knuckle_profile(), tab_profile(), slab_profile()],
                             [wall_profile()])
    at_box = first_collision([slab_profile()],
                             [wall_profile(), box_knuckle_profile()])
    print(f"  hinge: lid-knuckle sections stop at {at_lid} deg, "
          f"box-knuckle sections first contact at {at_box} deg")
    if at_lid is None or abs(at_lid - STOP_DEG) > 3.0:
        raise RuntimeError(f"stop angle {at_lid}, expected ~{STOP_DEG}")
    if at_lid == 0.0 or (at_box is not None and at_box <= at_lid):
        raise RuntimeError("hinge parts collide before the stop")

# ----------------------------
# MESH UTILITIES
# ----------------------------
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)

def prism(name, shells, axis):
    """One mesh object from closed 2D profiles, each extruded along axis
    from a0 to a1. Shells in one call must not overlap each other."""
    def place(u, v, a):
        return {"x": (a, u, v), "y": (u, a, v), "z": (u, v, a)}[axis]
    bm = bmesh.new()
    for pts, a0, a1 in shells:
        face = bm.faces.new([bm.verts.new(place(u, v, a0)) for u, v in pts])
        ext = bmesh.ops.extrude_face_region(bm, geom=[face])
        moved = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=moved, vec=place(0.0, 0.0, a1 - a0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def mesh_stats(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    vol = bm.calc_volume(signed=False)
    nonmanifold = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return vol, nonmanifold

def boolean(target, cutter, operation, label):
    before, _ = mesh_stats(target)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = target
    mod = target.modifiers.new(name="bool", type='BOOLEAN')
    mod.operation = operation
    mod.object = cutter
    mod.solver = 'EXACT'
    bpy.context.view_layer.update()
    bpy.ops.object.modifier_apply(modifier="bool")
    bpy.data.objects.remove(cutter, do_unlink=True)
    after, nonmanifold = mesh_stats(target)
    print(f"  {label}: {before / 1000:.2f} -> {after / 1000:.2f} cm3, "
          f"non-manifold edges {nonmanifold}")
    grew = after > before
    if nonmanifold or grew != (operation == 'UNION'):
        raise RuntimeError(f"boolean '{label}' failed")

def recalc_normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()

# ----------------------------
# PARTS
# ----------------------------
def make_box():
    box = prism("box", [(rounded_rect(-OUT_L / 2, OUT_L / 2, -OUT_W / 2, OUT_W / 2,
                                      BOX_R, BOX_R), 0.0, RIM)], "z")

    inner_r = max(BOX_R - WALL, 0.5)
    cavity = prism("box_cavity",
                   [(rounded_rect(-INNER_L / 2, INNER_L / 2, -INNER_W / 2, INNER_W / 2,
                                  inner_r, inner_r), FLOOR, RIM + OVERSHOOT)], "z")
    boolean(box, cavity, 'DIFFERENCE', "box cavity")

    knuckle = to_global_yz(box_knuckle_profile())
    knuckles = prism("box_knuckles", [(knuckle, a, b) for a, b, _ in BOX_SEGS], "x")
    boolean(box, knuckles, 'UNION', "box knuckles")

    pin = prism("box_pin_hole", [(to_global_yz(circle(PIN_HOLE_BOX / 2)),
                                  -HINGE_LEN / 2 - OVERSHOOT,
                                  HINGE_LEN / 2 + OVERSHOOT)], "x")
    boolean(box, pin, 'DIFFERENCE', "box pin hole")

    recalc_normals(box)
    return box

def make_lid():
    top = RIM + LID_T
    bottom = RIM - SKIRT
    tab_y = Y_AXIS + TAB_END

    # Outline = skirt outer + one tab across the lid knuckles; square back
    # corners so the side skirts end at full thickness.
    tab = [(TAB_X1, Y_WALL_OUT), (TAB_X1, tab_y), (TAB_X0, tab_y), (TAB_X0, Y_WALL_OUT)]
    outline = rounded_rect(-LID_X, LID_X, LID_Y_FRONT, Y_WALL_OUT,
                           LID_R_FRONT, 0.0, back_inserts=tab)
    lid = prism("lid", [(outline, bottom, top)], "z")

    # Cavity runs out through the back: no skirt along the hinge side, and
    # the tab is left as slab thickness only.
    cav_x = OUT_L / 2 + LID_CLR
    cavity = prism("lid_cavity",
                   [(rounded_rect(-cav_x, cav_x, -(OUT_W / 2 + LID_CLR),
                                  tab_y + OVERSHOOT, BOX_R + LID_CLR, 0.0),
                     bottom - OVERSHOOT, RIM)], "z")
    boolean(lid, cavity, 'DIFFERENCE', "lid cavity")

    # Slots in the tab where the inner box knuckles pass through.
    inner_box = [s for s in BOX_SEGS if TAB_X0 < s[0] and s[1] < TAB_X1]
    if inner_box:
        slots = prism("tab_slots",
                      [(rect(a - KN_CLR - TAB_INSET, Y_WALL_OUT,
                             b + KN_CLR + TAB_INSET, tab_y + OVERSHOOT),
                        RIM - OVERSHOOT, top + OVERSHOOT) for a, b, _ in inner_box], "z")
        boolean(lid, slots, 'DIFFERENCE', "tab slots")

    knuckle = to_global_yz(lid_knuckle_profile())
    knuckles = prism("lid_knuckles", [(knuckle, a, b) for a, b, _ in LID_SEGS], "x")
    boolean(lid, knuckles, 'UNION', "lid knuckles")

    pin = prism("lid_pin_hole", [(to_global_yz(circle(PIN_HOLE_LID / 2)),
                                  -HINGE_LEN / 2 - OVERSHOOT,
                                  HINGE_LEN / 2 + OVERSHOOT)], "x")
    boolean(lid, pin, 'DIFFERENCE', "lid pin hole")

    text_cut = make_text("text_recess", top - INLAY_DEPTH, top + OVERSHOOT)
    boolean(lid, text_cut, 'DIFFERENCE', "text recess")
    inlay = make_text("text", top - INLAY_DEPTH, top)
    _, nonmanifold = mesh_stats(inlay)
    if nonmanifold:
        raise RuntimeError("text inlay is not manifold")

    recalc_normals(lid)
    return lid, inlay

def text_line_mesh(text):
    """One line of text as a closed mesh, z in [-0.5, 0.5], centred on the
    origin in XY. Curve-to-mesh conversion leaves duplicate vertices at the
    cap boundary; merge-by-distance makes it manifold for the EXACT solver."""
    font = bpy.data.fonts.load(FONT_PATH, check_existing=True)
    curve = bpy.data.curves.new(f"{text}_curve", type='FONT')
    curve.body = text
    curve.font = font
    curve.size = 10.0
    curve.extrude = 0.5
    obj = bpy.data.objects.new(f"{text}_tmp", curve)
    bpy.context.collection.objects.link(obj)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(curve)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    bmesh.ops.translate(bm, verts=bm.verts,
                        vec=(-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0.0))
    bm.to_mesh(mesh)
    bm.free()
    return mesh, max(xs) - min(xs), max(ys) - min(ys)

def make_text(name, z0, z1):
    """LID_LINES extruded from z0 to z1, one object. Each line is scaled to
    its width fraction of the lid top; the stacked block is centred on the
    lid top between the skirt front and the back wall."""
    top_w = 2 * LID_X
    top_d = Y_WALL_OUT - LID_Y_FRONT
    lines = []
    for text, frac in LID_LINES:
        mesh, w, h = text_line_mesh(text)
        s = frac * top_w / w
        lines.append((mesh, s, h * s))
    gap = TEXT_GAP * top_d
    block = sum(h for _, _, h in lines) + gap * (len(lines) - 1)
    assert block < 0.85 * top_d, "text block too tall for the lid"

    bm = bmesh.new()
    y = (LID_Y_FRONT + Y_WALL_OUT) / 2 + block / 2   # top of the first line
    for mesh, s, h in lines:
        cy = y - h / 2
        xf = (mathutils.Matrix.Translation((0.0, cy, (z0 + z1) / 2))
              @ mathutils.Matrix.Diagonal((s, s, z1 - z0, 1.0)))
        mesh.transform(xf)
        bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
        y -= h + gap
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    obj = bpy.data.objects.new(name, out)
    bpy.context.collection.objects.link(obj)
    return obj

def open_matrix(deg):
    pivot = mathutils.Vector((0.0, Y_AXIS, Z_AXIS))
    return (mathutils.Matrix.Translation(pivot)
            @ mathutils.Matrix.Rotation(math.radians(-deg), 4, 'X')
            @ mathutils.Matrix.Translation(-pivot))

def print_copies(objs):
    """Copies flipped 180 deg about X (a rotation, not a mirror) and dropped
    onto z=0 together, top face down. One shared transform keeps the inlay
    seated in its recess."""
    flip = mathutils.Matrix.Rotation(math.pi, 4, 'X')
    min_z = min((flip @ v.co).z for o in objs for v in o.data.vertices)
    xf = mathutils.Matrix.Translation((0.0, 0.0, -min_z)) @ flip
    copies = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        c.name = f"{o.name}_print"
        bpy.context.collection.objects.link(c)
        c.data.transform(xf)
        c.data.update()
        copies.append(c)
    return copies

# ----------------------------
# RENDER
# ----------------------------
def setup_lighting():
    bpy.ops.object.light_add(type='SUN', location=(200, -200, 400))
    sun = bpy.context.active_object
    sun.data.energy = 3.0
    sun.data.angle = math.radians(5)
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    world = bpy.context.scene.world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.2, 0.2, 0.2, 1.0)
    bg.inputs["Strength"].default_value = 1.0

def setup_material(obj, rgba):
    mat = bpy.data.materials.new(f"{obj.name}_mat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = 0.5
    obj.data.materials.clear()
    obj.data.materials.append(mat)

def point_camera(cam_obj, target_pos, up=mathutils.Vector((0, 1, 0))):
    direction = (target_pos - cam_obj.location).normalized()
    right = direction.cross(up).normalized()
    true_up = right.cross(direction).normalized()
    rot = mathutils.Matrix((right, true_up, -direction)).transposed().to_4x4()
    cam_obj.matrix_world = mathutils.Matrix.Translation(cam_obj.location) @ rot

def scene_bounds(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ mathutils.Vector(c) for o in objs for c in o.bound_box]
    lo = mathutils.Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = mathutils.Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (lo + hi) / 2, (hi - lo).length

# label -> (visible objects, camera direction)
def render_views(shots, render_dir):
    scene = bpy.context.scene
    try:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = RENDER_RES[0]
    scene.render.resolution_y = RENDER_RES[1]
    scene.render.image_settings.file_format = 'PNG'
    setup_lighting()

    bpy.ops.object.camera_add(location=(0, 0, 0))
    cam = bpy.context.active_object
    cam.data.clip_end = 10000.0   # mm scene units; the default 100 clips the box
    scene.camera = cam

    all_objs = {o for objs, _ in shots.values() for o in objs}
    os.makedirs(render_dir, exist_ok=True)
    for label, (objs, direction) in shots.items():
        for o in all_objs:
            o.hide_render = o not in objs
        center, size = scene_bounds(objs)
        dir_vec = mathutils.Vector(direction).normalized()
        cam.location = center + dir_vec * size * 1.8
        up = mathutils.Vector((0, 1, 0)) if abs(dir_vec.z) > 0.9 else mathutils.Vector((0, 0, 1))
        point_camera(cam, center, up=up)
        out = os.path.join(render_dir, f"{label}.png")
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        print(f"  rendered -> {out}")

# ----------------------------
# EXPORT
# ----------------------------
def export_stl(obj, path):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True)
    print(f"  exported -> {path}")

def export_project_3mf(parts, path):
    """Anycubic Slicer Next's own project-3mf flavor (Bambu Studio/
    OrcaSlicer lineage: Metadata/model_settings.config), same writer as
    army-tokens/build_skaven_tokens.py. The slicer ignores the standard 3MF
    colour hints and reads only the `extruder` metadata per part, i.e. the
    numbered filament slot - see LID_EXTRUDER_SLOT/INLAY_EXTRUDER_SLOT.
    `parts` is a list of (obj, name, extruder_slot)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)

    leaf_objects_xml = []
    components_xml = []
    parts_config_xml = []
    next_id = 1

    for obj, name, slot in parts:
        mesh = obj.data
        mesh.calc_loop_triangles()
        mw = obj.matrix_world

        verts_xml = "".join(
            f'<vertex x="{co.x:.5f}" y="{co.y:.5f}" z="{co.z:.5f}"/>'
            for co in (mw @ v.co for v in mesh.vertices)
        )
        tris_xml = "".join(
            f'<triangle v1="{t.vertices[0]}" v2="{t.vertices[1]}" v3="{t.vertices[2]}"/>'
            for t in mesh.loop_triangles
        )

        leaf_id = next_id
        next_id += 1
        leaf_objects_xml.append(
            f'<object id="{leaf_id}" type="model">'
            f'<mesh><vertices>{verts_xml}</vertices>'
            f'<triangles>{tris_xml}</triangles></mesh></object>'
        )
        components_xml.append(f'<component objectid="{leaf_id}"/>')
        parts_config_xml.append(
            f'<part id="{leaf_id}" subtype="normal_part">'
            f'<metadata key="name" value="{name}.stl"/>'
            f'<metadata key="extruder" value="{slot}"/></part>'
        )

    parent_id = next_id
    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
        f'<resources>{"".join(leaf_objects_xml)}'
        f'<object id="{parent_id}" type="model">'
        f'<components>{"".join(components_xml)}</components></object>'
        f'</resources>'
        f'<build><item objectid="{parent_id}"/></build></model>'
    )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        '</Types>'
    )

    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        '</Relationships>'
    )

    model_settings = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<config>'
        f'<object id="{parent_id}">'
        '<metadata key="name" value="plate"/>'
        f'{"".join(parts_config_xml)}'
        '</object></config>'
    )

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
        zf.writestr("Metadata/model_settings.config", model_settings)
    print(f"Exported {path}")

# ----------------------------
# MAIN
# ----------------------------
def main():
    print(f"{TRACK_LABEL}: box {OUT_L:.1f} x {OUT_W:.1f} x {RIM:.1f} mm, "
          f"pin {HINGE_LEN:.0f} mm")
    print(f"  footprint: box {OUT_L:.1f} x {BOX_DEPTH:.1f}, lid {2 * LID_X:.1f} x "
          f"{LID_DEPTH:.1f} mm (bed {BED:.0f}, margin {BED_MARGIN:.0f})")
    check_hinge()

    clear_scene()
    box = make_box()
    lid, inlay = make_lid()
    lid_print, inlay_print = print_copies([lid, inlay])
    for o in (box, lid_print, inlay_print):
        vol, _ = mesh_stats(o)
        print(f"  {o.name}: {vol / 1000:.1f} cm3")

    if EXPORT_STL:
        os.makedirs(EXPORT_DIR, exist_ok=True)
        export_stl(box, os.path.join(EXPORT_DIR, f"{TRACK_LABEL}_box.stl"))
        export_stl(lid_print, os.path.join(EXPORT_DIR, f"{TRACK_LABEL}_lid.stl"))
        export_stl(inlay_print, os.path.join(EXPORT_DIR, f"{TRACK_LABEL}_text.stl"))
        export_project_3mf([(lid_print, "lid", LID_EXTRUDER_SLOT),
                            (inlay_print, "text", INLAY_EXTRUDER_SLOT)],
                           os.path.join(EXPORT_DIR, f"{TRACK_LABEL}_lid.3mf"))

    if EXPORT_RENDER:
        lid_open = lid.copy()
        lid_open.name = "lid_open"
        bpy.context.collection.objects.link(lid_open)
        lid_open.matrix_world = open_matrix(STOP_DEG)
        inlay_open = inlay.copy()
        inlay_open.name = "text_open"
        bpy.context.collection.objects.link(inlay_open)
        inlay_open.matrix_world = open_matrix(STOP_DEG)
        setup_material(box, BOX_RGBA)
        for o in (lid, lid_print):   # lid_open shares lid's mesh data
            setup_material(o, LID_RGBA)
        for o in (inlay, inlay_print):
            setup_material(o, INLAY_RGBA)
        render_views({
            "1_closed_iso": ([box, lid, inlay], (0.6, -1.0, 0.6)),
            "2_closed_top": ([box, lid, inlay], (0.001, -0.3, 1.0)),
            "5_closed_back": ([box, lid, inlay], (0.5, 1.0, 0.45)),
            "3_open_iso": ([box, lid_open, inlay_open], (0.6, -1.0, 0.7)),
            "4_open_side": ([box, lid_open, inlay_open], (1.0, 0.0, 0.05)),
            "6_lid_print": ([lid_print, inlay_print], (0.6, -1.0, 0.8)),
            "7_lid_print_bed": ([lid_print, inlay_print], (0.001, -0.3, -1.0)),
        }, os.path.join(EXPORT_DIR, f"renders_{TRACK_LABEL}"))

    print("Done.")

if __name__ == "__main__":
    main()
