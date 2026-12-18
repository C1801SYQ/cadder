"""The pictures of a booklet: what each one asks for, and drawing them.

A directive only records a :class:`PictureRequest`. :func:`draw_pictures` then draws them all
at once, in a process each, and keeps every result under a hash of the request and the geometry
it shows, so that editing the text draws nothing again.
"""

import hashlib
import json
import multiprocessing
import os
import re
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

import cadder.illustrate
import cadder.render_vtk
from cadder.illustrate import (
    GHOST,
    Arrow,
    ArrowStyle,
    Piece,
    arrow_to,
    bounds,
    explode,
    overlaps,
    paint,
    pieces,
    place,
    render,
    select,
)
from cadder.illustrate.annotate import png_bytes
from cadder.project import Project, load_project
from cadder.types import Vec3

if TYPE_CHECKING:
    from cadder.assembly import AssemblyModel

#: Image pixels per mm of its place on the page (about 200 dpi)
PIXELS_PER_MM = 8
#: What an SVG names its image until the page says where that is
IMAGE = "@IMAGE@"
#: Processes drawing at once
WORKERS = 4


@dataclass(frozen=True)
class PictureRequest:
    """One picture as a directive asks for it."""

    target: str | None  #: an assembly or a part; ``None``: the project's root assembly
    width: float  #: of its place on the page, mm
    height: float
    view: Vec3 = (55, 0, 25)
    show: tuple[str, ...] = ()  #: patterns of the pieces drawn; none: all
    focus: tuple[str, ...] = ()  #: patterns of what the camera frames
    ghost: tuple[str, ...] = ()  #: patterns of the pieces drawn grey
    explode: tuple[tuple[str, Vec3], ...] = ()  #: pattern and how far it is pulled out
    place: str | None = None  #: ``part.handle on instance.handle``
    lift: float = 0.0
    arrow: str = "#ffffff"
    arrow_outline: str = "#373e4a"


@dataclass(frozen=True)
class Scene:
    """What a request comes to in the model: the arguments of :func:`cadder.illustrate.render`,
    and what is wrong with what it asks for."""

    shown: list[Piece]
    focus: list[Piece] | None
    arrows: list[Arrow]
    warnings: list[str]


@dataclass(frozen=True)
class Drawn:
    """A drawn picture: its PNG, and the SVG over it if it has annotations."""

    png: Path
    svg: str | None


def expand_braces(pattern: str) -> list[str]:
    """``slat_{3,4}`` as ``slat_3`` and ``slat_4``."""
    found = re.search(r"\{([^{}]*)\}", pattern)
    if not found:
        return [pattern]
    head, tail = pattern[: found.start()], pattern[found.end() :]
    return [done for choice in found[1].split(",") for done in expand_braces(head + choice.strip() + tail)]


def build_scene(project: Project, request: PictureRequest, models: dict[str, AssemblyModel]) -> Scene:
    """The pieces, focus and arrows of ``request``. ``models`` keeps the built assemblies.

    A name the project or the model doesn't have is a ``KeyError`` or ``ValueError``.
    """
    name = request.target or project.root_assembly
    if name is None:
        raise ValueError("name an assembly or a part: the project has no root_assembly")
    warnings: list[str] = []
    model = None
    if name in project.assemblies():
        if name not in models:
            models[name] = project.assemblies()[name].model()
        model = models[name]
        shown = pieces(model)
    elif name in project.parts():
        part = project.parts()[name]
        shown = [Piece(name, part.solid(), part)]
    else:
        raise KeyError(f"no assembly or part is named {name!r}")
    if request.show:
        shown = select(shown, *request.show)
    if request.ghost:
        ghosted = set(select(shown, *request.ghost))
        shown = [paint([piece], GHOST)[0] if piece in ghosted else piece for piece in shown]
    shown = explode(shown, dict(request.explode))
    arrows = [arrow_to(select(shown, pattern), vector) for pattern, vector in request.explode]
    if request.place:
        if model is None:
            raise ValueError(f"a part is placed in an assembly, and {name} is a part")
        placed, lifted_by = _placed(project, request, model, shown, warnings)
        shown = [*shown, placed]
        if request.lift:
            arrows.append(arrow_to([placed], lifted_by))
    focus = select(shown, *request.focus) if request.focus else None
    return Scene(shown, focus, arrows, warnings)


def _placed(
    project: Project, request: PictureRequest, model: AssemblyModel, shown: list[Piece], warnings: list[str]
) -> tuple[Piece, Vec3]:
    """The piece that ``:place:`` asks for, and how far ``:lift:`` holds it from home."""
    found = re.fullmatch(r"\s*([^.\s]+)\.(\S+)\s+on\s+(\S+)\s*", request.place or "")
    if not found:
        raise ValueError(f":place: {request.place!r} is not 'part.handle on instance.handle'")
    name, handle, on = found.groups()
    if name not in project.parts():
        raise KeyError(f"no part is named {name!r}")
    part = project.parts()[name]
    home = place(part, handle, model, on)
    for path, volume in overlaps(home, shown):
        warnings.append(f"{name} placed on {on} runs into {path} ({volume:.0f} mm³)")
    if not request.lift:
        return home, (0, 0, 0)
    lifted = place(part, handle, model, on, lift=request.lift)
    moved = np.add(*bounds([lifted])) / 2 - np.add(*bounds([home])) / 2
    x, y, z = moved.tolist()
    return lifted, (x, y, z)


