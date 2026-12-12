# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tools/build_hub_models.py
# Description: Data-prep script, run BY HAND. Builds four original
#              low-poly 3D hub models (factory, warehouse, depot yard,
#              backhoe) as glTF 2.0 binary files (.glb) in static/models/
#              for the 3D map view. Standard library only; the app never
#              imports this file, it only loads the .glb files it writes.
# Group members: Feevol Into
# ==============================================================
"""Build the four low-poly 3D hub models for the 3D map (run by hand).

Layer: tools (data-prep), standard library only. Nothing imports it; the UI
only loads the .glb files it writes into static/models/.

Usage (from the project root):
    python3 tools/build_hub_models.py            -> static/models/*.glb
    python3 tools/build_hub_models.py --out DIR  -> DIR/*.glb

Key idea: each model is a pile of simple convex solids (boxes, prisms,
cylinders). Every face is split into triangles, grouped by material, and
written in the binary glTF (GLB) format: a JSON description plus one binary
block of vertex positions, normals and indices.

Model contract (the UI relies on this):
  - glTF Y-up. Built in metres, then scaled uniformly so the footprint
    (largest of the X and Z extents) is exactly 1.0.
  - Origin at the centre of the base: x and z centred on 0, lowest y = 0.
  - The front of every model faces +Z.
  - Material 0 is named "main" and its baseColorFactor is the node-type
    colour (hex / 255, as written in the brief). Other materials are
    neutral accents (roof, dark, glass).
  - Flat shading: every triangle has its own three vertices, so each
    face gets one crisp normal.
"""

import json
import math
import os
import struct
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT_DIR = os.path.join(PROJECT_ROOT, "static", "models")

# --------------------------------------------------------------
# SECTION: Colours and materials
# --------------------------------------------------------------
# One colour per node type (the same hex values the map uses) plus three
# neutral accent colours, turned into glTF material entries.
TYPE_COLOURS = [
    ("supplier", "#1F4D36"),
    ("branch", "#5E8C6A"),
    ("depot", "#A98A3C"),
    ("project_site", "#B5523B"),
]
ROOF_HEX = "#D6DDD2"
DARK_HEX = "#2B3A30"
GLASS_HEX = "#9FB7C8"


def hex_to_rgba(hex_colour):
    """'#1F4D36' -> [r, g, b, 1.0] in 0..1. Kept as hex/255 so the UI colour
    and the model colour are the same numbers."""
    text = hex_colour.lstrip("#")
    return [int(text[i:i + 2], 16) / 255.0 for i in (0, 2, 4)] + [1.0]


def material(name, hex_colour, roughness=0.8):
    """Return one glTF material dict: a non-metal with the given colour.

    Args:
        name: material name ("main", "roof", ...); hex_colour: '#RRGGBB';
        roughness: 0 = shiny, 1 = matte.
    """
    return {
        "name": name,
        "pbrMetallicRoughness": {
            "baseColorFactor": hex_to_rgba(hex_colour),
            "metallicFactor": 0.0,
            "roughnessFactor": roughness,
        },
    }


# --------------------------------------------------------------
# SECTION: Small vector helpers
# --------------------------------------------------------------
# 3D vector maths on (x, y, z) tuples, used to find face normals.
def sub(a, b):
    """Return a - b, component by component."""
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    """Return the cross product a x b (a vector perpendicular to both)."""
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    """Return the dot product a . b (positive when they point the same way)."""
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def normalise(v):
    """Return v scaled to length 1; a zero vector becomes straight up (0, 1, 0)."""
    length = math.sqrt(dot(v, v))
    if length < 1e-12:
        return (0.0, 1.0, 0.0)
    return (v[0] / length, v[1] / length, v[2] / length)


def average(points):
    """Return the centre (mean) of a list of 3D points."""
    n = float(len(points))
    return (sum(p[0] for p in points) / n,
            sum(p[1] for p in points) / n,
            sum(p[2] for p in points) / n)


# --------------------------------------------------------------
# SECTION: Shape helpers (each returns a convex solid = list of faces)
# --------------------------------------------------------------
# A face is a list of 3+ corner points (a flat convex polygon). We do not
# have to list the corners in any special order direction: Mesh.add_solid
# turns every face so it points away from the solid's centre.

