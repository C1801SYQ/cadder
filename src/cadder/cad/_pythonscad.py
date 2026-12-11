"""The PythonSCAD backend: the only module of cadder that imports ``pythonscad``."""

from typing import TYPE_CHECKING

from pythonscad import (
    circle,
    color,
    cube,
    cylinder,
    hull,
    linear_extrude,
    mirror,
    multmatrix,
    osimport,
    polygon,
    rotate_extrude,
    sphere,
    square,
    translate,
    union,
)
from pythonscad import export as _export

from cadder.cad._step import StepNode


def export_step(root: StepNode, path: str) -> None:
    """STEP needs exact solids: the PythonSCAD backend only has meshes."""
    raise NotImplementedError(
        "STEP export needs the OpenCASCADE backend: set CADDER_BACKEND=occt (pip install cadder[occt])"
    )


def export(solid: Solid, path: str) -> None:
    """Write ``solid`` to ``path`` (STL and the other formats PythonSCAD writes; not STEP)."""
    if path.lower().endswith((".step", ".stp")):
        export_step(StepNode(path, solid), path)
    _export(solid, path)


if TYPE_CHECKING:
    from pythonscad import Solid
else:
    #: ``pythonscad`` has no ``Solid`` at run time (its stubs declare one): its objects' class
    Solid = type(cube([1, 1, 1]))

__all__ = [
    "Solid",
    "StepNode",
    "circle",
    "color",
    "cube",
    "cylinder",
    "export",
    "export_step",
    "hull",
    "linear_extrude",
    "mirror",
    "multmatrix",
    "osimport",
    "polygon",
    "rotate_extrude",
    "sphere",
    "square",
    "translate",
    "union",
]
