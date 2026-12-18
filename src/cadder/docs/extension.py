"""The Sphinx extension: cadder's directives, and the drawing of their pictures.

A directive leaves a placeholder that holds a request. When every file has been read, all
pictures are drawn (:func:`cadder.docs.pictures.draw_pictures`), and writing the page puts each
one in its place.
"""

import shutil
from collections.abc import Set
from html import escape
from pathlib import Path
from typing import ClassVar

import yaml
from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.application import Sphinx
from sphinx.domains import Domain
from sphinx.environment import BuildEnvironment
from sphinx.util import logging
from sphinx.util.docutils import SphinxDirective
from sphinx.writers.html5 import HTML5Translator

from cadder.docs.config import DocsConfig
from cadder.docs.pictures import IMAGE, Drawn, PictureRequest, draw_pictures, expand_braces
from cadder.project import load_project

logger = logging.getLogger(__name__)

#: The default height of a picture's place on the page, mm
HEIGHT = 100.0


class PictureNode(nodes.General, nodes.Element):
    """Where a picture goes."""


def _patterns(argument: str | None) -> tuple[str, ...]:
    """Comma-separated patterns, braces expanded."""
    if not argument:
        return ()
    listed, depth, start = [], 0, 0
    for i, char in enumerate(argument + ","):
        depth += (char == "{") - (char == "}")
        if char == "," and depth == 0:
            listed.append(argument[start:i].strip())
            start = i + 1
    return tuple(found for pattern in listed if pattern for found in expand_braces(pattern))


def _view(argument: str) -> tuple[float, float, float]:
    rx, ry, rz = (float(value) for value in argument.split())
    return rx, ry, rz


def _explode(argument: str) -> tuple[tuple[str, tuple[float, float, float]], ...]:
    """``{pattern: [x, y, z], ...}``"""
    table = yaml.safe_load(argument)
    if not isinstance(table, dict):
        raise ValueError("expected {pattern: [x, y, z], ...}")
    moves = []
    for pattern, vector in table.items():
        x, y, z = (float(value) for value in vector)
        moves += [(found, (x, y, z)) for found in expand_braces(str(pattern))]
    return tuple(moves)


class RenderDirective(SphinxDirective):
    """``{cadder:render} name``: an assembly or a part from a view."""

    optional_arguments = 1
    option_spec: ClassVar = {
        "show": _patterns,
        "focus": _patterns,
        "ghost": _patterns,
        "view": _view,
        "explode": _explode,
        "place": directives.unchanged_required,
        "lift": float,
        "width": float,
        "height": float,
    }

    def run(self) -> list[nodes.Node]:
        settings: DocsConfig = self.config.cadder_docs
        options = dict(self.options)
        width = options.pop("width", settings.text_width)
        height = options.pop("height", HEIGHT)
        request = PictureRequest(
            self.arguments[0] if self.arguments else None,
            width,
            height,
            arrow=settings.color("arrow"),
            arrow_outline=settings.color("arrow-outline"),
            **options,
        )
        node = PictureNode(request=request)
        self.set_source_info(node)
        return [node]


class CadderDomain(Domain):
    """The ``{cadder:...}`` directives."""

    name = "cadder"
    label = "cadder"
    directives: ClassVar = {"render": RenderDirective}

    def merge_domaindata(self, docnames: Set[str], otherdata: dict[str, object]) -> None:
        """The domain keeps no data: pictures are found in the documents themselves."""


def _draw(app: Sphinx, env: BuildEnvironment) -> list[str]:
    """Draw every picture the files ask for, and report what is wrong with them."""
    found: list[tuple[str, PictureNode]] = [
        (name, node) for name in sorted(env.found_docs) for node in env.get_doctree(name).findall(PictureNode)
    ]
    project = load_project(app.config.cadder_project)
    results = draw_pictures(project, [node["request"] for _, node in found], Path(app.config.cadder_cache))
    for name, node in found:
        for warning in results[node["request"]][1]:
            logger.warning(warning, location=(name, node.line), type="cadder")
    env.cadder_pictures = {request: drawn for request, (drawn, _) in results.items()}  # type: ignore[attr-defined]
    return []


def _visit_picture(translator: HTML5Translator, node: PictureNode) -> None:
    """Put the picture's HTML in its place: the SVG with its annotations, or else the image."""
    request: PictureRequest = node["request"]
    drawn: Drawn | None = translator.builder.env.cadder_pictures[request]  # type: ignore[attr-defined]
    if drawn is not None:
        images = Path(translator.builder.outdir) / "_images"
        images.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(drawn.png, images / drawn.png.name)
        href = f"_images/{drawn.png.name}"
        place = f"width: {request.width:g}mm; height: {request.height:g}mm"
        if drawn.svg is None:
            html = f'<img class="cadder-picture" src="{href}" alt="{escape(request.target or "")}" style="{place}">'
        else:
            html = drawn.svg.replace(IMAGE, href).replace("<svg ", f'<svg class="cadder-picture" style="{place}" ', 1)
        translator.body.append(html + "\n")
    raise nodes.SkipNode


def setup(app: Sphinx) -> dict[str, object]:
    """Register the directives (called by ``cadder.docs``'s ``setup``)."""
    app.add_config_value("cadder_project", "", "env", types=(str,))
    app.add_config_value("cadder_cache", "", "env", types=(str,))
    app.add_config_value("cadder_docs", DocsConfig(), "env", types=(DocsConfig,))
    app.add_node(PictureNode, html=(_visit_picture, None))
    app.add_domain(CadderDomain)
    app.connect("env-updated", _draw)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