def box(cx, cy, cz, sx, sy, sz):
    """Axis-aligned box. (cx, cz) is the centre of its footprint, cy the
    height of its BOTTOM, (sx, sy, sz) its size."""
    x0, x1 = cx - sx / 2.0, cx + sx / 2.0
    z0, z1 = cz - sz / 2.0, cz + sz / 2.0
    y0, y1 = cy, cy + sy
    return [
        [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],  # bottom
        [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],  # top
        [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],  # front +Z
        [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],  # back -Z
        [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)],  # right +X
        [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],  # left -X
    ]


def prism_from_ends(end_a, end_b):
    """Joins two copies of the same convex outline (same corner order) into
    a closed prism: the two end caps plus one side quad per outline edge."""
    faces = [list(end_a), list(end_b)]
    count = len(end_a)
    for i in range(count):
        j = (i + 1) % count
        faces.append([end_a[i], end_a[j], end_b[j], end_b[i]])
    return faces


def prism_z(profile_xy, z0, z1):
    """Extrudes a convex outline drawn in the X-Y plane from z0 to z1.
    Used for gable roofs whose ridge runs front to back."""
    return prism_from_ends([(x, y, z0) for x, y in profile_xy],
                           [(x, y, z1) for x, y in profile_xy])


def prism_x(profile_zy, x0, x1):
    """Extrudes a convex outline drawn in the Z-Y plane from x0 to x1.
    Used for side-view shapes: sawtooth teeth, awnings, buckets."""
    return prism_from_ends([(x0, y, z) for z, y in profile_zy],
                           [(x1, y, z) for z, y in profile_zy])


def circle_points(radius, segments, start_angle=0.0):
    """Return `segments` evenly spaced (a, b) points on a circle of `radius`
    around (0, 0), starting at `start_angle` radians."""
    return [(radius * math.cos(start_angle + 2.0 * math.pi * i / segments),
             radius * math.sin(start_angle + 2.0 * math.pi * i / segments))
            for i in range(segments)]


def cylinder_y(cx, cy, cz, radius, height, segments=16, top_radius=None):
    """Upright cylinder (or cone frustum if top_radius differs) standing on
    y = cy. Silos, chimney, silo roofs."""
    if top_radius is None:
        top_radius = radius
    bottom = [(cx + a, cy, cz + b) for a, b in circle_points(radius, segments)]
    top = [(cx + a, cy + height, cz + b) for a, b in circle_points(top_radius, segments)]
    return prism_from_ends(bottom, top)


def cylinder_x(cx, cy, cz, radius, width, segments=12):
    """Cylinder lying on its side, axis along X, centred at (cx, cy, cz).
    Used for the backhoe wheels."""
    ring = circle_points(radius, segments, start_angle=math.pi / segments)
    left = [(cx - width / 2.0, cy + b, cz + a) for a, b in ring]
    right = [(cx + width / 2.0, cy + b, cz + a) for a, b in ring]
    return prism_from_ends(left, right)


def beam_yz(start_zy, end_zy, cx, width, thickness):
    """A straight bar of square-ish cross-section from one (z, y) point to
    another, centred on x = cx. Used for the tilted boom, arm and loader
    arms. Built as a 4-sided prism so it needs no rotation matrix."""
    dz = end_zy[0] - start_zy[0]
    dy = end_zy[1] - start_zy[1]
    length = math.sqrt(dz * dz + dy * dy)
    # Unit vector across the bar inside the Z-Y plane (perpendicular).
    pz, py = -dy / length * thickness / 2.0, dz / length * thickness / 2.0
    outline = [
        (start_zy[0] + pz, start_zy[1] + py),
        (end_zy[0] + pz, end_zy[1] + py),
        (end_zy[0] - pz, end_zy[1] - py),
        (start_zy[0] - pz, start_zy[1] - py),
    ]
    return prism_x(outline, cx - width / 2.0, cx + width / 2.0)


