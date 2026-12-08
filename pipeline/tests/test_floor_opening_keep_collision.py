"""A floor opening with data-keep-collision (caretaker #294): a recess under a fitted insert such as a floor grate is cut
from the visible floor only; the floor collision is the same as without the opening, so no seam of the recess crosses
the walking surface (the strips of a cut collision ran through a doorway and caught the player)."""
from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CONVERTER = _load("svg_to_godot3d_294", ROOT / "generators/svg-plan-to-godot/scripts/svg_to_godot3d.py")

ROOMS = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -1 12 7">
  <rect id="a--floor" data-godot-type="floor" x="0" y="0" width="6" height="4" />
  <rect id="b--floor" data-godot-type="floor" x="6" y="0" width="4" height="4" />
  <line id="a--north" data-godot-type="wall" x1="0" y1="0" x2="10" y2="0" />
  <line id="a--south" data-godot-type="wall" x1="0" y1="4" x2="10" y2="4" />
  <line id="a--west" data-godot-type="wall" x1="0" y1="0" x2="0" y2="4" />
  <line id="ab--wall" data-godot-type="wall" x1="6" y1="0" x2="6" y2="4" />
  <line id="b--east" data-godot-type="wall" x1="10" y1="0" x2="10" y2="4" />
  <rect id="ab--door" data-godot-type="door" x="5.85" y="1.5" width="0.3" height="1" />
  <rect id="b--shaft" data-godot-type="floor-opening" x="8" y="2.5" width="1" height="1" />
{niches}</svg>
"""
NICHES = """  <rect id="a--niche-x" data-godot-type="floor-opening" data-keep-collision="true" x="1" y="1.8" width="4.5" height="0.4" />
  <rect id="a--niche-z" data-godot-type="floor-opening" data-keep-collision="true" x="3" y="0.3" width="0.4" height="1.3" />
"""


def _convert(directory: Path, name: str, svg: str) -> tuple[str, dict]:
    source = directory / f"{name}.svg"
    source.write_text(svg, encoding="utf-8")
    output = directory / name
    code = CONVERTER.main([str(source), str(output), "--scene-name", name, "--resource-dir", f"res://{name}", "--scale", "1",
                           "--wall-height", "3", "--wall-thickness", "0.3", "--no-ceilings"])
    report = (output / "conversion_report.json").read_text(encoding="utf-8")
    assert code == 0, report
    import json
    return (output / f"{name}.tscn").read_text(encoding="utf-8"), json.loads(report)


def _floor_shapes(scene: str) -> list[str]:
    return re.findall(r'\[sub_resource type="ConcavePolygonShape3D" id="ConcaveFloor_\d+"\]\ndata = PackedVector3Array\(([^)]*)\)', scene)


def _triangles(scene: str) -> list[tuple[tuple[float, float, float], ...]]:
    """All floor collision triangles of a scene, each with its corners in a fixed order, sorted."""
    found = []
    for data in _floor_shapes(scene):
        values = [float(value) for value in data.split(",")]
        points = [tuple(values[i:i + 3]) for i in range(0, len(values), 3)]
        found.extend(tuple(sorted(points[i:i + 3])) for i in range(0, len(points), 3))
    return sorted(found)


def _area(data: str) -> float:
    values = [float(value) for value in data.split(",")]
    points = [(values[i], values[i + 2]) for i in range(0, len(values), 3)]
    total = 0.0
    for i in range(0, len(points), 3):
        (ax, az), (bx, bz), (cx, cz) = points[i:i + 3]
        total += abs((bx - ax) * (cz - az) - (bz - az) * (cx - ax)) / 2
    return total


class FloorOpeningKeepCollisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = tempfile.TemporaryDirectory()
        base = Path(cls.directory.name)
        cls.plain, cls.plain_report = _convert(base, "plain", ROOMS.format(niches=""))
        cls.niched, cls.report = _convert(base, "niched", ROOMS.format(niches=NICHES))
        cls.cut, _ = _convert(base, "cut", ROOMS.format(niches=NICHES.replace(' data-keep-collision="true"', "")))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def test_collision_is_the_same_as_without_the_recess(self) -> None:
        # the same triangles; a piece of room A cut off by the recess may give its collision cells to the main piece
        self.assertEqual(_triangles(self.niched), _triangles(self.plain))

    def test_visible_floor_still_has_the_recess(self) -> None:
        self.assertEqual(self.report["counts"]["floor_openings_keep_collision"], 2)
        self.assertEqual(self.report["counts"]["floor_openings_applied"], 3)
        self.assertGreater(self.report["counts"]["floor_cells_after_normalization"], 0)
        # the visible floor of room A loses the recess area: 4.5 x 0.4 + 0.4 x 1.3 minus nothing shared
        meshes = sorted((Path(self.directory.name) / "niched").glob("floor_*a_floor*.obj"))
        self.assertTrue(meshes, "no visible floor part for room A")
        self.assertNotEqual(meshes[0].read_text(encoding="utf-8"), (Path(self.directory.name) / "plain" / meshes[0].name).read_text(encoding="utf-8"))

    def test_plan_without_the_flag_keeps_its_report_counts(self) -> None:
        # committed packages compare their conversion report counts verbatim; a plan without the flag gets no new key
        self.assertNotIn("floor_openings_keep_collision", self.plain_report["counts"])

    def test_ordinary_opening_still_cuts_the_collision(self) -> None:
        plain_area = sum(_area(data) for data in _floor_shapes(self.plain))
        self.assertAlmostEqual(plain_area, 10 * 4 - 1, places=3)  # the shaft stays a hole in the collision

    def test_without_the_flag_the_recess_cuts_the_collision(self) -> None:
        cut_area = sum(_area(data) for data in _floor_shapes(self.cut))
        self.assertAlmostEqual(cut_area, 10 * 4 - 1 - 4.5 * 0.4 - 0.4 * 1.3, places=3)
        self.assertNotEqual(_floor_shapes(self.cut), _floor_shapes(self.plain))


if __name__ == "__main__":
    unittest.main()
