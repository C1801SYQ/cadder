"""PNG renders of solids with VTK (the OpenCASCADE backend's equivalent of the PythonSCAD app's).

The solids' meshes (:meth:`cadder.cad.Solid.mesh`, in their face colors) are drawn off screen from
the same camera angles ``cadder.render.INSPECT_VIEWS`` names, in OpenSCAD's convention: ``(rx, 0,
rz)`` is a view tilted ``rx`` degrees from looking straight down (0: from the top, 90: from the
side), with the camera turned ``rz`` degrees counterclockwise about z (0: from the front, i.e. from -y;
90: from +x). The distance
is chosen to show the whole scene. VTK is the ``occt`` extra's.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from cadder.cad import Solid

#: Image size, background (the PythonSCAD renders' "Tomorrow" scheme) and field of view (degrees)
IMAGE_SIZE = (1600, 1200)
BACKGROUND = (248 / 255, 248 / 255, 248 / 255)
VIEW_ANGLE = 22.5
#: What OpenSCAD paints faces nobody colored
UNCOLORED = (0.9764705896377563, 0.843137264251709, 0.1725490242242813)


def camera_direction(
    rotation: tuple[float, float, float],
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Where the camera is (a unit vector from the scene's center) and its up vector, for an
    OpenSCAD camera rotation ``(rx, ry, rz)`` in degrees (``ry`` is not used by any view)."""
    rx, _, rz = (math.radians(a) for a in rotation)
    elevation = math.pi / 2 - rx
    azimuth = -math.pi / 2 + rz
    position = (
        math.cos(elevation) * math.cos(azimuth),
        math.cos(elevation) * math.sin(azimuth),
        math.sin(elevation),
    )
    up = (0.0, 0.0, 1.0) if rx > 1e-9 else (-math.sin(rz), math.cos(rz), 0.0)
    return position, up


def scene(solids: Sequence[Solid]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vertices, triangles and one RGB color (0 to 1) per triangle of all ``solids`` together."""
    points: list[np.ndarray] = []
    triangles: list[np.ndarray] = []
    colors: list[np.ndarray] = []
    offset = 0
    for solid in solids:
        vertices, faces, palette, indexes = solid.mesh(color=True, triangulate=True)
        if not faces:
            continue
        points.append(np.asarray(vertices, dtype=float).reshape(-1, 3))
        triangles.append(np.asarray(faces, dtype=np.int64).reshape(-1, 3) + offset)
        if palette:
            table = np.asarray([p[:3] for p in palette], dtype=float)
            colors.append(table[np.asarray(indexes, dtype=np.int64)])
        else:
            colors.append(np.tile(UNCOLORED, (len(faces), 1)))
        offset += len(vertices)
    if not points:
        raise ValueError("nothing to render: no geometry")
    return np.vstack(points), np.vstack(triangles), np.vstack(colors)


def render_png(
    solids: Sequence[Solid],
    path: Path,
    rotation: tuple[float, float, float] = (55, 0, 25),
    size: tuple[int, int] = IMAGE_SIZE,
) -> None:
    """Draw ``solids`` (a part, or an assembly's placed parts) seen from ``rotation`` into the PNG ``path``."""
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray

    points, triangles, colors = scene(solids)
    poly = vtk.vtkPolyData()
    vtk_points = vtk.vtkPoints()
    vtk_points.SetData(numpy_to_vtk(np.ascontiguousarray(points), deep=True))
    poly.SetPoints(vtk_points)
    offsets = np.arange(0, 3 * len(triangles) + 1, 3, dtype=np.int64)
    cell_array = vtk.vtkCellArray()
    cell_array.SetData(
        numpy_to_vtkIdTypeArray(offsets, deep=True), numpy_to_vtkIdTypeArray(triangles.ravel(), deep=True)
    )
    poly.SetPolys(cell_array)
    rgb = numpy_to_vtk(np.ascontiguousarray((colors * 255).round().astype(np.uint8)), deep=True)
    rgb.SetName("color")
    poly.GetCellData().SetScalars(rgb)

    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(poly)
    mapper.SetScalarModeToUseCellData()
    mapper.ScalarVisibilityOn()
    mapper.SetColorModeToDirectScalars()
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetInterpolationToFlat()
    actor.GetProperty().SetAmbient(0.35)
    actor.GetProperty().SetDiffuse(0.65)
    actor.GetProperty().SetSpecular(0.0)

    renderer = vtk.vtkRenderer()
    renderer.SetBackground(*BACKGROUND)
    renderer.AddActor(actor)
    sky = vtk.vtkLight()  # a second light from above, so that upward faces are the brightest
    sky.SetLightTypeToSceneLight()
    sky.SetPosition(0, 0, 1)
    sky.SetFocalPoint(0, 0, 0)
    sky.SetIntensity(0.45)
    renderer.AddLight(sky)
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetMultiSamples(4)
    window.AddRenderer(renderer)
    window.SetSize(*size)

    direction, up = camera_direction(rotation)
    low, high = points.min(axis=0), points.max(axis=0)
    center = (low + high) / 2
    camera = renderer.GetActiveCamera()
    camera.SetViewAngle(VIEW_ANGLE)
    camera.SetFocalPoint(*center)
    camera.SetPosition(*(center + np.asarray(direction)))
    camera.SetViewUp(*up)
    renderer.ResetCamera()  # the distance that shows every vertex
    renderer.ResetCameraClippingRange()
    window.Render()

    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(window)
    grab.Update()
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(path))
    writer.SetInputConnection(grab.GetOutputPort())
    writer.Write()
    window.Finalize()