# --------------------------------------------------------------
# SECTION: Mesh builder (one triangle list per material)
# --------------------------------------------------------------
# Collects the triangles of a model, keeps each face pointing outward, and
# rescales the finished model to the 1.0 footprint of the contract.
class Mesh:
    """A model under construction: its materials and, per material, a list
    of (a, b, c, normal) triangles."""

    def __init__(self, materials):
        """Args:
            materials: list of glTF material dicts; index = material number.
        """
        self.materials = materials
        # triangles[m] holds (a, b, c, normal) tuples for material m.
        self.triangles = [[] for _ in materials]

    def add_solid(self, faces, material_index):
        """Adds a convex solid. Each face is turned to face outward (away
        from the solid's centre) so its normal and winding are correct,
        then split into a triangle fan."""
        centre = average([p for face in faces for p in face])
        for face in faces:
            face = remove_repeated_corners(face)
            if len(face) < 3:
                continue
            normal = face_normal(face)
            if dot(normal, sub(average(face), centre)) < 0:
                face = list(reversed(face))
                normal = (-normal[0], -normal[1], -normal[2])
            for i in range(1, len(face) - 1):
                self.triangles[material_index].append(
                    (face[0], face[i], face[i + 1], normal))

    def all_points(self):
        """Return every triangle corner of every material as one flat list."""
        return [p for tris in self.triangles for t in tris for p in t[:3]]

    def normalise_footprint(self):
        """Scales and moves every point so the footprint's largest side is
        1.0, the footprint is centred on x = z = 0 and the base sits on
        y = 0. Uniform scaling keeps the normals valid."""
        points = self.all_points()
        min_x, max_x = min(p[0] for p in points), max(p[0] for p in points)
        min_y = min(p[1] for p in points)
        min_z, max_z = min(p[2] for p in points), max(p[2] for p in points)
        scale = 1.0 / max(max_x - min_x, max_z - min_z)
        mid_x, mid_z = (min_x + max_x) / 2.0, (min_z + max_z) / 2.0

        def move(p):
            """Shift point p to the centred base, then scale it."""
            return ((p[0] - mid_x) * scale, (p[1] - min_y) * scale, (p[2] - mid_z) * scale)

        self.triangles = [[(move(a), move(b), move(c), n) for a, b, c, n in tris]
                          for tris in self.triangles]


def remove_repeated_corners(face):
    """Drops corners that sit on top of the previous one (e.g. a cone tip)."""
    kept = []
    for p in face:
        if not kept or dot(sub(p, kept[-1]), sub(p, kept[-1])) > 1e-12:
            kept.append(p)
    if len(kept) > 1 and dot(sub(kept[0], kept[-1]), sub(kept[0], kept[-1])) <= 1e-12:
        kept.pop()
    return kept


def face_normal(face):
    """Newell's method: a stable normal for any flat polygon."""
    nx = ny = nz = 0.0
    for i in range(len(face)):
        a, b = face[i], face[(i + 1) % len(face)]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return normalise((nx, ny, nz))


# --------------------------------------------------------------
# SECTION: The four models (built in metres, front = +Z)
# --------------------------------------------------------------
# One builder per node type. MAIN, ROOF, DARK, GLASS are material indices
# into standard_materials().
MAIN, ROOF, DARK, GLASS = 0, 1, 2, 3


def standard_materials(type_hex):
    """Return the four materials every model uses: main (node-type colour),
    roof, dark and glass."""
    return [material("main", type_hex), material("roof", ROOF_HEX),
            material("dark", DARK_HEX), material("glass", GLASS_HEX, roughness=0.3)]


