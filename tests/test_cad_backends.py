"""The two geometry backends agree: the same construction gives the same volume, extent and colors.

Boxy shapes agree to rounding; round ones differ by design (``fn=`` facets against exact
circles), within the tolerance given with each case.
"""

import math
import warnings
from collections.abc import Callable
from types import ModuleType

import numpy as np
import pytest

pytest.importorskip("build123d")

from cadder.cad import _occt, _pythonscad

BACKENDS = {"pythonscad": _pythonscad, "occt": _occt}
Build = Callable[[ModuleType], object]


def stats(solid) -> tuple[float, np.ndarray, np.ndarray]:
    """Volume and bounding box of a 3D solid, from its mesh (the same measure for both backends)."""
    points, faces = solid.mesh()
    pts = np.asarray(points, dtype=float)
    volume = 0.0
    for face in faces:  # PythonSCAD's faces may be polygons
        for i in range(1, len(face) - 1):
            a, b, c = pts[face[0]], pts[face[i]], pts[face[i + 1]]
            volume += float(np.dot(a, np.cross(b, c))) / 6
    return volume, pts.min(axis=0), pts.max(axis=0)


def outline_area(sketch) -> tuple[float, np.ndarray, np.ndarray]:
    """Net area (holes negative) and bounding box of a 2D sketch."""
    outlines = sketch.mesh()
    area = sum((a[0] * b[1] - b[0] * a[1]) / 2 for o in outlines for a, b in zip(o, o[1:] + o[:1], strict=True))
    pts = np.asarray([p for o in outlines for p in o])
    return area, pts.min(axis=0), pts.max(axis=0)


def both(build: Build) -> tuple[object, object]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)  # fn= is ignored by the occt backend
        return build(_pythonscad), build(_occt)


# case name: (construction, relative tolerance of the volume)
SOLIDS: dict[str, tuple[Build, float]] = {
    "cube": (lambda m: m.cube([3, 4, 5]), 1e-9),
    "cube centered": (lambda m: m.cube([3, 4, 5], center=True), 1e-9),
    "cylinder": (lambda m: m.cylinder(d=10, h=7, fn=128), 2e-3),
    "cylinder centered": (lambda m: m.cylinder(d=10, h=7, center=True, fn=128), 2e-3),
    "cone": (lambda m: m.cylinder(d1=10, d2=4, h=7, fn=128), 2e-3),
    "sphere": (lambda m: m.sphere(r=5, fn=64), 2e-2),
    "translate": (lambda m: m.cube([1, 2, 3]).translate([5, -6, 7]), 1e-9),
    "rotate x then y then z": (lambda m: m.cube([1, 2, 3]).rotate([30, 40, 50]), 1e-6),
    "rotate 90 about x": (lambda m: m.cylinder(d=2, h=10, fn=64).rotate([90, 0, 0]), 1e-2),
    "mirror": (lambda m: m.cube([1, 2, 3]).translate([5, 0, 0]).mirror([1, 0, 0]), 1e-9),
    "mirror oblique": (lambda m: m.cube([1, 2, 3]).translate([5, 0, 0]).mirror([1, 1, 0]), 1e-9),
    "union": (lambda m: m.cube([4, 4, 4]) | m.cube([4, 4, 4]).translate([2, 2, 2]), 1e-9),
    "difference": (lambda m: m.cube([10, 10, 10]) - m.cube([2, 2, 20]).translate([4, 4, -5]), 1e-9),
    "difference of a list": (
        lambda m: m.cube([20, 20, 5]) - [m.cylinder(d=3, h=9, fn=96).translate([3 + 4 * i, 10, -2]) for i in range(4)],
        4e-3,
    ),
    "intersection": (lambda m: m.cube([4, 4, 4]) & m.cube([4, 4, 4]).translate([2, 2, 2]), 1e-9),
    "extrude square": (lambda m: m.linear_extrude(m.square([3, 4]), height=5), 1e-9),
    "extrude centered": (lambda m: m.linear_extrude(m.square([3, 4]), height=5, center=True), 1e-9),
    "extrude polygon": (lambda m: m.linear_extrude(m.polygon([[0, 0], [4, 0], [0, 3]]), height=2), 1e-9),
    "extrude a list": (
        lambda m: m.linear_extrude([m.square(2), m.square(2).translate([5, 0])], height=3),
        1e-9,
    ),
    "extrude an annulus": (
        lambda m: m.linear_extrude(m.circle(d=10, fn=128) - m.circle(d=4, fn=128), height=2),
        2e-3,
    ),
    "hull of 2D": (
        lambda m: m.linear_extrude(m.hull(m.circle(d=4, fn=128), m.square(2).translate([8, 0])), height=1),
        2e-3,
    ),
    "hull of boxes": (
        lambda m: m.hull(m.cube([4, 6, 1]), m.cube([6, 4, 1]).translate([-1, 1, 0])),
        1e-9,
    ),
    "rotate_extrude": (lambda m: m.rotate_extrude(m.square([2, 3]).translate([5, 0]), fn=256), 2e-3),
    "rotate_extrude a quarter turn": (
        lambda m: m.rotate_extrude(m.square([2, 3]).translate([5, 0]), angle=90, fn=256),
        2e-3,
    ),
    "rotate_extrude clockwise": (
        lambda m: m.rotate_extrude(m.square([2, 3]).translate([5, 0]), angle=-90, fn=256),
        2e-3,
    ),
    "rotate_extrude left of the axis": (
        lambda m: m.rotate_extrude(m.square([2, 3]).translate([-7, 0]), angle=90, fn=256),
        2e-3,
    ),
    "rotate_extrude up to the axis": (lambda m: m.rotate_extrude(m.square([2, 3]), fn=256), 2e-3),
    "rotate_extrude below y=0": (lambda m: m.rotate_extrude(m.square([1, 1]).translate([3, -4]), fn=256), 2e-3),
    "rotate_extrude a list": (
        lambda m: m.rotate_extrude([m.square(2).translate([5, 0]), m.square(1).translate([10, 0])], angle=90, fn=256),
        2e-3,
    ),
    "rotate_extrude a cove": (  # a square less a circle: a fillet round a boss
        lambda m: m.rotate_extrude(
            m.square([4.01, 4]).translate([5.99, 0]) - m.circle(r=4, fn=256).translate([10, 4]), fn=256
        ),
        1e-2,
    ),
    "chamfered offset": (
        lambda m: m.linear_extrude(m.square([36.3, 36.3], center=True).offset(delta=3, chamfer=True), height=10),
        1e-9,
    ),
    "teardrop": (
        lambda m: m.linear_extrude(m.circle(d=6, fn=128) | m.square([3, 3]).rotate([0, 0, 45]), height=4),
        3e-3,
    ),
    "align": (
        lambda m: m.cube([1, 2, 3]).align(
            [[0, -1, 0, 5], [1, 0, 0, 6], [0, 0, 1, 7], [0, 0, 0, 1]],
        ),
        1e-9,
    ),
    "align with a mirror": (
        lambda m: (
            m.cube([1, 2, 3])
            .translate([1, 1, 1])
            .align(
                [[-1, 0, 0, 5], [0, 1, 0, 6], [0, 0, 1, 7], [0, 0, 0, 1]],
            )
        ),
        1e-9,
    ),
}


