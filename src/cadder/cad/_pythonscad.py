"""The PythonSCAD backend: the only module of cadder that imports ``pythonscad``."""

import os
from typing import TYPE_CHECKING, Any

from pythonscad import circle as _circle
from pythonscad import (
    color,
    cube,
    hull,
    linear_extrude,
    mirror,
    multmatrix,
    osimport,
    polygon,
    square,
    translate,
    union,
)
from pythonscad import cylinder as _cylinder
from pythonscad import export as _export
from pythonscad import rotate_extrude as _rotate_extrude
from pythonscad import sphere as _sphere

from cadder.cad._step import StepNode

#: Facets of a round shape that names none: parts and hardware leave ``fn`` out, as the OCCT
#: backend's circles are exact (``CADDER_FN`` lowers it, as for :data:`cadder.geometry.FN`)
DEFAULT_FN = int(os.environ.get("CADDER_FN", "64"))


def _faceted(make: Any, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Solid:
    if kwargs.get("fn") is None:
        kwargs["fn"] = DEFAULT_FN
    solid: Solid = make(*args, **kwargs)
    return solid


def circle(*args: Any, **kwargs: Any) -> Solid:
    """A 2D circle of ``fn`` facets (default :data:`DEFAULT_FN`)."""
    return _faceted(_circle, args, kwargs)


def cylinder(*args: Any, **kwargs: Any) -> Solid:
    """A cylinder or cone of ``fn`` facets (default :data:`DEFAULT_FN`)."""
    return _faceted(_cylinder, args, kwargs)


def rotate_extrude(*args: Any, **kwargs: Any) -> Solid:
    """A 2D sketch turned about the Z axis, in ``fn`` facets per turn (default :data:`DEFAULT_FN`)."""
    return _faceted(_rotate_extrude, args, kwargs)


def sphere(*args: Any, **kwargs: Any) -> Solid:
    """A sphere of ``fn`` facets (default :data:`DEFAULT_FN`)."""
    return _faceted(_sphere, args, kwargs)


def exact_size(solid: Solid) -> tuple[float, float, float]:
    """The extent of the bounding box of ``solid``: the mesh's here (PythonSCAD has no exact solids)."""
    x, y, z = solid.size
    return x, y, z


def export_step(root: StepNode, path: str) -> None:
    """STEP needs exact solids: the PythonSCAD backend only has meshes."""
    raise NotImplementedError("STEP export needs the OpenCASCADE backend: CADDER_BACKEND=occt, the default")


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
