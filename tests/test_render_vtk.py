"""VTK renders on the OpenCASCADE backend: the PythonSCAD app's views, without the app."""

import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("build123d")
pytest.importorskip("vtk")
from PIL import Image

from cadder.cad import _occt
from cadder.render import INSPECT_VIEWS, find_pythonscad
from cadder.render_vtk import BACKGROUND, camera_direction, render_png, scene

FIXTURE = Path(__file__).parent / "fixture"


def silhouette(path: Path) -> np.ndarray:
    """The pixels that are not background."""
    return np.asarray(Image.open(path).convert("L"), dtype=float) < 240


@pytest.mark.parametrize(
    ("view", "position"),
    [
        ("front", (0, -1, 0)),
        ("rear", (0, 1, 0)),
        ("left", (1, 0, 0)),  # the app's names: its "left" view looks from +x
        ("right", (-1, 0, 0)),
        ("top", (0, 0, 1)),
    ],
)
def test_the_camera_stands_where_the_pythonscad_app_puts_it(view: str, position: tuple[int, int, int]) -> None:
    found, up = camera_direction(INSPECT_VIEWS[view])
    assert found == pytest.approx(position, abs=1e-9)
    assert math.isclose(math.hypot(*up), 1.0)
    assert abs(np.dot(found, up)) < 1e-9 or view == "top"  # up is across the view direction


def test_scene_gathers_vertices_triangles_and_a_color_per_triangle() -> None:
    red = _occt.cube([1, 1, 1]).color("Red")
    plain = _occt.cube([1, 1, 1]).translate([3, 0, 0])
    points, triangles, colors = scene([red, plain])
    assert len(points) == 16 and len(triangles) == 24 and len(colors) == 24
    assert triangles.max() < len(points)
    assert {tuple(np.round(c, 2)) for c in colors} == {
        (1.0, 0.0, 0.0),
        (0.98, 0.84, 0.17),
    }  # painted, and OpenSCAD yellow


def test_an_empty_scene_is_an_error() -> None:
    with pytest.raises(ValueError, match="nothing to render"):
        scene([])


def test_a_render_is_a_png_of_the_scene_on_the_background(tmp_path: Path) -> None:
    target = tmp_path / "box.png"
    render_png([_occt.cube([10, 20, 5]).color("Blue")], target, INSPECT_VIEWS["iso"])
    image = Image.open(target).convert("RGB")
    assert image.size == (1600, 1200)
    assert image.getpixel((5, 5)) == tuple(round(c * 255) for c in BACKGROUND)
    inside = silhouette(target)
    assert 0.02 < inside.mean() < 0.9
    ys, xs = np.nonzero(inside)
    assert xs.min() > 50 and ys.min() > 50 and xs.max() < 1550 and ys.max() < 1150  # all of it shown, with a margin
    assert abs((xs.min() + xs.max()) / 2 - 800) < 100 and abs((ys.min() + ys.max()) / 2 - 600) < 100  # about centered
    blue = np.asarray(image)[inside]
    assert (blue[:, 2] > blue[:, 0]).mean() > 0.95  # blue dominates


def run_render(*args: str, out: Path, backend: str = "occt") -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CADDER_BACKEND": backend, "PYTHONPATH": str(FIXTURE / "src")}
    return subprocess.run(
        [sys.executable, "-m", "cadder", "render", *args, "--out", str(out)],
        cwd=FIXTURE,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_command_renders_parts_and_assemblies_without_the_app(tmp_path: Path) -> None:
    result = run_render("plate", "stack", out=tmp_path, backend="occt")
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in tmp_path.glob("*.png")) == ["plate.png", "stack.png"]
    assert silhouette(tmp_path / "stack.png").sum() > silhouette(tmp_path / "plate.png").sum() * 0.5


def test_inspect_renders_every_view(tmp_path: Path) -> None:
    result = run_render("stack", "--inspect", out=tmp_path)
    assert result.returncode == 0, result.stderr
    assert {p.name for p in (tmp_path / "inspect").glob("*.png")} == {f"stack_{v}.png" for v in INSPECT_VIEWS}


def test_csg_says_it_is_the_pythonscad_backends(tmp_path: Path) -> None:
    env = {**os.environ, "CADDER_BACKEND": "occt", "PYTHONPATH": str(FIXTURE / "src")}
    result = subprocess.run(
        [sys.executable, "-m", "cadder", "csg", "stack"], cwd=FIXTURE, env=env, capture_output=True, text=True
    )
    assert result.returncode != 0
    assert "PythonSCAD backend" in result.stderr


def pythonscad_installed() -> bool:
    try:
        find_pythonscad()
    except FileNotFoundError:
        return False
    return shutil.which("pythonscad") is not None or Path("/Applications/PythonSCAD.app").exists()


@pytest.mark.skipif(not pythonscad_installed(), reason="the PythonSCAD app is not installed")
@pytest.mark.parametrize("view", ["iso", "front", "left", "top"])
def test_the_views_match_the_pythonscad_apps(view: str, tmp_path: Path) -> None:
    """The silhouettes of the same assembly overlap (IoU) as they do between two renderers."""
    ours, theirs = tmp_path / "ours", tmp_path / "theirs"
    assert run_render("slide", "--inspect", out=ours).returncode == 0
    assert run_render("slide", "--inspect", out=theirs, backend="pythonscad").returncode == 0
    a, b = silhouette(ours / "inspect" / f"slide_{view}.png"), silhouette(theirs / "inspect" / f"slide_{view}.png")
    assert (a & b).sum() / (a | b).sum() > 0.88
