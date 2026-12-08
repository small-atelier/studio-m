"""
Mission card box - three stacks of GW 11th edition mission cards (70 x 122mm,
unsleeved), side by side as they sit at the table: defender secondaries on the
left, mission/layout cards in the middle, attacker secondaries on the right.

Each well holds one stack lying flat, with a half-circle cut-out through the
floor and wall at both ends to get a finger under it. Full-height slip-over lid like the token box, the stacked-cards icon on top.
Each well floor carries its own icon: shield (defender), two circling arrows
(mission), crossed swords (attacker) - separate inlay parts, so shield and
swords can print blue and red. Mythos logo on the underside, mirrored so it reads with
the box turned over.

Well depth is set from a test print with the real cards (WELL_DEPTH); the
footprint follows from the card size.

Helpers are copied from ../dice-box/build_dice_box.py.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_card_box.py

Outputs land in output/, renders in output/renders/.
"""

import bpy
import bmesh
import json
import math
import mathutils
import os
import zipfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_BLENDER_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
_ICONS_DIR = os.path.join(_BLENDER_DIR, "assets", "icons")
MYTHOS_CONTOURS_PATH = os.path.join(_BLENDER_DIR, "card-stand", "logo_contours_v5.json")
MYTHOS_FONT_PATH = os.path.join(_BLENDER_DIR, "card-stand", "BaskervilleBold.ttf")
SHIELD_CONTOURS_PATH = os.path.join(_ICONS_DIR, "w40k_lc_shield_contours.json")
SWORDS_CONTOURS_PATH = os.path.join(_ICONS_DIR, "w40k_lc_swords_contours.json")
REFRESH_CONTOURS_PATH = os.path.join(_ICONS_DIR, "w40k_lc_refresh-cw_contours.json")
CARDS_CONTOURS_PATH = os.path.join(_ICONS_DIR, "cards_contours.json")

EXPORT_DIR = os.path.join(SCRIPT_DIR, "output")
RENDER_DIR = os.path.join(EXPORT_DIR, "renders")
RENDER_RESOLUTION = (1400, 1000)

BASE_COLOR = (0.05, 0.05, 0.05, 1.0)        # preview only
INLAY_COLOR = (1.0, 1.0, 1.0, 1.0)
DEFENDER_COLOR = (0.1, 0.3, 0.9, 1.0)
ATTACKER_COLOR = (0.85, 0.1, 0.1, 1.0)
CARD_PREVIEW_COLOR = (0.8, 0.75, 0.6, 1.0)
BASE_EXTRUDER_SLOT = 1
INLAY_EXTRUDER_SLOT = 2                     # Mythos logo, cards icon, mission-well arrows
DEFENDER_EXTRUDER_SLOT = 3                  # shield
ATTACKER_EXTRUDER_SLOT = 4                  # crossed swords

# ------------------------------------------------------------
# Dimensions (mm)
# ------------------------------------------------------------
CARD_W = 70.0
CARD_H = 122.0
CARD_T = 0.35               # GUESS - one unsleeved card
STACK_COUNT = 10            # cards in the tallest stack (fewer than 10 in practice)
STACKS = 3
WELL_CLEARANCE = 0.75       # per side
HEADROOM = 2.0              # above the stack

WALL = 2.0
FLOOR = 2.0
WELL_W = CARD_W + 2.0 * WELL_CLEARANCE
WELL_D = CARD_H + 2.0 * WELL_CLEARANCE
WELL_DEPTH = 11.0           # from the test print: the full stack plus headroom
EXT_W = STACKS * WELL_W + (STACKS + 1) * WALL
EXT_D = WELL_D + 2.0 * WALL
EXT_H = FLOOR + WELL_DEPTH

FINGER_R = 15.0             # half-circle cut-out at both ends of each well, centred on the
                            # box's outer edge, through floor and wall

LID_CLEARANCE = 0.3         # per side, skirt to box
LID_SKIRT_T = 1.6
LID_T = 2.0
LID_W = EXT_W + 2.0 * (LID_CLEARANCE + LID_SKIRT_T)
LID_D = EXT_D + 2.0 * (LID_CLEARANCE + LID_SKIRT_T)
LID_SKIRT = EXT_H           # full height: reaches the table
BED = 260.0

INSERT_DEPTH = 0.6
HOLE_OVERSHOOT = 0.5
CUT_OVERSHOOT = 1.0
BEVEL_W = 0.6