def build_supplier(type_hex):
    """Factory: main hall with a sawtooth roof, chimney, office block and
    a few stacked material pallets."""
    mesh = Mesh(standard_materials(type_hex))
    wall_h = 5.0
    mesh.add_solid(box(0.0, 0.0, 0.0, 10.0, wall_h, 8.0), MAIN)
    # Sawtooth roof: 3 teeth. Each tooth's steep glazed face looks to -Z
    # (north light); the long slope runs down toward the front.
    tooth = 8.0 / 3.0
    for i in range(3):
        z_back = -4.0 + i * tooth
        mesh.add_solid(prism_x([(z_back, wall_h), (z_back + tooth, wall_h),
                                (z_back, wall_h + 1.6)], -5.0, 5.0), ROOF)
        mesh.add_solid(box(0.0, wall_h + 0.15, z_back - 0.04, 9.0, 1.2, 0.08), GLASS)
    # Big front door and a window strip on the hall.
    mesh.add_solid(box(-2.0, 0.0, 4.03, 3.0, 3.2, 0.06), DARK)
    mesh.add_solid(box(2.2, 3.4, 4.03, 4.0, 0.8, 0.06), GLASS)
    # Chimney / stack at the back-left corner with a dark rim.
    mesh.add_solid(cylinder_y(-3.8, 0.0, -2.8, 0.55, 10.5, segments=12), ROOF)
    mesh.add_solid(cylinder_y(-3.8, 10.5, -2.8, 0.65, 0.5, segments=12), DARK)
    # Office block on the right, flat roof, glass band at the front.
    mesh.add_solid(box(7.0, 0.0, 1.5, 4.0, 3.6, 5.0), MAIN)
    mesh.add_solid(box(7.0, 3.6, 1.5, 4.3, 0.3, 5.3), ROOF)
    mesh.add_solid(box(7.0, 1.6, 4.03, 3.2, 1.2, 0.06), GLASS)
    # Stacked pallets in the front yard: dark pallet + light load.
    for px, pz, layers in [(-4.0, 6.0, 2), (-2.4, 6.0, 1), (-4.0, 7.4, 1)]:
        for level in range(layers):
            base_y = level * 1.1
            mesh.add_solid(box(px, base_y, pz, 1.2, 0.2, 1.2), DARK)
            mesh.add_solid(box(px, base_y + 0.2, pz, 1.1, 0.9, 1.1), ROOF)
    return mesh


def build_branch(type_hex):
    """Warehouse / hardware store: gable-roof building, roll-up door,
    awning and a sign board on the front gable."""
    mesh = Mesh(standard_materials(type_hex))
    wall_h, half_w, half_d = 4.0, 4.0, 5.0
    mesh.add_solid(box(0.0, 0.0, 0.0, 2 * half_w, wall_h, 2 * half_d), MAIN)
    # Gable roof, ridge running front to back, with a small overhang.
    mesh.add_solid(prism_z([(-half_w - 0.4, wall_h - 0.2), (half_w + 0.4, wall_h - 0.2),
                            (0.0, wall_h + 2.0)], -half_d - 0.3, half_d + 0.3), ROOF)
    # Roll-up door with a few slat lines.
    mesh.add_solid(box(0.0, 0.0, half_d + 0.03, 3.6, 3.0, 0.06), DARK)
    for i in range(1, 4):
        mesh.add_solid(box(0.0, i * 0.75, half_d + 0.07, 3.4, 0.06, 0.04), ROOF)
    # Shop windows on both sides of the door.
    for wx in (-2.9, 2.9):
        mesh.add_solid(box(wx, 1.0, half_d + 0.03, 1.5, 1.5, 0.06), GLASS)
    # Sloped awning over the front.
    mesh.add_solid(prism_x([(half_d, 3.55), (half_d + 1.3, 3.1),
                            (half_d + 1.3, 2.95), (half_d, 3.4)],
                           -half_w + 0.2, half_w - 0.2), DARK)
    # Sign board in the front gable, with a coloured stripe.
    mesh.add_solid(box(0.0, wall_h - 0.1, half_d + 0.36, 3.8, 1.3, 0.12), ROOF)
    mesh.add_solid(box(0.0, wall_h + 0.3, half_d + 0.44, 3.2, 0.5, 0.04), MAIN)
    return mesh


def build_depot(type_hex):
    """Depot yard: three storage silos with cone roofs and a low shed on a
    paved slab."""
    mesh = Mesh(standard_materials(type_hex))
    mesh.add_solid(box(0.0, 0.0, 0.0, 12.0, 0.2, 10.0), DARK)
    for sx, sz in [(-3.6, -2.2), (-0.4, -2.2), (-2.0, 1.0)]:
        mesh.add_solid(cylinder_y(sx, 0.2, sz, 1.4, 6.0, segments=16), MAIN)
        mesh.add_solid(cylinder_y(sx, 6.2, sz, 1.5, 1.2, segments=16, top_radius=0.12), ROOF)
        mesh.add_solid(cylinder_y(sx, 2.0, sz, 1.43, 0.25, segments=16), DARK)  # band
    # Low shed on the right with a gable roof and an open dark front.
    mesh.add_solid(box(3.5, 0.2, 0.5, 4.0, 2.6, 6.0), MAIN)
    mesh.add_solid(prism_z([(1.2, 2.7), (5.8, 2.7), (3.5, 3.8)], -2.8, 3.8), ROOF)
    mesh.add_solid(box(3.5, 0.2, 3.53, 3.0, 2.0, 0.06), DARK)
    return mesh


