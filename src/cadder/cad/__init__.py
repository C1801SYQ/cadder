"""cadder's geometry API: solids, 2D shapes and exports, with OpenSCAD semantics.

Parts, hardware and projects import their geometry from here, never from a geometry library
(``pythonscad`` and ``build123d`` are imported by the backend modules alone; ruff's TID251
enforces it). The names, arguments and units are those of PythonSCAD: millimeters and degrees,
``center=``, ``d=``/``r=``, ``rotate`` as OpenSCAD's X-then-Y-then-Z Euler angles,
``.align(4×4 matrix)``.

The backend is chosen by ``$CADDER_BACKEND``: ``occt`` (default: OpenCASCADE through build123d,
exact solids) or ``pythonscad`` (meshes; **deprecated**, needs the ``pythonscad`` extra and goes
once projects have migrated). The RFC is ``docs/rfc/geometry-backend.md``.
"""

import os
import warnings
from typing import TYPE_CHECKING

from cadder.cad._errors import BooleanError

BACKEND = os.environ.get("CADDER_BACKEND", "occt")

if TYPE_CHECKING:
    # the types are the contract of PythonSCAD's API (pythonscad-stubs); the other backend follows it
    from cadder.cad._pythonscad import (
        Solid,
        StepNode,
        circle,
        color,
        cube,
        cylinder,
        exact_size,
        export,
        export_step,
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
elif BACKEND == "pythonscad":
    warnings.warn(
        "CADDER_BACKEND=pythonscad is deprecated: the occt backend is the default and the only one that will stay",
        DeprecationWarning,
        stacklevel=2,
    )
    from cadder.cad._pythonscad import (
        Solid,
        StepNode,
        circle,
        color,
        cube,
        cylinder,
        exact_size,
        export,
        export_step,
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
elif BACKEND == "occt":
    from cadder.cad._occt import (
        Solid,
        StepNode,
        circle,
        cube,
        cylinder,
        exact_size,
        export,
        export_step,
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
    from cadder.cad._occt import paint as color  # its own name is free for the ``color=`` arguments
else:
    raise ImportError(f"Unknown CADDER_BACKEND {BACKEND!r}: the backends are 'pythonscad' and 'occt'")

__all__ = [
    "BACKEND",
    "BooleanError",
    "Solid",
    "StepNode",
    "circle",
    "color",
    "cube",
    "cylinder",
    "exact_size",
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