@pytest.mark.parametrize("name", SOLIDS)
def test_solids_have_the_same_volume_and_extent(name: str) -> None:
    build, tolerance = SOLIDS[name]
    reference, other = both(build)
    volume_a, low_a, high_a = stats(reference)
    volume_b, low_b, high_b = stats(other)
    assert volume_b == pytest.approx(volume_a, rel=tolerance)
    assert volume_b > 0
    assert low_b == pytest.approx(low_a, abs=max(1e-6, 2e-2 * float(np.ptp([low_a, high_a])) * (tolerance > 1e-6)))
    assert high_b == pytest.approx(high_a, abs=max(1e-6, 2e-2 * float(np.ptp([low_a, high_a])) * (tolerance > 1e-6)))


SKETCHES: dict[str, tuple[Build, float]] = {
    "square": (lambda m: m.square([3, 4]), 1e-9),
    "centered square": (lambda m: m.square([3, 4], center=True), 1e-9),
    "circle": (lambda m: m.circle(d=10, fn=256), 1e-3),
    "polygon": (lambda m: m.polygon([[0, 0], [4, 0], [0, 3]]), 1e-9),
    "union": (lambda m: m.square(4) | m.square(4).translate([2, 2]), 1e-9),
    "difference": (lambda m: m.square(10) - m.circle(d=4, fn=256).translate([5, 5]), 1e-3),
    "rotated": (lambda m: m.square([3, 4]).rotate([0, 0, 30]), 1e-9),
}


@pytest.mark.parametrize("name", SKETCHES)
def test_sketches_have_the_same_area_and_extent(name: str) -> None:
    build, tolerance = SKETCHES[name]
    reference, other = both(build)
    area_a, low_a, high_a = outline_area(reference)
    area_b, low_b, high_b = outline_area(other)
    assert area_b == pytest.approx(area_a, rel=tolerance)
    assert area_b > 0
    assert low_b == pytest.approx(low_a, abs=1e-2)
    assert high_b == pytest.approx(high_a, abs=1e-2)


def palette_of(solid) -> dict[tuple[float, ...], int]:
    """How many triangles each color has (rounded), uncolored ones under the key ``()``."""
    _, _faces, palette, face_colors = solid.mesh(color=True, triangulate=True)
    counts: dict[tuple[float, ...], int] = {}
    for index in face_colors:
        key = tuple(round(c, 2) for c in palette[index])
        counts[key] = counts.get(key, 0) + 1
    return counts


def test_colors_follow_the_faces_through_booleans() -> None:
    def build(m: ModuleType) -> object:
        body = m.cube([20, 20, 10]).color("Red") - m.cylinder(d=6, h=30, center=True, fn=64).translate(
            [10, 10, 5]
        ).color("Blue")
        return body | m.cube([4, 4, 4]).translate([30, 0, 0])

    reference, other = both(build)
    for solid in (reference, other):
        colors = set(palette_of(solid))
        assert colors == {(1.0, 0.0, 0.0, 1.0), (0.0, 0.0, 1.0, 1.0), (0.98, 0.84, 0.17, 1.0)}


