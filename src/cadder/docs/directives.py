"""cadder's directives. Tables and lists are read from the model as the file is parsed; a
picture is only asked for, with a :class:`PictureNode` that the build fills in."""

from collections.abc import Callable
from typing import Any, ClassVar

import yaml
from docutils import nodes
from docutils.parsers.rst import Directive, directives
from sphinx.util.docutils import SphinxDirective

from cadder.bom import bom
from cadder.docs.config import DocsConfig
from cadder.docs.model import Models, is_hardware, letters, matching, module_kinds, signature, under, units
from cadder.docs.pictures import PictureRequest, expand_braces
from cadder.docs.tables import bom_table, cut_table, module_table

#: The default heights of pictures' places on the page, mm
HEIGHT = 100.0
STEP_HEIGHT = 130.0
DETAIL_HEIGHT = 70.0
MODULE_HEIGHT = 120.0
#: Pictures side by side in a grid of parts, and of hardware
PART_COLUMNS = 2
HARDWARE_COLUMNS = 3


class PictureNode(nodes.General, nodes.Element):
    """Where a picture goes."""


def session(directive_env: Any) -> Models:
    """The build's models (set by the extension when the build starts)."""
    models: Models = directive_env.config.cadder_models
    return models


def patterns(argument: str | None) -> tuple[str, ...]:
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


def view(argument: str) -> tuple[float, float, float]:
    """``rx ry rz``."""
    rx, ry, rz = (float(value) for value in argument.split())
    return rx, ry, rz


def explode_option(argument: str) -> tuple[tuple[str, tuple[float, float, float]], ...]:
    """``{pattern: [x, y, z], ...}``"""
    table = yaml.safe_load(argument)
    if not isinstance(table, dict):
        raise ValueError("expected {pattern: [x, y, z], ...}")
    moves = []
    for pattern, vector in table.items():
        x, y, z = (float(value) for value in vector)
        moves += [(found, (x, y, z)) for found in expand_braces(str(pattern))]
    return tuple(moves)


#: The options every picture takes
PICTURE_OPTIONS: dict[str, Callable[[str], Any]] = {
    "view": view,
    "explode": explode_option,
    "focus": patterns,
    "place": directives.unchanged_required,
    "lift": float,
    "width": float,
    "height": float,
}


class CadderDirective(SphinxDirective):
    """A directive that reads the model: what it can't find there is a warning, not a crash."""

    def run(self) -> list[nodes.Node]:
        try:
            return self.build()
        except (KeyError, ValueError) as error:
            return [self.state.document.reporter.warning(str(error.args[0]), line=self.lineno)]

    def build(self) -> list[nodes.Node]:
        raise NotImplementedError

    def picture(self, target: str | None, height: float, **asked: Any) -> PictureNode:
        """A placeholder for the picture that the options and ``asked`` describe."""
        settings: DocsConfig = self.config.cadder_docs
        options = {name: value for name, value in self.options.items() if name in PICTURE_OPTIONS} | asked
        width = options.pop("width", settings.text_width)
        height = options.pop("height", height)
        request = PictureRequest(
            target,
            width,
            height,
            arrow=settings.color("arrow"),
            arrow_outline=settings.color("arrow-outline"),
            **options,
        )
        node = PictureNode(request=request)
        self.set_source_info(node)
        return node

    def body(self, classes: str) -> nodes.container:
        """The directive's text, parsed, in a container of ``classes``."""
        node = nodes.container(classes=[classes])
        self.state.nested_parse(self.content, self.content_offset, node)
        return node


class RenderDirective(CadderDirective):
    """``{cadder:render} name``: an assembly or a part from a view."""

    optional_arguments = 1
    option_spec: ClassVar = PICTURE_OPTIONS | {"show": patterns, "ghost": patterns}

    def build(self) -> list[nodes.Node]:
        asked = {name: self.options[name] for name in ("show", "ghost") if name in self.options}
        return [self.picture(self.arguments[0] if self.arguments else None, HEIGHT, **asked)]


class StepDirective(CadderDirective):
    """``{cadder:step} patterns``: a page that adds those instances to what the file's earlier
    steps have added, pulled out the way they go in, with the hardware they take."""

    required_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec: ClassVar = PICTURE_OPTIONS | {"assembly": directives.unchanged_required, "view": view}

    def build(self) -> list[nodes.Node]:
        models = session(self.env)
        name = self.options.get("assembly")
        model = models.assembly(name)
        new = patterns(self.arguments[0])
        added = matching(model, new)
        before: tuple[str, ...] = tuple(self.env.temp_data.get("cadder_added") or ())
        self.env.temp_data["cadder_added"] = (*before, *new)
        self.env.metadata[self.env.docname].setdefault("cadder_steps", [])
        steps: list[tuple[str | None, tuple[str, ...], int]] = self.env.metadata[self.env.docname]["cadder_steps"]
        steps.append((name, new, self.lineno))

        page = nodes.container(classes=["cadder-step"])
        page += nodes.paragraph(classes=["cadder-step-number"])
        parts = {placed.path: placed.part for placed in added}
        counted: dict[str, int] = {}
        for unit in units(parts, new):
            of_unit = [part for path, part in parts.items() if under(path, unit)]
            if is_hardware(of_unit):
                for part in of_unit:
                    counted[part.bom_entry().name] = counted.get(part.bom_entry().name, 0) + 1
        if counted:
            box = nodes.bullet_list(classes=["cadder-hardware-box"])
            box.extend(
                nodes.list_item("", nodes.paragraph(text=f"{count}× {what}")) for what, count in counted.items()
            )
            page += box
        step = {"new": new, "before": before, "view": self.options.get("view", (58, 0, 28))}
        page += self.picture(name, STEP_HEIGHT, **step)
        outer = self.env.temp_data.get("cadder_step")
        self.env.temp_data["cadder_step"] = name, step
        page += self.body("cadder-step-text")
        self.env.temp_data["cadder_step"] = outer
        return [page]