FLOOR_ICON_W = 40.0         # shield / arrows / swords on the well floors
LID_ICON_W = 60.0           # stacked cards on the lid
MYTHOS_LOGO_W = 70.0
MYTHOS_ASPECT = 376.0 / 720.0
MYTHOS_TEXT = "MYTHOS"
MYTHOS_TEXT_SPACING = 1.1
MYTHOS_GAP_FRAC = 0.15


# ============================================================
# HELPERS
# ============================================================


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)


def apply_boolean(target, cutter, operation):
    mod = target.modifiers.new("Bool", 'BOOLEAN')
    mod.object = cutter
    mod.operation = operation
    mod.solver = 'EXACT'
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return target


def union_onto(base, piece):
    return apply_boolean(base, piece, 'UNION')


def apply_bevel(obj, width, segments=2):
    mod = obj.modifiers.new("Bevel", 'BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


def mesh_volume(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    volume = bm.calc_volume()
    bm.free()
    return volume


def nonmanifold_fraction(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    total = len(bm.edges)
    bm.free()
    return bad / total if total else 0.0


def build_box(sx, sy, sz, center, name):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def extrude_xy(points, z0, thickness, name):
    bm = bmesh.new()
    verts = [bm.verts.new((p[0], p[1], z0)) for p in points]
    face = bm.faces.new(verts)
    result = bmesh.ops.extrude_face_region(bm, geom=[face])
    new_verts = [v for v in result['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0.0, 0.0, thickness), verts=new_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def join_objects(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].name = name
    return objs[0]


def dedupe_closed_loop(points, tol=1e-9):
    if len(points) > 1:
        x0, y0 = points[0]
        x1, y1 = points[-1]
        if abs(x0 - x1) < tol and abs(y0 - y1) < tol:
            return points[:-1]
    return points


def build_icon_solid_xy(contours, icon_w, icon_h, center_x, center_y, z0, thickness, name_prefix):
    """Largest ring first, so islands inside holes are re-added after their hole is cut."""
    icon_x0 = center_x - icon_w / 2.0
    icon_y0 = center_y - icon_h / 2.0
    rings = []
    for c in contours:
        pts = dedupe_closed_loop([(icon_x0 + u * icon_w, icon_y0 + v * icon_h) for u, v in c["points"]])
        area = 0.5 * abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                             for i in range(len(pts))))
        rings.append((area, c["hole"], pts))
    rings.sort(key=lambda r: -r[0])
    assert not rings[0][1], f"{name_prefix}: largest contour is a hole"
    solid = extrude_xy(rings[0][2], z0, thickness, f"{name_prefix}_0")
    for i, (_, hole, pts) in enumerate(rings[1:], start=1):
        if hole:
            cutter = extrude_xy(pts, z0 - HOLE_OVERSHOOT, thickness + 2 * HOLE_OVERSHOOT, f"{name_prefix}_hole_{i}")
            apply_boolean(solid, cutter, 'DIFFERENCE')
        else:
            union_onto(solid, extrude_xy(pts, z0, thickness, f"{name_prefix}_{i}"))
    return solid


def build_wordmark_xy(text, width, center_x, z0, thickness, name):
    """Text prism read from above, scaled to `width`, centered on (center_x, 0). Returns (obj, height)."""
    curve = bpy.data.curves.new(f"{name}_curve", type='FONT')
    curve.body = text
    curve.font = bpy.data.fonts.load(MYTHOS_FONT_PATH, check_existing=True)
    curve.size = 10.0
    curve.space_character = MYTHOS_TEXT_SPACING
    curve.extrude = thickness / 2.0
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    scale = width / (max(xs) - min(xs))
    mid_x, mid_y = (max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0
    for v in bm.verts:
        v.co.x = center_x + (v.co.x - mid_x) * scale
        v.co.y = (v.co.y - mid_y) * scale
        v.co.z += z0 + thickness / 2.0
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    return obj, (max(ys) - min(ys)) * scale


def build_mythos_logo(center_x, center_y, z0, thickness, name, mirror=False):
    """Icon above the MYTHOS wordmark, both MYTHOS_LOGO_W wide, read from above - or, with
    mirror, from below with the part turned over its front edge (y-flip + reverse_faces)."""
    icon_h = MYTHOS_LOGO_W * MYTHOS_ASPECT
    gap = MYTHOS_GAP_FRAC * icon_h
    text, text_h = build_wordmark_xy(MYTHOS_TEXT, MYTHOS_LOGO_W, center_x, z0, thickness, f"{name}_text")
    total_h = icon_h + gap + text_h
    text.data.transform(mathutils.Matrix.Translation((0.0, center_y - total_h / 2.0 + text_h / 2.0, 0.0)))
    with open(MYTHOS_CONTOURS_PATH) as f:
        contours = json.load(f)
    icon = build_icon_solid_xy(contours, MYTHOS_LOGO_W, icon_h, center_x, center_y + total_h / 2.0 - icon_h / 2.0,
                               z0, thickness, f"{name}_icon")
    logo = join_objects([icon, text], name)
    if mirror:
        bm = bmesh.new()
        bm.from_mesh(logo.data)
        for v in bm.verts:
            v.co.y = 2.0 * center_y - v.co.y
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
        bm.to_mesh(logo.data)
        bm.free()
    return logo


def rotate_x_180(obj, cy, cz):
    """Turn a part over for printing: a rotation (y and z both flip), not a mirror."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for v in bm.verts:
        x, y, z = v.co
        v.co = (x, 2.0 * cy - y, 2.0 * cz - z)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()


def apply_color(obj, name, rgba):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def render(name, objs, elev_deg=55.0):
    xs, ys, zs = [], [], []
    for obj in objs:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ mathutils.Vector(corner)
            xs.append(wc.x); ys.append(wc.y); zs.append(wc.z)
    center = mathutils.Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2))
    size = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    distance = size * 1.4
    elev = math.radians(elev_deg)
    cam_data = bpy.data.cameras.new("RenderCam")
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = size * 1.15
    cam = bpy.data.objects.new("RenderCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = center + mathutils.Vector((0.0, -distance * math.cos(elev), distance * math.sin(elev)))
    up_sign = 1.0 if elev_deg > 0 else -1.0
    cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam
    light_data = bpy.data.lights.new("RenderLight", type='SUN')
    light_data.energy = 3.0
    light = bpy.data.objects.new("RenderLight", light_data)
    bpy.context.collection.objects.link(light)
    light.location = center + mathutils.Vector((distance * 0.4, -distance * 0.6, up_sign * distance))
    light.rotation_euler = (center - light.location).to_track_quat('-Z', 'Y').to_euler()
    scene = bpy.context.scene
    try:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = RENDER_RESOLUTION
    scene.render.filepath = os.path.join(RENDER_DIR, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {scene.render.filepath}")
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.objects.remove(light, do_unlink=True)


def export_stl(obj, filename):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(EXPORT_DIR, filename)
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True)
    print(f"Exported {path}")


def export_project_3mf(parts, path):
    """Anycubic Slicer Next project-3mf (per-part `extruder` metadata) - see
    ../army-tokens/build_hashut_aos_tokens.py's export_project_3mf for the rationale."""
    leaf_objects_xml, components_xml, parts_config_xml = [], [], []
    next_id = 1
    for obj, name, slot in parts:
        mesh = obj.data
        mesh.calc_loop_triangles()
        mw = obj.matrix_world
        verts_xml = "".join(f'<vertex x="{co.x:.5f}" y="{co.y:.5f}" z="{co.z:.5f}"/>'
                            for co in (mw @ v.co for v in mesh.vertices))
        tris_xml = "".join(f'<triangle v1="{t.vertices[0]}" v2="{t.vertices[1]}" v3="{t.vertices[2]}"/>'
                           for t in mesh.loop_triangles)
        leaf_id = next_id
        next_id += 1
        leaf_objects_xml.append(f'<object id="{leaf_id}" type="model"><mesh><vertices>{verts_xml}</vertices>'
                                f'<triangles>{tris_xml}</triangles></mesh></object>')
        components_xml.append(f'<component objectid="{leaf_id}"/>')
        parts_config_xml.append(f'<part id="{leaf_id}" subtype="normal_part">'
                                f'<metadata key="name" value="{name}.stl"/>'
                                f'<metadata key="extruder" value="{slot}"/></part>')
    parent_id = next_id
    model_xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                 '<model unit="millimeter" xml:lang="en-US" '
                 'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
                 f'<resources>{"".join(leaf_objects_xml)}'
                 f'<object id="{parent_id}" type="model"><components>{"".join(components_xml)}</components></object>'
                 f'</resources><build><item objectid="{parent_id}"/></build></model>')
    content_types = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                     '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    model_settings = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>'
                      f'<object id="{parent_id}"><metadata key="name" value="plate"/>'
                      f'{"".join(parts_config_xml)}</object></config>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
        zf.writestr("Metadata/model_settings.config", model_settings)
    print(f"Exported {path}")


def check(name, obj, expect_vol=None, tol=0.02):
    vol, nm = mesh_volume(obj), nonmanifold_fraction(obj)
    print(f"{name}: volume={vol:.1f}mm3 (non-manifold {nm:.4f})")
    assert vol > 0.0 and nm == 0.0, f"{name}: broken mesh"
    if expect_vol is not None:
        assert abs(vol - expect_vol) / expect_vol < tol, f"{name}: {vol:.1f} vs expected ~{expect_vol:.1f}mm3"


def build_contour_icon(path, width, center_x, center_y, z0, thickness, name):
    with open(path) as f:
        data = json.load(f)
    return build_icon_solid_xy(data["polygons"], width, width * data["aspect"], center_x, center_y,
                               z0, thickness, name)


def build_cylinder(r, cx, cy, z0, h, name, segments=96):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=r, radius2=r, depth=h)
    bmesh.ops.translate(bm, vec=(cx, cy, z0 + h / 2.0), verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def well_centers_x():
    return [-EXT_W / 2.0 + WALL + WELL_W / 2.0 + i * (WELL_W + WALL) for i in range(STACKS)]


# ============================================================
# BASE
# ============================================================


def build_base():
    shell = build_box(EXT_W, EXT_D, EXT_H, (0.0, 0.0, EXT_H / 2.0), "base_shell")
    apply_bevel(shell, BEVEL_W)

    well_h = WELL_DEPTH + CUT_OVERSHOOT
    cutters = [build_box(WELL_W, WELL_D, well_h, (x, 0.0, FLOOR + well_h / 2.0), f"well_{i}")
               for i, x in enumerate(well_centers_x())]
    # Half-circle finger cut-outs at both short ends of every well (front -y and back +y),
    # through the whole height
    assert FINGER_R < WELL_W / 2.0 - 5.0, "finger cut-out too wide for the well"
    for i, x in enumerate(well_centers_x()):
        for side, sy in (("front", -1.0), ("back", 1.0)):
            cutters.append(build_cylinder(FINGER_R, x, sy * EXT_D / 2.0, -CUT_OVERSHOOT,
                                          EXT_H + 2.0 * CUT_OVERSHOOT, f"finger_{side}_{i}"))
    cutter = cutters[0]
    for c in cutters[1:]:
        cutter = union_onto(cutter, c)
    apply_boolean(shell, cutter, 'DIFFERENCE')
    check("card_box_base", shell)

    assert MYTHOS_LOGO_W < EXT_D - 2.0 * WALL, "underside logo too big"
    cut = build_mythos_logo(0.0, 0.0, -HOLE_OVERSHOOT, INSERT_DEPTH + HOLE_OVERSHOOT, "base_logo_cut", mirror=True)
    apply_boolean(shell, cut, 'DIFFERENCE')
    logo = build_mythos_logo(0.0, 0.0, 0.0, INSERT_DEPTH, "base_logo", mirror=True)
    xs = well_centers_x()
    floor_icons = ((SHIELD_CONTOURS_PATH, xs[0], "shield"), (REFRESH_CONTOURS_PATH, xs[1], "arrows"),
                   (SWORDS_CONTOURS_PATH, xs[2], "swords"))
    cutters = [build_contour_icon(p, FLOOR_ICON_W, x, 0.0, FLOOR - INSERT_DEPTH, INSERT_DEPTH + HOLE_OVERSHOOT,
                                  f"{n}_cut") for p, x, n in floor_icons]
    apply_boolean(shell, join_objects(cutters, "floor_icon_cutters"), 'DIFFERENCE')
    shield, arrows, swords = [build_contour_icon(p, FLOOR_ICON_W, x, 0.0, FLOOR - INSERT_DEPTH, INSERT_DEPTH, n)
                              for p, x, n in floor_icons]
    check("card_box_base_cut", shell)
    check("card_box_base_inlay", logo)
    for n, o in (("shield", shield), ("arrows", arrows), ("swords", swords)):
        check(f"card_box_floor_{n}", o)
    return shell, logo, shield, arrows, swords


# ============================================================
# LID
# ============================================================


def build_lid():
    """Built the way it sits on the box, then turned over for printing (icons on the bed)."""
    top_z = LID_SKIRT + LID_T
    shell = build_box(LID_W, LID_D, top_z, (0.0, 0.0, top_z / 2.0), "lid_shell")
    apply_bevel(shell, BEVEL_W)
    in_w, in_d = EXT_W + 2.0 * LID_CLEARANCE, EXT_D + 2.0 * LID_CLEARANCE
    hollow = build_box(in_w, in_d, LID_SKIRT + CUT_OVERSHOOT, (0.0, 0.0, (LID_SKIRT - CUT_OVERSHOOT) / 2.0), "hollow")
    apply_boolean(shell, hollow, 'DIFFERENCE')
    check("card_box_lid_shell", shell, LID_W * LID_D * top_z - in_w * in_d * LID_SKIRT, tol=0.02)

    cutter = build_contour_icon(CARDS_CONTOURS_PATH, LID_ICON_W, 0.0, 0.0, top_z - INSERT_DEPTH,
                                INSERT_DEPTH + HOLE_OVERSHOOT, "cards_cut")
    apply_boolean(shell, cutter, 'DIFFERENCE')
    cards = build_contour_icon(CARDS_CONTOURS_PATH, LID_ICON_W, 0.0, 0.0, top_z - INSERT_DEPTH, INSERT_DEPTH, "cards")

    check("card_box_lid", shell)
    check("card_box_lid_cards", cards)
    return shell, cards


# ============================================================
# MAIN
# ============================================================


def main():
    os.makedirs(RENDER_DIR, exist_ok=True)
    print(f"card box: wells {WELL_W:.1f} x {WELL_D:.1f} x {WELL_DEPTH:.1f} deep, "
          f"outside {EXT_W:.1f} x {EXT_D:.1f} x {EXT_H:.1f}mm; lid {LID_W:.1f} x {LID_D:.1f} x {LID_SKIRT + LID_T:.1f}mm")
    assert LID_W < BED and LID_D < BED, f"lid {LID_W:.1f} x {LID_D:.1f} doesn't fit the {BED:.0f}mm bed"

    clear_scene()
    base, logo, shield, arrows, swords = build_base()
    apply_color(base, "base_black", BASE_COLOR)
    apply_color(logo, "inlay_white", INLAY_COLOR)
    apply_color(shield, "defender_blue", DEFENDER_COLOR)
    apply_color(arrows, "inlay_white", INLAY_COLOR)
    apply_color(swords, "attacker_red", ATTACKER_COLOR)
    logo.hide_render = True
    stacks = []
    for i, x in enumerate(well_centers_x()):
        h = STACK_COUNT * CARD_T
        st = build_box(CARD_W, CARD_H, h, (x, 0.0, FLOOR + h / 2.0), f"stack_{i}")
        apply_color(st, "cards", CARD_PREVIEW_COLOR)
        stacks.append(st)
    render("card_box_with_cards", [base] + stacks)
    for st in stacks:
        bpy.data.objects.remove(st, do_unlink=True)
    render("card_box_base", [base, shield, arrows, swords])
    logo.hide_render = False
    render("card_box_base_underside", [base, logo], elev_deg=-70.0)
    export_stl(base, "card_box_base_base.stl")
    white = join_objects([logo, arrows], "base_white")
    export_stl(white, "card_box_base_inlay.stl")
    export_stl(shield, "card_box_base_shield.stl")
    export_stl(swords, "card_box_base_swords.stl")
    export_project_3mf([(base, "base", BASE_EXTRUDER_SLOT), (white, "inlay", INLAY_EXTRUDER_SLOT),
                        (shield, "shield", DEFENDER_EXTRUDER_SLOT), (swords, "swords", ATTACKER_EXTRUDER_SLOT)],
                       os.path.join(EXPORT_DIR, "card_box_base_anycubic.3mf"))

    clear_scene()
    lid, cards = build_lid()
    apply_color(lid, "base_black", BASE_COLOR)
    apply_color(cards, "inlay_white", INLAY_COLOR)
    render("card_box_lid_top", [lid, cards], elev_deg=70.0)
    top_z = LID_SKIRT + LID_T
    for obj in (lid, cards):
        rotate_x_180(obj, 0.0, top_z / 2.0)
    export_stl(lid, "card_box_lid_base.stl")
    export_stl(cards, "card_box_lid_inlay.stl")
    export_project_3mf([(lid, "base", BASE_EXTRUDER_SLOT), (cards, "cards", INLAY_EXTRUDER_SLOT)],
                       os.path.join(EXPORT_DIR, "card_box_lid_anycubic.3mf"))


if __name__ == "__main__":
    main()
