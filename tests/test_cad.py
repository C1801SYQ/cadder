"""The geometry API (``cadder.cad``): one backend module imports the geometry library."""

import os
import re
from pathlib import Path

import pytest

import cadder
from cadder import cad

#: modules that may import ``pythonscad``: the backend, and the diff's subprocess for old revisions
ALLOWED = {"cad/_pythonscad.py", "diff/snapshot.py"}


def test_only_the_backend_imports_pythonscad() -> None:
    root = Path(cadder.__file__).parent
    importers = {
        str(path.relative_to(root))
        for path in root.rglob("*.py")
        if re.search(r"^\s*(from|import) pythonscad\b", path.read_text(), re.MULTILINE)
    }
    assert importers <= ALLOWED, importers - ALLOWED


def test_the_api_builds_and_exports_solids(tmp_path: Path) -> None:
    solid = cad.cube([10, 10, 5]) - cad.cylinder(d=4, h=20, center=True, fn=16)
    plate = cad.linear_extrude(cad.square([4, 2], center=True), height=1).translate([20, 0, 0])
    points, faces = (solid | plate).mesh()
    assert len(points) > 8 and len(faces) > 12
    target = tmp_path / "plate.stl"
    cad.export(solid, str(target))
    assert target.stat().st_size > 0


def test_every_name_in_all_exists() -> None:
    assert all(hasattr(cad, name) for name in cad.__all__)


def test_an_unknown_backend_is_an_error() -> None:
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-c", "import cadder.cad"],
        env={"CADDER_BACKEND": "nonsense", "PATH": ""},
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Unknown CADDER_BACKEND" in result.stderr


def test_the_occt_backend_is_selectable() -> None:
    import subprocess
    import sys

    pytest.importorskip("build123d")
    result = subprocess.run(
        [sys.executable, "-c", "import cadder.cad as c; print(c.BACKEND, c.cube([1, 2, 3]).volume)"],
        env={**os.environ, "CADDER_BACKEND": "occt"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["occt", "6.0"]


def test_the_backend_follows_the_environment() -> None:
    assert os.environ.get("CADDER_BACKEND", "occt") == cad.BACKEND


def test_a_solid_has_the_size_and_position_of_its_bounding_box() -> None:
    disc = cad.cylinder(h=2, r=52)
    assert disc.size == pytest.approx((104, 104, 2), abs=1e-9)  # exact: not the facets' extent
    assert disc.position == pytest.approx((-52, -52, 0), abs=1e-9)
    moved = cad.translate(cad.cube([1, 2, 3]) - cad.translate(cad.cube(1), [0, 0, 2]), [10, 0, 5])
    assert moved.size == pytest.approx((1, 2, 3)) and moved.position == pytest.approx((10, 0, 5))


def test_importing_the_occt_backend_emits_no_lib3mf_deprecation_warning() -> None:
    """build123d's import of lib3mf warns about ctypes' ``_pack_`` on Python 3.14, which hides
    real warnings; its import silences exactly that (it happens at the first solid)."""
    import subprocess
    import sys

    code = (
        "import warnings\n"
        "warnings.simplefilter('always')\n"
        "with warnings.catch_warnings(record=True) as caught:\n"
        "    warnings.simplefilter('always')\n"
        "    import cadder.cad\n"
        "    cadder.cad.cube(1)  # build123d is imported by the first solid\n"
        "print('\\n'.join(f'{w.category.__name__} {w.filename}: {w.message}' for w in caught))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "CADDER_BACKEND": "occt"},
    )
    assert "_pack_" not in result.stdout and "lib3mf" not in result.stdout.lower(), result.stdout
