"""
Warhammer 40,000 (11th edition) per-table token kit (Blender bpy) - generic state tokens for
any army, plus wound trays. Two-colour FDM, flush recess/insert inlay on both faces (black
base, white inlay by default - pick the filaments in the slicer). Lives in the w40k_table box
(../spearhead-box FORCES).

Adapted from build_hashut_tokens.py - the generic helpers, recess/insert pipeline, 3MF
exporters and boolean-safety patterns (border cut as its own sequential difference, one
combined content cut, volume-diff asserts) are carried over unchanged.

Hex tokens (33mm pointy-top, the Spearhead kits' hex - same box wells), an icon per face, the
back mirrored so it reads when flipped (see HEX_TOKENS):
  movement  Advanced / Fell Back       - this turn only
  shock     Half-strength / Battle-shocked - mark at/below half-strength, flip on a failed test
  stance    Stationary / Hidden        - Stationary for Indirect Fire, Hidden spans two turns
  control   Attacker / Defender        - on an objective; flip when control changes
Square tokens (30mm):
  secured       padlock both faces     - on top of a control token: sticky objective
  operation_N   sword+N / shield+N, N = 1..5 - the mission deck's operation markers; print 2
                of each so both players can have the same number out
Wound trays: the Hashut arrow trays for 12mm dice (single + double), a filled heart on the
arrowhead.

Icons are Lucide line icons (ISC), rendered with a 2.6/24 stroke and traced into
../assets/icons/ (w40k_lc_*) by ../icon-trace/extract_icon_contours.py. Traced icons can nest
(the skull's eyes sit inside the skull's hole), so build_nested_icon_solid adds and cuts
contours level by level instead of build_icon_solid's union-all-then-cut.

Run (every piece):
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_w40k_table_tokens.py
One kind of piece:
  ... build_w40k_table_tokens.py -- --only hex   (--only hex | square | tray)

Outputs land in output/w40k_table/, renders in output/w40k_table/renders/.
"""

import bpy
import bmesh
import json
import math
import mathutils
import os
import sys
import zipfile

# ============================================================
# CLI ARGS
# ============================================================


def _parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    pieces, render = ["hex", "square", "tray"], True
    i = 0
    while i < len(argv):
        if argv[i] == "--only":
            pieces = [argv[i + 1]]; i += 2
        elif argv[i] == "--no-render":
            render = False; i += 1
        else:
            i += 1
    return pieces, render


PIECES, RENDER_IMAGES = _parse_args()

# ============================================================
# CONFIG (all mm)
# ============================================================

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ICONS_DIR = os.path.join(SCRIPT_DIR, "..", "assets", "icons")
TEXT_FONT_PATH = os.path.join(SCRIPT_DIR, "..", "assets", "fonts", "ArialBlack.ttf")   # operation numbers

FORCE = "w40k_table"
OUTPUT_ROOT = os.path.join(SCRIPT_DIR, "output", FORCE)
EXPORT_DIR = OUTPUT_ROOT
RENDER_DIR = os.path.join(EXPORT_DIR, "renders")
EXPORT_STL = True
EXPORT_3MF = True

BASE_COLOR = (0.04, 0.04, 0.04, 1.0)   # black - preview only, filaments are picked in the slicer
INLAY_COLOR = (0.92, 0.92, 0.92, 1.0)  # white
BASE_EXTRUDER_SLOT = 1
INLAY_EXTRUDER_SLOT = 2
# Side-coded tokens (control, secured, operation markers) get one inlay per face: front
# (attacker) red, back (defender) blue, each in its own slot. Each face's inlay sits in its own
# layers, so a print still only swaps between black and one colour per layer.
ATTACKER_COLOR = (0.75, 0.12, 0.12, 1.0)
DEFENDER_COLOR = (0.12, 0.30, 0.80, 1.0)
FRONT_EXTRUDER_SLOT = 2
BACK_EXTRUDER_SLOT = 3
SIDE_CODED = {"control", "secured"}       # plus every operation marker
RENDER_RESOLUTION = (1200, 1200)

PLATE_T = 3.0               # token thickness - a 7-stack fills the box's 22mm wells
INSERT_DEPTH = 0.6
POCKET_POKE = 0.4
HOLE_OVERSHOOT = 0.5
BEVEL_W = 0.5

BORDER_INSET = 1.5
BORDER_WIDTH = 1.8

BOLD_OFFSET = 0.0
TEXT_SPACING = 1.1

# ---- Hex tokens ----
HEX_FLAT_TO_FLAT = 33.0
HEX_INNER_FLAT_TO_FLAT = HEX_FLAT_TO_FLAT - 2.0 * (BORDER_INSET + BORDER_WIDTH)
HEX_CONTENT_CLEARANCE = 1.0
HEX_ICON_MAX = 17.0         # icon's longer side

