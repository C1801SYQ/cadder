"""The documentation: links resolve, indexes and reference are complete, and RFCs follow the
lifecycle in ``docs/rfc/README.md``."""

import re
import subprocess
from datetime import date
from pathlib import Path

import pytest
from demo.project import PROJECT

from cadder.cli import make_app

ROOT = Path(__file__).resolve().parents[1]
RFCS = ROOT / "docs" / "rfc"
ARCHIVE = RFCS / "archive"
OPEN_STATES = {"DRAFT", "ACCEPTED", "DEFERRED"}
#: Closed states, with the header row each requires
CLOSED_STATES = {"IMPLEMENTED": "Design", "REJECTED": "Reason", "SUPERSEDED": "Superseded by"}

FENCE = re.compile(r"^(`{3,}|~{3,}).*?^\1[`~]*\s*$", re.MULTILINE | re.DOTALL)
LINK = re.compile(r"\]\(([^()\s]+)\)")


def _documents() -> list[Path]:
    """The repository's Markdown files, new ones included; not the booklet, whose links are Sphinx's."""
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    paths = [ROOT / name for name in listed.stdout.splitlines() if "/booklet/" not in name]
    return sorted(path for path in paths if path.exists())


def _prose(path: Path) -> str:
    """The text without its code blocks."""
    return FENCE.sub("", path.read_text(encoding="utf-8"))


def _anchors(path: Path) -> set[str]:
    """The anchors GitHub gives the headings."""
    anchors: set[str] = set()
    for heading in re.findall(r"^#{1,6} (.+)$", _prose(path), re.MULTILINE):
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading.strip().lower())
        slug = re.sub(r"[^\w\- ]", "", text).replace(" ", "-")
        repeats = sum(
            anchor == slug or re.fullmatch(rf"{re.escape(slug)}-\d+", anchor) is not None for anchor in anchors
        )
        anchors.add(f"{slug}-{repeats}" if repeats else slug)
    return anchors


def _header(path: Path) -> dict[str, str]:
    """The rows of the table under an RFC's title."""
    return dict(
        re.findall(r"^\| \*\*(.+?)\*\* \| (.+) \|$", path.read_text(encoding="utf-8").split("\n## ")[0], re.MULTILINE)
    )


def _rfcs() -> list[Path]:
    return sorted(path for path in RFCS.rglob("*.md") if path != RFCS / "README.md")


@pytest.mark.parametrize("path", _documents(), ids=lambda path: str(path.relative_to(ROOT)))
def test_relative_links_resolve(path: Path) -> None:
    broken = []
    for link in LINK.findall(_prose(path)):
        if re.match(r"[a-z]+:", link):
            continue
        name, _, anchor = link.partition("#")
        target = (path.parent / name).resolve() if name else path
        if not target.exists() or (anchor and target.suffix == ".md" and anchor not in _anchors(target)):
            broken.append(link)
    assert not broken


@pytest.mark.parametrize("path", _rfcs(), ids=lambda path: path.stem)
def test_rfc_header_is_complete_and_fits_its_folder(path: Path) -> None:
    header = _header(path)
    state = header["State"].strip("*")
    assert state in (CLOSED_STATES if path.parent == ARCHIVE else OPEN_STATES)
    assert re.fullmatch(r"\d+\.\d+", header["Version"])
    assert header["Version"].startswith("0.") or state != "DRAFT"
    assert date.fromisoformat(header["Created"]) <= date.fromisoformat(header["Updated"])
    required = {**CLOSED_STATES, "DEFERRED": "Reason"}.get(state)
    assert required is None or header.get(required)


def test_rfc_index_lists_every_rfc_with_its_state() -> None:
    index = (RFCS / "README.md").read_text(encoding="utf-8")
    listed = dict(re.findall(r"^\| \[`.+?`\]\((.+?)\) \| ([A-Z]+) \|", index, re.MULTILINE))
    assert listed == {str(path.relative_to(RFCS)): _header(path)["State"].strip("*") for path in _rfcs()}


@pytest.mark.parametrize("name", ["design", "guide"])
def test_index_lists_every_document(name: str) -> None:
    folder = ROOT / "docs" / name
    listed = set(
        re.findall(r"^\| \[`.+?`\]\((.+?)\)", (folder / "README.md").read_text(encoding="utf-8"), re.MULTILINE)
    )
    assert listed == {path.name for path in folder.glob("*.md")} - {"README.md"}


def test_reference_lists_every_command() -> None:
    app = make_app(PROJECT)
    commands = {command.name for command in app.registered_commands} | {group.name for group in app.registered_groups}
    reference = (ROOT / "docs" / "reference" / "cli.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (`.+?`(?:, `.+?`)*) \|", reference, re.MULTILINE)
    listed = {name for row in rows for name in re.findall(r"`([a-z-]+)", row)}
    assert listed == commands | {"init"}  # `init` needs no project, so the app doesn't have it


def test_reference_lists_every_environment_variable() -> None:
    sources = "".join(path.read_text(encoding="utf-8") for path in (ROOT / "src").rglob("*.py"))
    used = set(re.findall(r"(?<!_)CADDER_[A-Z_]+", sources))
    reference = (ROOT / "docs" / "reference" / "environment.md").read_text(encoding="utf-8")
    assert used - set(re.findall(r"`(CADDER_[A-Z_]+)`", reference)) == set()