class DetailDirective(CadderDirective):
    """``{cadder:detail}``, inside a step: a close-up of it."""

    option_spec: ClassVar = PICTURE_OPTIONS | {"only": patterns}

    def build(self) -> list[nodes.Node]:
        step = self.env.temp_data.get("cadder_step")
        if step is None:
            raise ValueError("{cadder:detail} belongs inside a {cadder:step}")
        name, asked = step
        only = {"only": self.options["only"]} if "only" in self.options else {}
        return [
            self.picture(
                name, DETAIL_HEIGHT, **asked | only | {k: self.options[k] for k in ("view",) if k in self.options}
            )
        ]


class ModuleDirective(CadderDirective):
    """``{cadder:module} instance``: a page on making a module: an exploded drawing with letters,
    the parts by letter, and the text (where ``{part}`` names a letter)."""

    required_arguments = 1
    has_content = True
    option_spec: ClassVar = PICTURE_OPTIONS | {
        "assembly": directives.unchanged_required,
        "title": directives.unchanged_required,
    }

    def build(self) -> list[nodes.Node]:
        name = self.options.get("assembly")
        model = session(self.env).assembly(name)
        base = self.arguments[0]
        instance = model.instance(base)
        lettered = letters(model, base)
        page = nodes.container(classes=["cadder-module"])
        made_of = signature(model, base)
        same = next((kind for kind in module_kinds(model) if signature(model, kind.path) == made_of), None)
        title = self.options.get("title") or (same.name if same else instance.name.replace("_", " ").capitalize())
        how_many = f"{same.count}× " if same else ""
        page += nodes.rubric(text=f"{how_many}{title}", classes=["cadder-module-title"])
        page += self.picture(
            name,
            MODULE_HEIGHT,
            base=base,
            letters=tuple(lettered.items()),
            view=self.options.get("view", (55, 0, 30)),
        )
        page += module_table(model, base)
        outer = self.env.temp_data.get("cadder_letters")
        self.env.temp_data["cadder_letters"] = base, lettered
        page += self.body("cadder-module-text")
        self.env.temp_data["cadder_letters"] = outer
        return [page]


class _GridDirective(CadderDirective):
    """A grid of pictures with what and how many."""

    optional_arguments = 1
    option_spec: ClassVar = {"height": float}
    columns: ClassVar[int]

    def grid(self, name: str | None, cells: list[tuple[str, str, int]]) -> list[nodes.Node]:
        """A cell for each (instance path, label, count)."""
        settings: DocsConfig = self.config.cadder_docs
        width = settings.text_width / self.columns - 8  # room for the cells' borders
        grid = nodes.container(classes=["cadder-grid"])
        for path, label, count in cells:
            cell = nodes.container(classes=["cadder-cell"])
            cell += self.picture(
                name,
                self.options.get("height", 45.0),
                width=width,
                show=(path,),
                view=(55, 0, 30),
            )
            cell += nodes.paragraph("", "", nodes.strong(text=f"{count}× "), nodes.Text(label))
            grid += cell
        return [grid]


class PartsDirective(_GridDirective):
    """``{cadder:parts} [assembly]``: its modules, each pictured, with how many."""

    columns = PART_COLUMNS

    def build(self) -> list[nodes.Node]:
        name = self.arguments[0] if self.arguments else None
        model = session(self.env).assembly(name)
        return self.grid(name, [(kind.path, kind.name, kind.count) for kind in module_kinds(model)])


class HardwareDirective(_GridDirective):
    """``{cadder:hardware} [assembly]``: its bought parts, each pictured, with how many."""

    columns = HARDWARE_COLUMNS

    def build(self) -> list[nodes.Node]:
        models = session(self.env)
        name = self.arguments[0] if self.arguments else None
        model = models.assembly(name)
        cells = []
        for line in bom(model, ledger=models.project.ledger()).lines:
            if is_hardware([line.part]):
                path = next(placed.path for placed in model.walk() if placed.part == line.part)
                cells.append((path, line.info.name, line.count))
        return self.grid(name, cells)


class CutListDirective(CadderDirective):
    """``{cadder:cutlist} [assembly]``."""

    optional_arguments = 1

    def build(self) -> list[nodes.Node]:
        return [cut_table(session(self.env).assembly(self.arguments[0] if self.arguments else None))]


class BomDirective(CadderDirective):
    """``{cadder:bom} [assembly]``; ``:path:`` of a sub-assembly."""

    optional_arguments = 1
    option_spec: ClassVar = {"path": directives.unchanged_required}

    def build(self) -> list[nodes.Node]:
        models = session(self.env)
        model = models.assembly(self.arguments[0] if self.arguments else None)
        return [bom_table(model, self.options.get("path", ""), models.project.ledger())]


DIRECTIVES: dict[str, type[Directive]] = {
    "render": RenderDirective,
    "step": StepDirective,
    "detail": DetailDirective,
    "module": ModuleDirective,
    "parts": PartsDirective,
    "hardware": HardwareDirective,
    "cutlist": CutListDirective,
    "bom": BomDirective,
}
