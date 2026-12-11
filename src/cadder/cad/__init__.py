"""cadder's geometry API: solids, 2D shapes and exports, with OpenSCAD semantics.

Parts, hardware and projects import their geometry from here, never from a geometry library
(``pythonscad`` is imported by the backend module alone; ruff's TID251 enforces it). The
names, arguments and units are those of PythonSCAD today: millimeters and degrees, ``center=``,
``d=``/``r=``, ``rotate`` as OpenSCAD's X-then-Y-then-Z Euler angles, ``.align(4×4 matrix)``.

The backend is chosen by ``$CADDER_BACKEND``; ``pythonscad`` is the only one for now
(``docs/rfc/geometry-backend.md``).
"""

import os

from cadder.cad._pythonscad import (
    Solid,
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

BACKEND = os.environ.get("CADDER_BACKEND", "pythonscad")
if BACKEND != "pythonscad":
    raise ImportError(f"Unknown CADDER_BACKEND {BACKEND!r}: the only backend is 'pythonscad'")

__all__ = [
    "BACKEND",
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