def build_project_site(type_hex):
    """Backhoe loader: chassis, cab with windows, four wheels, front loader
    bucket (+Z) and rear boom, arm and digging bucket (-Z)."""
    mesh = Mesh(standard_materials(type_hex))
    # Chassis and engine hood (front), body colour.
    mesh.add_solid(box(0.0, 0.7, 0.0, 2.0, 0.8, 4.4), MAIN)
    mesh.add_solid(prism_x([(0.2, 1.5), (2.1, 1.5), (2.1, 2.1), (0.2, 2.3)], -0.7, 0.7), MAIN)
    # Cab: dark frame with glass on all four sides, light roof.
    mesh.add_solid(box(0.0, 1.5, -0.9, 1.8, 1.6, 1.8), DARK)
    mesh.add_solid(box(0.0, 1.75, 0.02, 1.5, 1.2, 0.06), GLASS)   # front
    mesh.add_solid(box(0.0, 1.75, -1.82, 1.5, 1.2, 0.06), GLASS)  # back
    for gx in (-0.92, 0.92):
        mesh.add_solid(box(gx, 1.75, -0.9, 0.06, 1.2, 1.5), GLASS)  # sides
    mesh.add_solid(box(0.0, 3.1, -0.9, 2.0, 0.15, 2.0), ROOF)
    # Wheels: big at the back, small at the front.
    for wx in (-1.25, 1.25):
        mesh.add_solid(cylinder_x(wx, 0.75, -1.2, 0.75, 0.55, segments=12), DARK)
        mesh.add_solid(cylinder_x(wx, 0.5, 1.5, 0.5, 0.45, segments=12), DARK)
    # Front loader: two arms from the cab sides down to a wide bucket.
    for ax in (-0.95, 0.95):
        mesh.add_solid(beam_yz((-0.2, 1.8), (2.8, 0.7), ax, 0.15, 0.25), MAIN)
    mesh.add_solid(prism_x([(2.7, 0.05), (3.5, 0.05), (2.85, 1.1), (2.6, 1.1)], -1.3, 1.3), DARK)
    # Rear stabiliser legs.
    for lx in (-1.0, 1.0):
        mesh.add_solid(beam_yz((-2.1, 0.9), (-2.4, 0.0), lx * 1.1, 0.2, 0.2), DARK)
    # Rear boom (up and back), arm (down) and digging bucket.
    mesh.add_solid(beam_yz((-2.2, 1.2), (-3.4, 3.4), 0.0, 0.3, 0.35), MAIN)
    mesh.add_solid(beam_yz((-3.4, 3.4), (-4.1, 1.0), 0.0, 0.26, 0.3), MAIN)
    mesh.add_solid(prism_x([(-4.25, 1.1), (-3.75, 0.9), (-3.85, 0.2), (-4.35, 0.45)], -0.35, 0.35), DARK)
    return mesh


BUILDERS = [
    ("supplier", build_supplier),
    ("branch", build_branch),
    ("depot", build_depot),
    ("project_site", build_project_site),
]


# --------------------------------------------------------------
# SECTION: glTF / GLB writer
# --------------------------------------------------------------
# Turns a Mesh into glTF JSON plus a binary buffer, then packs both into
# one .glb file. The constants are fixed numbers from the glTF 2.0 spec.
GLB_MAGIC = 0x46546C67      # "glTF"
CHUNK_JSON = 0x4E4F534A     # "JSON"
CHUNK_BIN = 0x004E4942      # "BIN\0"
FLOAT, UNSIGNED_SHORT = 5126, 5123
ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963
TRIANGLES = 4


def pad_to_4(data, pad_byte=b"\x00"):
    """Return `data` padded with `pad_byte` to a multiple of 4 bytes, as the
    GLB format requires for every chunk and buffer view."""
    return data + pad_byte * ((4 - len(data) % 4) % 4)


def float32(value):
    """Rounds to what a float32 can hold, so min/max match the stored data."""
    return struct.unpack("<f", struct.pack("<f", value))[0]