@cache
def _renderer_fingerprint() -> str:
    """A hash of the code that draws, so that a changed renderer draws again."""
    sources = sorted(Path(cadder.illustrate.__file__).parent.glob("*.py"))
    digest = hashlib.sha256()
    for source in [*sources, Path(cadder.render_vtk.__file__), Path(__file__)]:
        digest.update(source.read_bytes())
    return digest.hexdigest()


def picture_key(request: PictureRequest, scene: Scene) -> str:
    """A hash of everything the picture depends on."""
    digest = hashlib.sha256(_renderer_fingerprint().encode())
    arrows = [asdict(arrow) for arrow in scene.arrows]
    focus = [piece.path for piece in scene.focus or []]
    asked = asdict(request) | {"arrows": arrows, "focus": focus}
    digest.update(json.dumps(asked, sort_keys=True).encode())
    for piece in scene.shown:
        digest.update(piece.path.encode())
        for data in piece.solid.mesh(color=True, triangulate=True):
            digest.update(np.asarray(data).round(6).tobytes())
    return digest.hexdigest()[:20]


def draw(scene: Scene, request: PictureRequest, folder: Path, key: str) -> None:
    """Draw the picture into ``folder`` as ``key.png`` and ``key.json``."""
    size = round(request.width * PIXELS_PER_MM), round(request.height * PIXELS_PER_MM)
    style = ArrowStyle(fill=_rgb(request.arrow), outline=_rgb(request.arrow_outline))
    picture = render(
        scene.shown,
        request.view,
        size=size,
        focus=scene.focus,
        aspect=request.width / request.height,
        arrows=scene.arrows,
        arrow_style=style,
    )
    svg = None
    if picture.arrows or picture.letters:
        svg = picture.svg(IMAGE)
    _write(folder / f"{key}.png", png_bytes(picture.pixels))
    _write(folder / f"{key}.json", json.dumps({"svg": svg}).encode())


def draw_pictures(
    project: Project, requests: Sequence[PictureRequest], folder: Path
) -> dict[PictureRequest, tuple[Drawn | None, list[str]]]:
    """Every request's picture (drawn, or already in ``folder``) and what is wrong with it: a
    request that names what isn't there has no picture."""
    folder.mkdir(parents=True, exist_ok=True)
    models: dict[str, AssemblyModel] = {}
    results: dict[PictureRequest, tuple[Drawn | None, list[str]]] = {}
    keys: dict[PictureRequest, str] = {}
    missing: dict[str, tuple[PictureRequest, Scene]] = {}
    for request in dict.fromkeys(requests):
        try:
            scene = build_scene(project, request, models)
        except (KeyError, ValueError) as error:
            results[request] = None, [str(error.args[0])]
            continue
        key = picture_key(request, scene)
        keys[request] = key
        results[request] = None, scene.warnings
        if not (folder / f"{key}.json").is_file():
            missing[key] = request, scene
    _draw_missing(project, missing, folder)
    for request, key in keys.items():
        svg = json.loads((folder / f"{key}.json").read_text())["svg"]
        results[request] = Drawn(folder / f"{key}.png", svg), results[request][1]
    return results


def _draw_missing(project: Project, missing: dict[str, tuple[PictureRequest, Scene]], folder: Path) -> None:
    if len(missing) < 2:
        for key, (request, scene) in missing.items():
            draw(scene, request, folder, key)
        return
    workers = min(WORKERS, os.cpu_count() or 1, len(missing))
    with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = [
            pool.submit(_draw_in_worker, project.spec, request, folder, key) for key, (request, _) in missing.items()
        ]
        for job in jobs:
            job.result()


#: A worker's built assemblies
_MODELS: dict[str, AssemblyModel] = {}


def _draw_in_worker(spec: str, request: PictureRequest, folder: Path, key: str) -> None:
    """Draw one picture in its own process: solids don't cross processes, so it builds them."""
    draw(build_scene(load_project(spec), request, _MODELS), request, folder, key)


def _write(path: Path, data: bytes) -> None:
    """Write the file whole or not at all: a cached picture must not be half written."""
    partial = path.with_name(path.name + ".partial")
    partial.write_bytes(data)
    partial.replace(path)


def _rgb(color: str) -> tuple[int, int, int]:
    found = re.fullmatch(r"#([0-9a-fA-F]{6})", color)
    if not found:
        raise ValueError(f"{color!r} is not a #rrggbb color")
    return int(found[1][0:2], 16), int(found[1][2:4], 16), int(found[1][4:6], 16)
