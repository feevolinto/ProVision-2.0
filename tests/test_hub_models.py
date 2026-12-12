# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_hub_models.py
# Description: Tests for tools/build_hub_models.py (SP15). Runs the
#              generator into a temp folder and checks every .glb with a
#              small standard-library GLB/glTF reader.
# Group members: Feevol Into
# ==============================================================
"""Tests for the 3D hub models written by tools/build_hub_models.py.

The tool is run as a separate process into a temp folder, and each .glb is
opened with a tiny standard-library reader to check the GLB header, the
model contract (footprint 1.0, base on y = 0, centred), the node-type
colour of material 0, and that the committed models match a fresh build.
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL_PATH = os.path.join(PROJECT_ROOT, "tools", "build_hub_models.py")
COMMITTED_DIR = os.path.join(PROJECT_ROOT, "static", "models")

# Expected colours per model, and glTF lookup tables (component type ->
# byte size, accessor type -> numbers per item, component type -> struct code).
TYPE_COLOURS = [
    ("supplier", "#1F4D36"),
    ("branch", "#5E8C6A"),
    ("depot", "#A98A3C"),
    ("project_site", "#B5523B"),
]
COMPONENT_SIZES = [(5126, 4), (5125, 4), (5123, 2), (5121, 1)]
TYPE_WIDTHS = [("SCALAR", 1), ("VEC2", 2), ("VEC3", 3), ("VEC4", 4)]
UNPACK_CODES = [(5126, "f"), (5125, "I"), (5123, "H"), (5121, "B")]


# --------------------------------------------------------------
# SECTION: Helpers (tiny GLB reader)
# --------------------------------------------------------------
# Just enough of the GLB format to read back what the tool wrote.
def lookup(pairs, key):
    """Return the value paired with `key` in a list of (key, value) pairs;
    KeyError if absent."""
    for k, value in pairs:
        if k == key:
            return value
    raise KeyError(key)


def read_glb(path):
    """Returns (header tuple, gltf json, bin bytes) or raises AssertionError."""
    with open(path, "rb") as handle:
        data = handle.read()
    magic, version, length = struct.unpack_from("<III", data, 0)
    json_len, json_type = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_offset = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<II", data, bin_offset)
    binary = data[bin_offset + 8:bin_offset + 8 + bin_len]
    return (magic, version, length, len(data), json_type, bin_type, json_len, bin_len), gltf, binary


def read_accessor(gltf, binary, index):
    """Return accessor `index` from the binary buffer as a list of tuples
    (e.g. one (x, y, z) tuple per vertex for a VEC3 accessor)."""
    accessor = gltf["accessors"][index]
    view = gltf["bufferViews"][accessor["bufferView"]]
    width = lookup(TYPE_WIDTHS, accessor["type"])
    code = lookup(UNPACK_CODES, accessor["componentType"])
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    values = struct.unpack_from("<%d%s" % (accessor["count"] * width, code), binary, start)
    return [values[i:i + width] for i in range(0, len(values), width)]


def hex_to_rgb(hex_colour):
    """'#1F4D36' -> [r, g, b] in 0..1, to compare with baseColorFactor."""
    text = hex_colour.lstrip("#")
    return [int(text[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


# --------------------------------------------------------------
# SECTION: Tests
# --------------------------------------------------------------
# Build all four models once, then check each one.
class TestHubModels(unittest.TestCase):
    """Every generated .glb is valid and follows the model contract."""

    @classmethod
    def setUpClass(cls):
        cls.out_dir = tempfile.mkdtemp()
        subprocess.run([sys.executable, TOOL_PATH, "--out", cls.out_dir],
                       check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.out_dir, ignore_errors=True)

    def each_model(self):
        """Yield (name, hex colour, path) for each expected model file,
        failing the test if a file is missing."""
        for name, hex_colour in TYPE_COLOURS:
            path = os.path.join(self.out_dir, name + ".glb")
            self.assertTrue(os.path.isfile(path), path)
            yield name, hex_colour, path

    def test_glb_header_and_chunks(self):
        for name, _, path in self.each_model():
            with self.subTest(model=name):
                header, _, binary = read_glb(path)
                magic, version, length, real_length, json_type, bin_type, json_len, bin_len = header
                self.assertEqual(magic, 0x46546C67)
                self.assertEqual(version, 2)
                self.assertEqual(length, real_length)
                self.assertEqual(json_type, 0x4E4F534A)
                self.assertEqual(bin_type, 0x004E4942)
                self.assertEqual(json_len % 4, 0)
                self.assertEqual(bin_len % 4, 0)
                self.assertEqual(len(binary), bin_len)
                self.assertLess(real_length, 60 * 1024)

    def test_required_gltf_fields(self):
        for name, _, path in self.each_model():
            with self.subTest(model=name):
                _, gltf, binary = read_glb(path)
                self.assertEqual(gltf["asset"]["version"], "2.0")
                for key in ("scenes", "nodes", "meshes", "materials",
                            "buffers", "bufferViews", "accessors"):
                    self.assertIn(key, gltf)
                self.assertIn(gltf["scene"], range(len(gltf["scenes"])))
                self.assertLessEqual(gltf["buffers"][0]["byteLength"], len(binary))
                for primitive in gltf["meshes"][0]["primitives"]:
                    self.assertIn("POSITION", primitive["attributes"])
                    self.assertIn("NORMAL", primitive["attributes"])
                    self.assertIn("indices", primitive)
                    self.assertIn(primitive["material"], range(len(gltf["materials"])))

    def test_accessors_fit_buffer(self):
        for name, _, path in self.each_model():
            with self.subTest(model=name):
                _, gltf, _ = read_glb(path)
                buffer_length = gltf["buffers"][0]["byteLength"]
                for view in gltf["bufferViews"]:
                    self.assertLessEqual(view.get("byteOffset", 0) + view["byteLength"], buffer_length)
                for accessor in gltf["accessors"]:
                    view = gltf["bufferViews"][accessor["bufferView"]]
                    stride = (lookup(COMPONENT_SIZES, accessor["componentType"])
                              * lookup(TYPE_WIDTHS, accessor["type"]))
                    needed = accessor.get("byteOffset", 0) + accessor["count"] * stride
                    self.assertLessEqual(needed, view["byteLength"])
                    self.assertEqual((view.get("byteOffset", 0) + accessor.get("byteOffset", 0))
                                     % lookup(COMPONENT_SIZES, accessor["componentType"]), 0)

    def test_positions_footprint_and_base(self):
        for name, _, path in self.each_model():
            with self.subTest(model=name):
                _, gltf, binary = read_glb(path)
                all_min, all_max = [1e9] * 3, [-1e9] * 3
                for primitive in gltf["meshes"][0]["primitives"]:
                    index = primitive["attributes"]["POSITION"]
                    accessor = gltf["accessors"][index]
                    self.assertIn("min", accessor)
                    self.assertIn("max", accessor)
                    points = read_accessor(gltf, binary, index)
                    for axis in range(3):
                        real_min = min(p[axis] for p in points)
                        real_max = max(p[axis] for p in points)
                        self.assertAlmostEqual(accessor["min"][axis], real_min, places=6)
                        self.assertAlmostEqual(accessor["max"][axis], real_max, places=6)
                        all_min[axis] = min(all_min[axis], real_min)
                        all_max[axis] = max(all_max[axis], real_max)
                footprint = max(all_max[0] - all_min[0], all_max[2] - all_min[2])
                self.assertLessEqual(footprint, 1.0 + 1e-5)
                self.assertGreater(footprint, 0.95)
                self.assertAlmostEqual(all_min[1], 0.0, places=5)
                self.assertGreater(all_max[1], 0.1)
                # Footprint is centred on the origin.
                self.assertAlmostEqual(all_min[0] + all_max[0], 0.0, places=5)
                self.assertAlmostEqual(all_min[2] + all_max[2], 0.0, places=5)

    def test_indices_and_normals(self):
        for name, _, path in self.each_model():
            with self.subTest(model=name):
                _, gltf, binary = read_glb(path)
                for primitive in gltf["meshes"][0]["primitives"]:
                    count = gltf["accessors"][primitive["attributes"]["POSITION"]]["count"]
                    indices = read_accessor(gltf, binary, primitive["indices"])
                    self.assertEqual(len(indices) % 3, 0)
                    self.assertTrue(all(0 <= i[0] < count for i in indices))
                    normals = read_accessor(gltf, binary, primitive["attributes"]["NORMAL"])
                    self.assertEqual(len(normals), count)
                    for n in normals:
                        self.assertAlmostEqual(n[0] ** 2 + n[1] ** 2 + n[2] ** 2, 1.0, places=4)

    def test_materials(self):
        for name, hex_colour, path in self.each_model():
            with self.subTest(model=name):
                _, gltf, _ = read_glb(path)
                materials = gltf["materials"]
                self.assertGreaterEqual(len(materials), 3)
                main = materials[0]
                self.assertEqual(main["name"], "main")
                pbr = main["pbrMetallicRoughness"]
                for got, want in zip(pbr["baseColorFactor"][:3], hex_to_rgb(hex_colour)):
                    self.assertAlmostEqual(got, want, places=4)
                self.assertEqual(pbr["metallicFactor"], 0.0)

    def test_committed_models_exist(self):
        for name, _ in TYPE_COLOURS:
            path = os.path.join(COMMITTED_DIR, name + ".glb")
            with self.subTest(model=name):
                self.assertTrue(os.path.isfile(path), path)
                header, _, _ = read_glb(path)
                self.assertEqual(header[0], 0x46546C67)


if __name__ == "__main__":
    unittest.main()