# ---- Square tokens ----
SQUARE_SIZE = 30.0
SQUARE_INNER = SQUARE_SIZE - 2.0 * (BORDER_INSET + BORDER_WIDTH)
SQUARE_CONTENT_CLEARANCE = 1.0
SECURED_ICON_MAX = 17.0
OP_ICON_MAX = 10.0
OP_NUM_CAP = 7.5            # measured capital/digit height
OP_GAP = 1.4
OP_COUNT = 5

# ---- Wound trays (build_hashut_tokens.py's arrow tray, 12mm dice) ----
DIE_SIZE = 12.0
DIE_CLEARANCE = 0.4
TRAY_POCKET_W = DIE_SIZE + 2.0 * DIE_CLEARANCE    # 12.8
TRAY_POCKET_DEPTH = 5.0
TRAY_FLOOR_T = 1.5
TRAY_T = TRAY_POCKET_DEPTH + TRAY_FLOOR_T         # 6.5
TRAY_WALL = 2.6
TRAY_BODY_W = TRAY_POCKET_W + 2.0 * TRAY_WALL     # 18.0
TRAY_DOUBLE_BODY_W = 2.0 * TRAY_POCKET_W + 3.0 * TRAY_WALL   # 33.4
TRAY_HEAD_L = 18.0
TRAY_ICON_W = 7.0
TRAY_ICON_TOP_Z = 17.0
TRAY_CONTENT_CLEARANCE = 1.0
TRAY_ICON = "w40k_lc_heart"

# ---- Icons: role -> traced icon name in ../assets/icons ----
ICONS = {
    "advanced": "w40k_lc_chevrons-right", "fell_back": "w40k_lc_undo-2",
    "half_strength": "w40k_lc_half", "battle_shocked": "w40k_lc_skull",
    "stationary": "w40k_lc_anchor", "hidden": "w40k_lc_eye-off",
    "attacker": "w40k_lc_sword", "defender": "w40k_lc_shield",
    "secured": "w40k_lc_lock",
}

# output name -> (front role, back role)
HEX_TOKENS = {
    "movement": ("advanced", "fell_back"),
    "shock": ("half_strength", "battle_shocked"),
    "stance": ("stationary", "hidden"),
    "control": ("attacker", "defender"),
}

# ============================================================
# GENERIC HELPERS (verbatim from build_hashut_tokens.py)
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


