"""The miters at the ends of a bar: how far each end face leans from a square cut.

A bar piece's ends are planes. :func:`end_miters` finds each end's plane in the part's mesh (the
faces that look along the bar's axis, in the zone near the end) and gives its angle from the square
cut and the side it leans to, so a cut plan can say "set the saw to 45°" and draw the angled end.
Pure numpy: the geometry comes in as a mesh (points, triangles).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

#: an end that leans less than this from square counts as square (degrees)
TOLERANCE_DEG = 0.5
#: faces whose normal points along the axis by less than this are not an end face
_MIN_FACING = 0.2


@dataclass(frozen=True)
class Miter:
    """An end face's lean: ``angle_deg`` from the square cut (0: square), and ``side``: the sign of
    the transverse direction its outward normal leans to (+1 or -1; 0 if square), in the part's
    own frame, so the long point of the end is on the other side."""

    angle_deg: float = 0.0
    side: int = 0

    @property
    def mitered(self) -> bool:
        """The end is cut at an angle."""
        return self.angle_deg > 0


NO_MITER = Miter()


def end_miters(points: npt.ArrayLike, triangles: npt.ArrayLike, axis: int) -> tuple[Miter, Miter]:
    """The miters of a bar along ``axis`` (0, 1 or 2): its low end and its high end, from its mesh."""
    vertices = np.asarray(points, dtype=float)
    faces = np.asarray(triangles, dtype=np.int64)
    if len(faces) == 0:
        return NO_MITER, NO_MITER
    corners = vertices[faces]
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    twice_area = np.linalg.norm(cross, axis=1)
    keep = twice_area > 1e-12
    normals = cross[keep] / twice_area[keep][:, None]
    areas = twice_area[keep] / 2
    centers = corners[keep].mean(axis=1)
    low, high = float(vertices[:, axis].min()), float(vertices[:, axis].max())
    others = [other for other in range(3) if other != axis]
    section = float((vertices.max(axis=0) - vertices.min(axis=0))[others].max())
    reach = min(0.5 * (high - low), 3 * section)  # an end face lies within this of its end
    return (
        _end(normals, areas, centers, axis, low, reach, -1),
        _end(normals, areas, centers, axis, high, reach, +1),
    )


def _end(
    normals: npt.NDArray[np.float64],
    areas: npt.NDArray[np.float64],
    centers: npt.NDArray[np.float64],
    axis: int,
    edge: float,
    reach: float,
    direction: int,
) -> Miter:
    """The miter of the end at ``edge`` (``direction`` -1: the low end, +1: the high one)."""
    facing = normals[:, axis] * direction
    near = (facing > _MIN_FACING) & (np.abs(centers[:, axis] - edge) <= reach)
    if not near.any():
        return NO_MITER
    chosen = normals[near]
    weights = areas[near]
    planes: dict[tuple[int, ...], npt.NDArray[np.float64]] = {}  # per plane: the area-weighted sum of normals
    areas_by_plane: dict[tuple[int, ...], float] = {}
    for normal, weight in zip(chosen, weights, strict=True):  # the plane with the most area is the end
        key = tuple(round(100 * component) for component in normal)
        planes[key] = planes.get(key, np.zeros(3)) + normal * weight
        areas_by_plane[key] = areas_by_plane.get(key, 0.0) + float(weight)
    best = max(areas_by_plane, key=lambda key: areas_by_plane[key])
    normal = planes[best] / np.linalg.norm(planes[best])
    angle = math.degrees(math.acos(min(1.0, float(normal[axis] * direction))))
    if angle < TOLERANCE_DEG:
        return NO_MITER
    transverse = np.delete(normal, axis)
    lean = int(np.argmax(np.abs(transverse)))
    return Miter(round(angle, 2), 1 if transverse[lean] > 0 else -1)


def describe(start: Miter, end: Miter) -> str:
    """``"45°/45°"``; ``""`` if both ends are square."""
    if not (start.mitered or end.mitered):
        return ""
    return f"{start.angle_deg:g}°/{end.angle_deg:g}°"


def kerf_at(kerf_mm: float, angles: Sequence[float]) -> float:
    """The kerf along the bar of a cut at the steepest of ``angles`` (degrees): the blade's width
    over the cosine of the angle (a blade at 45° takes 1.41 times as much of the bar's length)."""
    steepest = min(max(angles, default=0.0), 80.0)
    return kerf_mm / math.cos(math.radians(steepest))