def test_recoloring_replaces_every_color() -> None:
    reference, other = both(
        lambda m: (m.cube([1, 1, 1]).color("Red") | m.cube([1, 1, 1]).translate([1, 0, 0])).color("#2a2a2a")
    )
    for solid in (reference, other):
        assert set(palette_of(solid)) == {(0.16, 0.16, 0.16, 1.0)}


def test_nothing_colored_has_an_empty_palette() -> None:
    reference, other = both(lambda m: m.cube([1, 1, 1]))
    for solid in (reference, other):
        _, _, palette, face_colors = solid.mesh(color=True, triangulate=True)
        assert palette == [] and face_colors == []


def test_named_and_hex_colors_agree() -> None:
    for spec in ("Silver", "SlateGray", "#2a2a2a", "#111"):
        reference, other = both(lambda m, spec=spec: m.cube([1, 1, 1]).color(spec))
        assert palette_of(other).keys() == palette_of(reference).keys()


def test_the_surface_is_closed_and_welded() -> None:
    """Every edge of the mesh is shared by two triangles: vertices are shared between faces."""
    _, other = both(lambda m: m.cube([10, 10, 10]) - m.cylinder(d=4, h=30, center=True, fn=32).translate([5, 5, 5]))
    _, faces = other.mesh()
    edges: dict[tuple[int, int], int] = {}
    for a, b, c in faces:
        for edge in ((a, b), (b, c), (c, a)):
            edges[edge] = edges.get(edge, 0) + 1
    assert all(count == 1 for count in edges.values())  # each directed edge once...
    assert all((b, a) in edges for a, b in edges)  # ...with its opposite from the neighbor


def test_the_mesh_faces_outward() -> None:
    _, other = both(lambda m: m.cube([2, 3, 4]).mirror([1, 0, 0]).translate([1, 0, 0]))
    volume, _, _ = stats(other)
    assert volume == pytest.approx(24)


def test_fn_is_deprecated_on_the_occt_backend() -> None:
    with pytest.warns(DeprecationWarning, match="fn="):
        _occt.cylinder(d=3, h=5, fn=32)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _occt.cylinder(d=3, h=5)


def test_an_oversized_difference_of_many_tools_is_one_fast_operation() -> None:
    """256 holes cut at once (sequential cuts took minutes): well under the time of a test run."""
    import time

    plate = _occt.cube([200, 200, 5])
    holes = [_occt.cylinder(d=5.4, h=7).translate([6 + x * 12, 6 + y * 12, -1]) for x in range(16) for y in range(16)]
    start = time.perf_counter()
    result = plate - holes
    assert time.perf_counter() - start < 5
    assert result.volume == pytest.approx(200 * 200 * 5 - 256 * math.pi * 2.7**2 * 5, rel=1e-6)


def test_stl_export_is_ascii_and_matches_the_mesh(tmp_path) -> None:
    from cadder.fem.stl import read_triangles

    solid = _occt.cube([10, 10, 10]) - _occt.cylinder(d=4, h=30, center=True).translate([5, 5, 5])
    target = tmp_path / "part.stl"
    _occt.export(solid, str(target))
    points, triangles = read_triangles(target)
    volume = sum(float(np.dot(points[a], np.cross(points[b], points[c]))) / 6 for a, b, c in triangles)
    assert volume == pytest.approx(solid.volume, rel=1e-3)


def test_svg_sketches_agree(tmp_path) -> None:
    from cadder.hardware.vslot import SKETCH_DIR

    path = str(SKETCH_DIR / "vslot_2020.svg")
    area_a, low_a, high_a = outline_area(_pythonscad.osimport(path))
    area_b, low_b, high_b = outline_area(_occt.osimport(path))
    assert area_b == pytest.approx(area_a, rel=2e-3)
    assert low_b == pytest.approx(low_a, abs=1e-3)
    assert high_b == pytest.approx(high_a, abs=1e-3)


def test_pythonscad_gives_round_shapes_without_fn_its_default_facets() -> None:
    """The hardware names no ``fn``; on the PythonSCAD backend it stays as smooth as before."""
    assert len(_pythonscad.cylinder(d=10, h=1).mesh()[0]) == 2 * _pythonscad.DEFAULT_FN
    assert len(_pythonscad.cylinder(d=10, h=1, fn=6).mesh()[0]) == 12
    assert len(_pythonscad.circle(d=10).mesh()[0]) == _pythonscad.DEFAULT_FN


def test_a_rotate_extrude_across_the_axis_is_an_error_on_occt() -> None:
    with pytest.raises(ValueError, match="must not cross the axis"):
        _occt.rotate_extrude(_occt.square([2, 3]).translate([-1, 0]))


def test_a_rotate_extrude_beyond_a_full_turn_is_a_full_turn_on_occt() -> None:
    profile = _occt.square([2, 3]).translate([5, 0])
    assert _occt.rotate_extrude(profile, angle=450).volume == pytest.approx(math.pi * (7**2 - 5**2) * 3)