def apply_transform(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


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


def _extrude_profile(points, plane, offset, thickness, name):
    """Build a flat face from a closed 2D point loop and extrude it into a
    solid prism. `plane` is 'XZ' (points are (x, z), extrude along Y).
    `offset` is the fixed Y of the starting face; extrusion runs
    +thickness from there."""
    bm = bmesh.new()
    verts = [bm.verts.new((p[0], offset, p[1])) for p in points]
    face = bm.faces.new(verts)
    result = bmesh.ops.extrude_face_region(bm, geom=[face])
    new_verts = [v for v in result['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0.0, thickness, 0.0), verts=new_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def join_objects(objs, name):
    """Merge several non-overlapping-with-each-other pieces into ONE mesh
    object before a single boolean call - the established fix in this repo
    for EXACT-solver corruption on long boolean chains (see
    feedback_blender_boolean_fragility memory / card-stand scripts):
    combine same-type cutters/pieces first, one boolean per category
    instead of one boolean per piece."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].name = name
    return objs[0]


def dedupe_closed_loop(points, tol=1e-9):
    """Traced contours from skimage's find_contours come back as closed
    rings with the first and last point identical (confirmed: every hole
    contour in bull_contours.json has this, the outer ones don't) - left
    in, that duplicate vertex makes bm.faces.new build a degenerate ngon
    (a zero-length edge back to a coincident vertex), which is what was
    producing ~50% non-manifold edges on the extruded solid and letting
    the EXACT solver silently corrupt the shell on the DIFFERENCE step.
    Drop it before building any face from these points."""
    if len(points) > 1:
        x0, y0 = points[0]
        x1, y1 = points[-1]
        if abs(x0 - x1) < tol and abs(y0 - y1) < tol:
            return points[:-1]
    return points


def mirror_points_x(points):
    """Flip a closed (x, z) point loop's X coordinate - used for every
    back-face icon piece so it reads correctly (not mirrored) when the
    token is flipped over and viewed from behind. See module docstring."""
    return [(-x, z) for x, z in points]


def mirror_mesh_x(obj):
    """Same mirroring for a built text mesh - flips vertex.co.x directly
    (not a negative-scale transform, which would need its own normal
    fixup) then recalculates face normals so the boolean union still sees
    a consistent outward-facing solid."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for v in bm.verts:
        v.co.x = -v.co.x
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def compute_scene_bounds():
    xs, ys, zs = [], [], []
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH':
            continue
        for corner in obj.bound_box:
            world_corner = obj.matrix_world @ mathutils.Vector(corner)
            xs.append(world_corner.x)
            ys.append(world_corner.y)
            zs.append(world_corner.z)
    if not xs:
        return mathutils.Vector((0.0, 0.0, 0.0)), 10.0
    center = mathutils.Vector((
        (min(xs) + max(xs)) / 2,
        (min(ys) + max(ys)) / 2,
        (min(zs) + max(zs)) / 2,
    ))
    size = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    return center, size


def setup_camera_and_light(center, distance, ortho_scale, from_back=False):
    """Camera looks along +/-Y at the given face. Two bugs fixed here after
    inspecting the first two render passes:
    1. The light has to flip to the SAME side as the camera (not stay
       fixed on the front's -Y side) - otherwise a back-face render points
       the camera at the one face the light isn't illuminating, and comes
       back solid black.
    2. The camera's rotation has to be built via a look-at (track_quat,
       world +Z kept as "up") rather than a hand-picked +/-90 degree Euler
       - a raw sign-flipped Euler rotation changes the camera's ROLL too,
       which flipped the back render top-to-bottom (bull/number/text order
       reversed) instead of just mirroring left-right the way the geometry
       itself was mirrored (see mirror_points_x / mirror_mesh_x - both
       only ever flip X, assuming a "walk around and view from behind"
       flip around the vertical axis, not a top-to-bottom coin flip)."""
    sign = 1.0 if from_back else -1.0

    cam_data = bpy.data.cameras.new("RenderCam")
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = ortho_scale
    cam = bpy.data.objects.new("RenderCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = center + mathutils.Vector((0.0, sign * distance, 0.0))
    cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam

    light_data = bpy.data.lights.new("RenderLight", type='SUN')
    light_data.energy = 3.0
    light = bpy.data.objects.new("RenderLight", light_data)
    bpy.context.collection.objects.link(light)
    light.location = center + mathutils.Vector((distance * 0.3, sign * distance * 1.5, distance * 0.6))
    direction = center - light.location
    light.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    return cam


def render_face(name, from_back=False):
    """Frames on every mesh currently in the scene (compute_scene_bounds
    scans bpy.context.scene.objects) - so rendering with both the base
    plate and the inlay present shows the assembled two-color result."""
    center, size = compute_scene_bounds()
    distance = size * 1.2
    setup_camera_and_light(center, distance, size * 1.15, from_back=from_back)
    scene = bpy.context.scene
    try:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = RENDER_RESOLUTION
    scene.render.filepath = os.path.join(RENDER_DIR, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {scene.render.filepath}")


def export_stl(obj, filename):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(EXPORT_DIR, filename)
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True)
    print(f"Exported {path}")


def apply_color(obj, name, rgba):
    """Viewport/render-only material (EEVEE Principled BSDF base color) so
    the base-plate/inlay preview renders actually show the intended
    two-color look - has no bearing on the exported geometry."""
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


def export_3mf(parts, path):
    """A 3MF is just a zip of a few XML parts - no external library needed.
    Writes every part as its own named <object>, tagged with a color via
    the materials-extension <colorgroup>. Adapted from
    ~/best/site/assets/code/procedural-mesh/scout-name-tags/gear_name_tag.py's
    export_3mf - that project's own memory flags why this matters: a
    slicer auto-centers each independently-imported STL, which breaks the
    base/inlay's relative alignment - a single 3MF with multiple objects
    keeps them in the same coordinate space, so they still align exactly
    on import. `parts` is a list of (obj, (r, g, b, a), name), 0..1 each."""
    os.makedirs(os.path.dirname(path), exist_ok=True)

    colors = []
    color_index = {}

    def color_id(rgba):
        key = tuple(round(c, 4) for c in rgba)
        if key not in color_index:
            color_index[key] = len(colors)
            colors.append(key)
        return color_index[key]

    objects_xml = []
    build_items = []
    next_id = 2   # id=1 is reserved for the colorgroup resource

    for obj, rgba, name in parts:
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

        obj_id = next_id
        next_id += 1
        objects_xml.append(
            f'<object id="{obj_id}" name="{name}" type="model" pid="1" pindex="{color_id(rgba)}">'
            f'<mesh><vertices>{verts_xml}</vertices>'
            f'<triangles>{tris_xml}</triangles></mesh></object>'
        )
        build_items.append(f'<item objectid="{obj_id}"/>')

    colors_xml = "".join(
        f'<m:color color="#{int(r*255):02X}{int(g*255):02X}{int(b*255):02X}{int(a*255):02X}"/>'
        for (r, g, b, a) in colors
    )

    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
        'xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02">'
        f'<resources><m:colorgroup id="1">{colors_xml}</m:colorgroup>'
        f'{"".join(objects_xml)}</resources>'
        f'<build>{"".join(build_items)}</build></model>'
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
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        '</Relationships>'
    )

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
    print(f"Exported {path}")


def export_project_3mf(parts, path):
    """Anycubic Slicer Next's own project-3mf flavor (Bambu Studio/
    OrcaSlicer lineage: Metadata/model_settings.config) - adapted directly
    from ~/best/site's scout-name-tags project (gear_name_tag.py's own
    export_project_3mf), which found that slicer ignores the standard 3MF
    color hint entirely (both <basematerials> and <colorgroup> came back
    flat/same-color on import there) and only reads its own `extruder`
    metadata per part, referencing whatever filament is physically loaded
    in that numbered slot - see BASE_EXTRUDER_SLOT/INLAY_EXTRUDER_SLOT.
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


# ============================================================
# ICON/TEXT RELIEF (front + mirrored back), shared by both pieces
#
# Every element (icon, number, text line) is first built as its own
# free-standing solid, with any internal hole-cutting done in isolation -
# NOT by booleaning straight onto the token shell piece by piece. Only
# once a whole side's relief (icon + number + text, joined - they don't
# touch each other, so a plain mesh join is enough, no boolean needed for
# that step) is a single finished solid does it get ONE union onto the
# shell. Two sides = two booleans on the shell, not ~14 one-per-contour
# ones - see feedback_blender_boolean_fragility: the EXACT solver
# corrupts unpredictably on long chains onto the same growing target, and
# 14 sequential ops on one shell (discovered the hard way - see git log)
# was well past where card_stand_v7_trophy's own ~10-op chain (a single
# icon+wordmark+numeral+subtitle pass, one side only) still holds up.
# ============================================================


def load_contours(path):
    """Returns (polygons, aspect h/w) - see ../icon-trace/extract_icon_contours.py."""
    with open(path) as f:
        data = json.load(f)
    return data["polygons"], data["aspect"]


def face_span(mirror, depth, poke):
    """(offset, thickness) for a solid sitting on the given face: flush
    with it (poke=0, a real printable insert) or an oversized pocket
    CUTTER (poke>0, pokes out past the plate's own outer face by `poke` -
    see POCKET_POKE). Front face is at y=0, growing INTO the plate (+Y);
    back face is at y=PLATE_T, growing into the plate in -Y."""
    if mirror:
        return (PLATE_T - depth, depth + poke)
    return (-poke, depth + poke)


def build_icon_solid(contours, icon_w, icon_h, center_x, top_z, mirror, name_prefix, poke=0.0):
    """Builds one icon (from traced contours) as its own free-standing
    solid, holes already cut - NOT yet unioned/differenced onto anything.
    Placed with its own top-left corner at (center_x - icon_w/2, top_z),
    scaled to icon_w x icon_h. poke=0.0 builds the real flush INSERT;
    poke=POCKET_POKE builds the oversized POCKET CUTTER for the same
    footprint (see face_span). Every point's X is mirrored for the back
    face so it reads correctly when viewed from behind (see module
    docstring). Returns (solid_obj, icon_bottom_z) - icon_bottom_z is the
    same for either poke value, since only the Y-depth changes."""
    icon_x0 = center_x - icon_w / 2.0
    icon_z0 = top_z - icon_h
    offset, thickness = face_span(mirror, INSERT_DEPTH, poke)

    outer_pts, hole_pts = [], []
    for c in contours:
        pts = [(icon_x0 + u * icon_w, icon_z0 + v * icon_h) for u, v in c["points"]]
        pts = dedupe_closed_loop(pts)
        if mirror:
            pts = mirror_points_x(pts)
        (hole_pts if c["hole"] else outer_pts).append(pts)
    assert outer_pts, f"{name_prefix}: traced icon has no outer contours"

    # Same per-contour chained union/difference pattern as
    # card_stand_v7_trophy.build_logo_icon - proven for this class of
    # multi-hole traced icon - just running on an isolated solid instead
    # of the token shell directly.
    solid = _extrude_profile(outer_pts[0], 'XZ', offset, thickness, f"{name_prefix}_0")
    for i, pts in enumerate(outer_pts[1:], start=1):
        union_onto(solid, _extrude_profile(pts, 'XZ', offset, thickness, f"{name_prefix}_{i}"))
    for i, pts in enumerate(hole_pts):
        # Overshoot both ends of the piece's own Y span so the cutter fully punches through
        # it (a letter/icon counter, e.g. the bull's eye) regardless of front/back or poke.
        cutter = _extrude_profile(pts, 'XZ', offset - HOLE_OVERSHOOT,
                                   thickness + 2 * HOLE_OVERSHOOT, f"{name_prefix}_hole_{i}")
        apply_boolean(solid, cutter, 'DIFFERENCE')

    return solid, icon_z0


def rect_points(w, h):
    """Rectangle outline (w wide, h tall) as a closed (x, z) loop,
    centered on the origin - square_points is just rect_points(s, s)."""
    hw, hh = w / 2.0, h / 2.0
    return [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]


def square_points(size):
    return rect_points(size, size)


def build_border_solid(shrink_fn, mirror, name_prefix, poke=0.0):
    """A thin ring/frame following the plate's own outline, inset from the
    real edge by BORDER_INSET - same recess/insert convention as every
    other element (poke=0 flush insert, poke=POCKET_POKE oversized
    cutter). `shrink_fn(inset)` returns the plate's own outline shrunk
    uniformly inward by `inset` on every side - e.g.
    `lambda inset: hex_points(FLAT_TO_FLAT - 2*inset)` for a hex, or
    `lambda inset: rect_points(W - 2*inset, H - 2*inset)` for a
    (possibly non-square) rectangle, so a hex and a rectangle can share
    this one function. No X-mirroring needed - the ring is rotationally
    symmetric, so front and back are identical shapes, just built at each
    face's own depth."""
    offset, thickness = face_span(mirror, INSERT_DEPTH, poke)
    outer_pts = shrink_fn(BORDER_INSET)
    inner_pts = shrink_fn(BORDER_INSET + BORDER_WIDTH)

    solid = _extrude_profile(outer_pts, 'XZ', offset, thickness, f"{name_prefix}_outer")
    cutter = _extrude_profile(inner_pts, 'XZ', offset - HOLE_OVERSHOOT,
                               thickness + 2 * HOLE_OVERSHOOT, f"{name_prefix}_inner_cut")
    apply_boolean(solid, cutter, 'DIFFERENCE')
    return solid


def _build_flat_text_mesh(text, size, thickness, font_path=TEXT_FONT_PATH):
    font = bpy.data.fonts.load(font_path)
    curve_data = bpy.data.curves.new(f"{text}_curve", type='FONT')
    curve_data.body = text
    curve_data.font = font
    curve_data.size = size
    curve_data.align_x = 'CENTER'
    curve_data.align_y = 'CENTER'
    curve_data.offset = BOLD_OFFSET
    curve_data.space_character = TEXT_SPACING
    curve_data.extrude = thickness / 2.0
    obj = bpy.data.objects.new(text, curve_data)
    bpy.context.collection.objects.link(obj)

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')

    # FONT-curve-to-mesh conversion leaves duplicate overlapping vertices at the cap-fill
    # boundary (confirmed: every text piece tested here, even a single "1", measured
    # ~0.57 non-manifold edge fraction right after convert() - a real Blender quirk, not
    # specific to any one glyph) - exactly the self-intersecting-geometry condition that
    # corrupts the EXACT boolean solver (it's what took the Desolation token's front
    # relief union from 3653mm3 to 202mm3). Merge-by-distance cleans it to 0.0 every time.
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def build_text_solid(text, size, center_x, top_z, mirror, poke=0.0, font_path=TEXT_FONT_PATH):
    """Same front/back-mirrored placement as build_icon_solid, for real
    vector text - a single object, no internal booleans needed. poke=0.0
    builds the real flush INSERT; poke=POCKET_POKE builds the oversized
    POCKET CUTTER for the same string/position (see face_span). Returns
    (solid_obj, text_bottom_z, text_width) - z/width are the same for
    either poke value, since only the Y-depth changes."""
    offset, thickness = face_span(mirror, INSERT_DEPTH, poke)
    obj = _build_flat_text_mesh(text, size, thickness, font_path)

    local_top_y = max(v.co.y for v in obj.data.vertices)
    local_bottom_y = min(v.co.y for v in obj.data.vertices)
    text_h = local_top_y - local_bottom_y
    text_w = max(v.co.x for v in obj.data.vertices) - min(v.co.x for v in obj.data.vertices)

    if mirror:
        mirror_mesh_x(obj)

    # Curve extrude is symmetric around its own local center plane, unlike the icon's
    # _extrude_profile (whose offset IS the fixed starting face) - so the object's own Y
    # location has to be the piece's MIDPOINT, not either tip - i.e. offset + thickness/2.
    mid_y = offset + thickness / 2.0

    obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    obj.location = (center_x, mid_y, top_z - local_top_y)
    apply_transform(obj)

    return obj, top_z - text_h, text_w


def carve_and_collect_inlay(shell, inserts, cutters, name_prefix):
    """ONE combined pocket cut (all cutters joined - safe, they occupy
    separate zones per element and per face, see face_span/module
    docstring) removes material from the shell for every icon/text
    element on both faces; the matching flush inserts are joined into ONE
    inlay object (same color, never touching) - NOT unioned onto the
    shell, since it's meant to print/be handled as its own separate part.
    Returns (shell, inlay)."""
    prev_volume = mesh_volume(shell)
    cutter_union = join_objects(cutters, f"{name_prefix}_cutters")
    apply_boolean(shell, cutter_union, 'DIFFERENCE')
    vol = mesh_volume(shell)
    assert 0.0 < vol < prev_volume, (
        f"{name_prefix}: pocket cut did not remove a sane amount of material "
        f"({prev_volume:.1f} -> {vol:.1f}mm3) - likely EXACT-solver corruption, see "
        f"feedback_blender_boolean_fragility memory."
    )

    inlay = join_objects(inserts, f"{name_prefix}_inlay")
    return shell, inlay



# ============================================================
# NESTED ICONS
# ============================================================


def _point_in_polygon(px, py, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > py) != (yj > py):
            if px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi:
                inside = not inside
        j = i
    return inside


def build_nested_icon_solid(contours, icon_w, icon_h, center_x, center_z, mirror, name_prefix, poke=0.0):
    """A traced icon as one free-standing solid, centered on (center_x, center_z). Each contour's
    nesting depth (how many others contain it) decides its job: even depths add material, odd
    depths cut it, applied shallowest first - so an island inside a hole (the Lucide skull's eyes)
    survives. Contours at one depth never overlap each other, so each level is one join and one
    boolean."""
    x0, z0 = center_x - icon_w / 2.0, center_z - icon_h / 2.0
    offset, thickness = face_span(mirror, INSERT_DEPTH, poke)

    loops = []
    for c in contours:
        pts = dedupe_closed_loop([(x0 + u * icon_w, z0 + v * icon_h) for u, v in c["points"]])
        loops.append(pts)
    depths = []
    for i, pts in enumerate(loops):
        px, pz = pts[0]
        depths.append(sum(1 for j, other in enumerate(loops) if j != i and _point_in_polygon(px, pz, other)))
    if mirror:
        loops = [mirror_points_x(pts) for pts in loops]

    solid = None
    for depth in range(max(depths) + 1):
        level = [pts for pts, d in zip(loops, depths) if d == depth]
        if not level:
            continue
        if depth % 2 == 0:
            pieces = [_extrude_profile(pts, 'XZ', offset, thickness, f"{name_prefix}_d{depth}_{k}")
                      for k, pts in enumerate(level)]
            piece = join_objects(pieces, f"{name_prefix}_d{depth}") if len(pieces) > 1 else pieces[0]
            solid = piece if solid is None else union_onto(solid, piece)
        else:
            cutters = [_extrude_profile(pts, 'XZ', offset - HOLE_OVERSHOOT, thickness + 2 * HOLE_OVERSHOOT,
                                        f"{name_prefix}_d{depth}_{k}") for k, pts in enumerate(level)]
            cutter = join_objects(cutters, f"{name_prefix}_d{depth}") if len(cutters) > 1 else cutters[0]
            apply_boolean(solid, cutter, 'DIFFERENCE')
    return solid


def icon_dims(icon_name, max_side):
    polygons, aspect = load_contours(os.path.join(ICONS_DIR, f"{icon_name}_contours.json"))
    if aspect >= 1.0:
        return polygons, max_side / aspect, max_side
    return polygons, max_side, max_side * aspect


def add_icon(inserts, cutters, icon_name, max_side, center_z, mirror, tag, usable_fn=None):
    polygons, w, h = icon_dims(icon_name, max_side)
    if usable_fn is not None:
        assert w <= min(usable_fn(center_z + h / 2.0), usable_fn(center_z - h / 2.0)), \
            f"{icon_name}: {w:.1f}mm wide doesn't fit at this height - shrink its max side"
    inserts.append(build_nested_icon_solid(polygons, w, h, 0.0, center_z, mirror, f"{tag}_ins"))
    cutters.append(build_nested_icon_solid(polygons, w, h, 0.0, center_z, mirror, f"{tag}_cut", poke=POCKET_POKE))
    return h


def split_inserts_by_face(inserts, name):
    """(front, back) inlay objects: each insert sits wholly on one face, front at y=0, back at
    y=PLATE_T, so its mean y says which."""
    front, back = [], []
    for obj in inserts:
        ys = [v.co.y for v in obj.data.vertices]
        (front if sum(ys) / len(ys) < PLATE_T / 2.0 else back).append(obj)
    assert front and back, f"{name}: expected inserts on both faces"
    return join_objects(front, f"{name}_inlay_front"), join_objects(back, f"{name}_inlay_back")


def finish_two_sided(shell, inserts, cutters, shrink_fn, name):
    """Border ring on both faces, border cut first as its own difference, then the one combined
    content cut (build_hashut_tokens.py's order). Side-coded tokens return the inlay split by
    face as a (front, back) pair."""
    border_cutters = []
    for mirror, tag in ((False, "front"), (True, "back")):
        inserts.append(build_border_solid(shrink_fn, mirror, f"{name}_border_{tag}_ins", poke=0.0))
        border_cutters.append(build_border_solid(shrink_fn, mirror, f"{name}_border_{tag}_cut", poke=POCKET_POKE))
    prev_vol = mesh_volume(shell)
    apply_boolean(shell, join_objects(border_cutters, f"{name}_border_cutters"), 'DIFFERENCE')
    vol = mesh_volume(shell)
    assert 0.0 < vol < prev_vol, f"{name}: border cut corrupted the shell ({prev_vol:.1f} -> {vol:.1f}mm3)"
    if name in SIDE_CODED or name.startswith("op"):
        front_back = split_inserts_by_face(inserts, name)
        shell, _ = carve_and_collect_inlay(shell, [front_back[0]], cutters, name)
        return shell, front_back
    return carve_and_collect_inlay(shell, inserts, cutters, name)


# ============================================================
# HEX TOKENS
# ============================================================


def hex_points(flat_to_flat):
    r = flat_to_flat / math.sqrt(3.0)
    return [(r * math.cos(math.radians(90.0 + 60.0 * k)), r * math.sin(math.radians(90.0 + 60.0 * k)))
            for k in range(6)]


def hex_width_at_z(flat_to_flat, z):
    r = flat_to_flat / math.sqrt(3.0)
    az = abs(z)
    if az >= r:
        return 0.0
    if az <= r / 2.0:
        return flat_to_flat
    return flat_to_flat * (1.0 - (az - r / 2.0) / (r / 2.0))


def build_hex_token(icons, front_role, back_role, name):
    shell = _extrude_profile(hex_points(HEX_FLAT_TO_FLAT), 'XZ', 0.0, PLATE_T, f"{name}_shell")
    apply_bevel(shell, BEVEL_W)
    usable = lambda z: hex_width_at_z(HEX_INNER_FLAT_TO_FLAT, z) - 2 * HEX_CONTENT_CLEARANCE
    inserts, cutters = [], []
    for role, mirror, tag in ((front_role, False, "front"), (back_role, True, "back")):
        add_icon(inserts, cutters, icons[role], HEX_ICON_MAX, 0.0, mirror, f"{name}_{tag}", usable)
    return finish_two_sided(shell, inserts, cutters, lambda inset: hex_points(HEX_FLAT_TO_FLAT - 2.0 * inset), name)


# ============================================================
# SQUARE TOKENS
# ============================================================


def _digit_height(text):
    obj, bottom_z, _ = build_text_solid(text, 10.0, 0.0, 0.0, False, poke=0.0)
    bpy.data.objects.remove(obj, do_unlink=True)
    return -bottom_z


def build_secured_token(icons):
    shell = build_box(SQUARE_SIZE, PLATE_T, SQUARE_SIZE, (0.0, PLATE_T / 2.0, 0.0), "secured_shell")
    apply_bevel(shell, BEVEL_W)
    inserts, cutters = [], []
    for mirror, tag in ((False, "front"), (True, "back")):
        add_icon(inserts, cutters, icons["secured"], SECURED_ICON_MAX, 0.0, mirror, f"secured_{tag}")
    return finish_two_sided(shell, inserts, cutters,
                            lambda inset: square_points(SQUARE_SIZE - 2.0 * inset), "secured")


def build_operation_token(icons, n):
    """Icon over number, block centered: sword + n on the front, shield + n on the back."""
    shell = build_box(SQUARE_SIZE, PLATE_T, SQUARE_SIZE, (0.0, PLATE_T / 2.0, 0.0), f"op{n}_shell")
    apply_bevel(shell, BEVEL_W)
    usable = SQUARE_INNER - 2 * SQUARE_CONTENT_CLEARANCE
    label = str(n)
    size = 10.0 * OP_NUM_CAP / _digit_height(label)
    inserts, cutters = [], []
    for role, mirror, tag in (("attacker", False, "front"), ("defender", True, "back")):
        _, _, icon_h = icon_dims(icons[role], OP_ICON_MAX)
        block_h = icon_h + OP_GAP + OP_NUM_CAP
        assert block_h <= usable, f"operation {n}: icon + number ({block_h:.1f}mm) taller than the border"
        top = block_h / 2.0
        add_icon(inserts, cutters, icons[role], OP_ICON_MAX, top - icon_h / 2.0, mirror, f"op{n}_{tag}")
        num_top = top - icon_h - OP_GAP
        for poke, bucket in ((0.0, inserts), (POCKET_POKE, cutters)):
            obj, _, text_w = build_text_solid(label, size, 0.0, num_top, mirror, poke=poke)
            bucket.append(obj)
        assert text_w <= usable, f"operation {n}: number {text_w:.1f}mm wider than the border"
    return finish_two_sided(shell, inserts, cutters,
                            lambda inset: square_points(SQUARE_SIZE - 2.0 * inset), f"op{n}")


# ============================================================
# WOUND TRAYS (build_hashut_tokens.py's arrow tray)
# ============================================================

TRAY_HEAD_BASE_Z = TRAY_BODY_W / 2.0
TRAY_TIP_Z = TRAY_HEAD_BASE_Z + TRAY_HEAD_L


def arrow_points(body_w):
    hw, hh = body_w / 2.0, TRAY_BODY_W / 2.0
    return [(-hw, -hh), (hw, -hh), (hw, TRAY_HEAD_BASE_Z), (0.0, TRAY_TIP_Z), (-hw, TRAY_HEAD_BASE_Z)]


def arrowhead_width_at_z(z, body_w):
    if z <= TRAY_HEAD_BASE_Z:
        return body_w
    return body_w * max(0.0, TRAY_TIP_Z - z) / TRAY_HEAD_L


def build_wound_tray(pockets):
    body_w = TRAY_BODY_W if pockets == 1 else TRAY_DOUBLE_BODY_W
    shell = _extrude_profile(arrow_points(body_w), 'XZ', 0.0, TRAY_T, "tray_shell")
    apply_bevel(shell, BEVEL_W)

    pitch = TRAY_POCKET_W + TRAY_WALL
    pocket_xs = [(i - (pockets - 1) / 2.0) * pitch for i in range(pockets)]
    pocket = join_objects([build_box(TRAY_POCKET_W, TRAY_POCKET_DEPTH + POCKET_POKE, TRAY_POCKET_W,
                                     (x, (TRAY_POCKET_DEPTH - POCKET_POKE) / 2.0, 0.0), f"tray_pocket_cut_{i}")
                           for i, x in enumerate(pocket_xs)], "tray_pocket_cut")
    prev_vol = mesh_volume(shell)
    apply_boolean(shell, pocket, 'DIFFERENCE')
    vol = mesh_volume(shell)
    assert 0.0 < vol < prev_vol, f"tray: die pocket cut corrupted the shell ({prev_vol:.1f} -> {vol:.1f}mm3)"

    polygons, w, h = icon_dims(TRAY_ICON, TRAY_ICON_W)
    center_z = TRAY_ICON_TOP_Z - h / 2.0
    usable = lambda z: arrowhead_width_at_z(z, body_w) - 2 * TRAY_CONTENT_CLEARANCE
    assert w <= min(usable(TRAY_ICON_TOP_Z), usable(TRAY_ICON_TOP_Z - h)), "tray icon too wide for the arrowhead"
    assert TRAY_ICON_TOP_Z - h >= TRAY_POCKET_W / 2.0 + TRAY_CONTENT_CLEARANCE, "tray icon runs into the die pocket"
    ins = build_nested_icon_solid(polygons, w, h, 0.0, center_z, False, "tray_icon_ins")
    cut = build_nested_icon_solid(polygons, w, h, 0.0, center_z, False, "tray_icon_cut", poke=POCKET_POKE)
    return carve_and_collect_inlay(shell, [ins], [cut], "tray")


# ============================================================
# MAIN
# ============================================================


def set_export_dir(path):
    global EXPORT_DIR, RENDER_DIR
    EXPORT_DIR = path
    RENDER_DIR = os.path.join(path, "renders")
    os.makedirs(RENDER_DIR, exist_ok=True)


def reorient_for_print(obj, thickness):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for v in bm.verts:
        x, y, z = v.co
        v.co = (x, z, thickness - y)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def export_piece(name, base, inlay, thickness, render_back):
    """`inlay` is one object, or a (front, back) pair for a side-coded token."""
    if isinstance(inlay, tuple):
        parts = [(base, "base", BASE_EXTRUDER_SLOT, BASE_COLOR, "base_black"),
                 (inlay[0], "inlay_front", FRONT_EXTRUDER_SLOT, ATTACKER_COLOR, "inlay_red"),
                 (inlay[1], "inlay_back", BACK_EXTRUDER_SLOT, DEFENDER_COLOR, "inlay_blue")]
    else:
        parts = [(base, "base", BASE_EXTRUDER_SLOT, BASE_COLOR, "base_black"),
                 (inlay, "inlay", INLAY_EXTRUDER_SLOT, INLAY_COLOR, "inlay_white")]
    for obj, part, _, _, _ in parts:
        vol, nm = mesh_volume(obj), nonmanifold_fraction(obj)
        print(f"{name}_{part}: volume={vol:.1f}mm3 (non-manifold {nm:.4f})")
        assert vol > 0.0, f"{name}: a boolean emptied {part}"

    for obj, _, _, rgba, mat in parts:
        apply_color(obj, mat, rgba)
    if RENDER_IMAGES:
        render_face(f"{name}_front", from_back=False)
        if render_back:
            render_face(f"{name}_back", from_back=True)

    for obj, _, _, _, _ in parts:
        reorient_for_print(obj, thickness)
    if EXPORT_STL:
        for obj, part, _, _, _ in parts:
            export_stl(obj, f"{name}_{part}.stl")
    if EXPORT_3MF:
        export_project_3mf([(obj, part, slot) for obj, part, slot, _, _ in parts],
                           os.path.join(EXPORT_DIR, f"{name}_anycubic.3mf"))


def main():
    set_export_dir(OUTPUT_ROOT)
    if "hex" in PIECES:
        for name, (front, back) in HEX_TOKENS.items():
            clear_scene()
            base, inlay = build_hex_token(ICONS, front, back, name)
            export_piece(name, base, inlay, PLATE_T, render_back=True)
    if "square" in PIECES:
        clear_scene()
        base, inlay = build_secured_token(ICONS)
        export_piece("secured", base, inlay, PLATE_T, render_back=True)
        for n in range(1, OP_COUNT + 1):
            clear_scene()
            base, inlay = build_operation_token(ICONS, n)
            export_piece(f"operation_{n}", base, inlay, PLATE_T, render_back=True)

    if "tray" in PIECES:
        for name, pockets in (("wound_tray", 1), ("wound_tray_double", 2)):
            clear_scene()
            base, inlay = build_wound_tray(pockets)
            export_piece(name, base, inlay, TRAY_T, render_back=False)

    print("Done.")


if __name__ == "__main__":
    main()
