"""The PythonSCAD backend: the only module of cadder that imports ``pythonscad``."""

from typing import TYPE_CHECKING

from pythonscad import (
    circle,
    color,
    cube,
    cylinder,
    export,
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

if TYPE_CHECKING:
    from pythonscad import Solid
else:
    #: ``pythonscad`` has no ``Solid`` at run time (its stubs declare one): its objects' class
    Solid = type(cube([1, 1, 1]))

__all__ = [
    "Solid",
    "circle",
    "color",
    "cube",
    "cylinder",
    "export",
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