def mesh_to_gltf(mesh, name):
    """Returns (gltf json dict, binary buffer bytes). One primitive per
    material; each has POSITION, NORMAL and uint16 indices."""
    binary = b""
    buffer_views, accessors, primitives = [], [], []

    def add_view(data, target, kind, count, accessor_type, min_max=None):
        """Append `data` to the binary buffer, describe it with a buffer view
        and an accessor, and return the accessor's index."""
        nonlocal binary
        offset = len(binary)
        binary = pad_to_4(binary + data)
        buffer_views.append({"buffer": 0, "byteOffset": offset,
                             "byteLength": len(data), "target": target})
        accessor = {"bufferView": len(buffer_views) - 1, "componentType": kind,
                    "count": count, "type": accessor_type}
        if min_max:
            accessor["min"], accessor["max"] = min_max
        accessors.append(accessor)
        return len(accessors) - 1

    for material_index, tris in enumerate(mesh.triangles):
        if not tris:
            continue
        positions, normals = [], []
        for a, b, c, n in tris:
            for p in (a, b, c):
                positions.append(tuple(float32(v) for v in p))
                normals.append(n)
        count = len(positions)
        if count > 65535:
            raise ValueError("too many vertices for uint16 indices")
        pos_min = [min(p[i] for p in positions) for i in range(3)]
        pos_max = [max(p[i] for p in positions) for i in range(3)]
        pos_bytes = b"".join(struct.pack("<3f", *p) for p in positions)
        nrm_bytes = b"".join(struct.pack("<3f", *n) for n in normals)
        idx_bytes = struct.pack("<%dH" % count, *range(count))
        pos_acc = add_view(pos_bytes, ARRAY_BUFFER, FLOAT, count, "VEC3", (pos_min, pos_max))
        nrm_acc = add_view(nrm_bytes, ARRAY_BUFFER, FLOAT, count, "VEC3")
        idx_acc = add_view(idx_bytes, ELEMENT_ARRAY_BUFFER, UNSIGNED_SHORT, count, "SCALAR")
        primitives.append({"attributes": {"POSITION": pos_acc, "NORMAL": nrm_acc},
                           "indices": idx_acc, "material": material_index,
                           "mode": TRIANGLES})

    gltf = {
        "asset": {"version": "2.0", "generator": "ProVision build_hub_models.py"},
        "scene": 0,
        "scenes": [{"name": name, "nodes": [0]}],
        "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": primitives}],
        "materials": mesh.materials,
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    return gltf, binary


def glb_bytes(gltf, binary):
    """Packs JSON + BIN into one GLB: 12-byte header, then two chunks."""
    json_chunk = pad_to_4(json.dumps(gltf, separators=(",", ":")).encode("utf-8"), b" ")
    bin_chunk = pad_to_4(binary)
    total = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    return (struct.pack("<III", GLB_MAGIC, 2, total)
            + struct.pack("<II", len(json_chunk), CHUNK_JSON) + json_chunk
            + struct.pack("<II", len(bin_chunk), CHUNK_BIN) + bin_chunk)


# --------------------------------------------------------------
# SECTION: Main
# --------------------------------------------------------------
# Build, rescale and write every model, then print a size report.
def build_all(out_dir):
    """Writes every model into out_dir. Returns [(file name, bytes, triangles)]."""
    os.makedirs(out_dir, exist_ok=True)
    colours = {name: hex_colour for name, hex_colour in TYPE_COLOURS}
    report = []
    for name, builder in BUILDERS:
        mesh = builder(colours[name])
        mesh.normalise_footprint()
        gltf, binary = mesh_to_gltf(mesh, name)
        data = glb_bytes(gltf, binary)
        file_name = name + ".glb"
        with open(os.path.join(out_dir, file_name), "wb") as handle:
            handle.write(data)
        report.append((file_name, len(data), sum(len(t) for t in mesh.triangles)))
    return report


def main(argv):
    """Write the models (to --out DIR if given) and print one line per file.

    Args:
        argv: command-line arguments without the script name.
    """
    out_dir = DEFAULT_OUT_DIR
    if len(argv) >= 2 and argv[0] == "--out":
        out_dir = argv[1]
    for file_name, size, triangles in build_all(out_dir):
        print("%-18s %7d bytes %5d triangles" % (file_name, size, triangles))


if __name__ == "__main__":
    main(sys.argv[1:])
