"""Stair finishes by class (caretaker #362): steps, railings and shaft of a generated stair take its class's materials."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("room_finishes_362", ROOT / "room_finishes.py")
assert SPEC and SPEC.loader
FINISHES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FINISHES)

BASE = "res://gen/u/u_x/Generated/Stairs/x_stair"
SCENE = f"""[gd_scene load_steps=4 format=3]

[ext_resource type="Material" path="{BASE}/stair_material.tres" id="1_stairs"]
[ext_resource type="Material" path="{BASE}/railing_material.tres" id="2_railings"]
[ext_resource type="Material" path="{BASE}/shaft_material.tres" id="3_shaft"]

[node name="x_stair" type="Node3D"]
"""
REGISTRY = {
    "classes": {
        "utility": {"priority": 1, "materials": {"wall": "res://m/wall.tres", "floor": "res://m/floor.tres",
                                                 "ceiling": "res://m/ceiling.tres", "stair": "res://m/stair.tres",
                                                 "railing": "res://m/railing.tres"}},
        "plain": {"priority": 2, "materials": {"wall": "res://m/wall.tres", "floor": "res://m/floor.tres",
                                               "ceiling": "res://m/ceiling.tres"}},
    },
    "stairs": {"x_stair": "utility"},
}


class StairFinishTests(unittest.TestCase):
    def test_classed_stair_takes_the_class_materials(self) -> None:
        text = FINISHES.render_stair(SCENE, BASE, "utility", REGISTRY)
        self.assertIn('path="res://m/stair.tres" id="1_stairs"', text)
        self.assertIn('path="res://m/railing.tres" id="2_railings"', text)
        self.assertIn('path="res://m/wall.tres" id="3_shaft"', text)

    def test_unclassed_stair_gets_the_package_materials_back(self) -> None:
        classed = FINISHES.render_stair(SCENE, BASE, "utility", REGISTRY)
        self.assertEqual(FINISHES.render_stair(classed, BASE, None, REGISTRY), SCENE)

    def test_class_without_stair_material_is_refused(self) -> None:
        with self.assertRaises(FINISHES.FinishError):
            FINISHES.render_stair(SCENE, BASE, "plain", REGISTRY)

    def test_apply_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            scene = Path(folder) / "x_stair.tscn"
            scene.write_text(SCENE, encoding="utf-8")
            self.assertTrue(FINISHES.apply_stair(scene, BASE, "x_stair", REGISTRY)[1])
            self.assertFalse(FINISHES.apply_stair(scene, BASE, "x_stair", REGISTRY)[1])

    def test_registry_names_a_class_without_stair_materials(self) -> None:
        registry = dict(REGISTRY, stairs={"x_stair": "plain"})
        errors = FINISHES.validate_registry(registry, Path("/nonexistent"))
        self.assertTrue(any("stairs/x_stair" in error and "stair material" in error for error in errors))

    def test_stair_scene_paths_follow_the_scene_name(self) -> None:
        sector = {"output_resource_dir": "res://gen/u/u_x",
                  "vertical_generators": [{"generator_id": "x_stair", "args": ["--scene-name", "x_scene"]}]}
        [(generator_id, scene, resource_dir)] = FINISHES.stair_scenes(sector, Path("/pkg"))
        self.assertEqual((generator_id, scene, resource_dir),
                         ("x_stair", Path("/pkg/Generated/Stairs/x_stair/x_scene.tscn"), BASE))


if __name__ == "__main__":
    unittest.main()
