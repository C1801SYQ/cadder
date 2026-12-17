"""The cut plan: its data model and the planner (RFC cutplan §5).

:func:`plan` takes the cut list's rows and the project's stock catalog and returns a
:class:`CutPlan`: per group of stock, the bars (so far; sheets come later) with their pieces and
cuts, what to buy, and what could not be planned (``problems``). It does no I/O: the text, CSV,
JSON and PDF are made from the plan by :mod:`cadder.cutplan.report` and :mod:`cadder.cutplan.draw`.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from cadder.cutlist import CutRow
from cadder.cutplan.bars import UNIT, pack, units
from cadder.cutplan.spec import BarLength, BarSpec, SheetSpec, StockSpec, find_spec


@dataclass(frozen=True)
class PlanOptions:
    """What the caller may change about a plan."""

    kerf_mm: float | None = None  #: replaces every spec's kerf
    seed: int = 0
    effort: int = 100  #: restarts of the search (not a time: the plan must not depend on the machine)
    default_bar_mm: float | None = None  #: the length of bars for bar stock without a spec


@dataclass(frozen=True)
class PartLine:
    """A part on the cut list, as the drawings number it."""

    label: int
    part: str
    stock: str
    material: str
    length_mm: float
    count: int


@dataclass(frozen=True)
class Placement:
    """A piece on a bar: from ``start_mm`` (from the bar's left end) for ``length_mm``."""

    label: int
    part: str
    start_mm: float
    length_mm: float


@dataclass(frozen=True)
class Cut:
    """A cut, ``at_mm`` from the bar's left end (the end of the piece: saw on the waste side)."""

    number: int
    at_mm: float


@dataclass(frozen=True)
class Bar:
    """One bar and what is cut from it."""

    size: BarLength
    trim_mm: float  #: taken off each end
    kerf_mm: float
    placements: tuple[Placement, ...]
    cuts: tuple[Cut, ...]
    offcut_mm: float  #: what is left after the last cut
    reusable: bool  #: the offcut is long enough to keep

    @property
    def pieces_mm(self) -> float:
        """The length of the pieces."""
        return sum(placement.length_mm for placement in self.placements)

    @property
    def kerf_total_mm(self) -> float:
        """What the cuts took away (the last one, of an offcut shorter than a kerf, took less)."""
        return self.size.length_mm - 2 * self.trim_mm - self.pieces_mm - self.offcut_mm

    @property
    def waste_mm(self) -> float:
        """What is neither a piece, a kept offcut nor kerf: the trimmed ends and a short remainder."""
        return 2 * self.trim_mm + (0 if self.reusable else self.offcut_mm)


@dataclass(frozen=True)
class GroupPlan:
    """The bars of one stock (and material): ``(bar, how many identical)``."""

    stock: str
    material: str
    spec: BarSpec
    boards: tuple[tuple[Bar, int], ...]

    @property
    def title(self) -> str:
        """``"Square tube 20×20×2 (S235)"``, as the cut list prints it."""
        return self.stock + (f" ({self.material})" if self.material else "")

    @property
    def bar_count(self) -> int:
        """How many bars are bought."""
        return sum(count for _, count in self.boards)


@dataclass(frozen=True)
class PurchaseLine:
    """Stock to buy: ``count`` bars of ``size_mm``."""

    stock: str
    material: str
    size_mm: float
    count: int
    price: float | None  #: of one

    @property
    def cost(self) -> float | None:
        """``count × price``, if there is a price."""
        return None if self.price is None else self.count * self.price


@dataclass(frozen=True)
class CutPlan:
    """What to buy and how to cut it. ``problems`` are what could not be planned (no spec for a
    stock, a piece longer than every bar); ``notes`` are what was left out on purpose."""

    name: str
    parts: tuple[PartLine, ...]
    groups: tuple[GroupPlan, ...]
    problems: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    options: PlanOptions = PlanOptions()

    def purchase(self) -> list[PurchaseLine]:
        """The stock to buy, by stock and size."""
        lines = []
        for group in self.groups:
            counts: Counter[BarLength] = Counter()
            for bar, count in group.boards:
                counts[bar.size] += count
            lines += [
                PurchaseLine(group.stock, group.material, size.length_mm, count, size.price)
                for size, count in sorted(counts.items(), key=lambda item: item[0].length_mm)
            ]
        return lines

    @property
    def total_cost(self) -> float | None:
        """The price of everything to buy; ``None`` if some stock has no price."""
        costs = [line.cost for line in self.purchase()]
        return None if not costs or any(cost is None for cost in costs) else sum(c for c in costs if c is not None)


def plan(
    rows: Sequence[CutRow],
    catalog: Mapping[str, StockSpec],
    options: PlanOptions = PlanOptions(),
    name: str = "",
) -> CutPlan:
    """The cut plan of ``rows`` (:func:`cadder.cutlist.cut_list`) from the stock in ``catalog``
    (``Project.stock()``)."""
    labels = {id(row): number for number, row in enumerate(rows, 1)}
    parts = tuple(
        PartLine(labels[id(row)], row.part, row.piece.stock, row.piece.material, row.piece.length_mm, row.count)
        for row in rows
    )
    problems: list[str] = []
    notes: list[str] = []
    groups: list[GroupPlan] = []
    by_group: dict[tuple[str, str], list[CutRow]] = {}
    for row in rows:
        by_group.setdefault(row.group, []).append(row)
    for (stock, material), members in by_group.items():
        title = stock + (f" ({material})" if material else "")
        is_sheet = any(row.piece.width_mm is not None for row in members)
        if is_sheet:
            notes.append(f"{title}: sheet stock is not planned yet")
            continue
        spec = find_spec(catalog, stock, material)
        if spec is None and options.default_bar_mm is not None:
            spec = BarSpec((BarLength(options.default_bar_mm),))
        if spec is None:
            problems.append(
                f'no stock defined for {title}: add it to Project.stock, e.g. "{title}": BarSpec((BarLength(3000),)), '
                "or give --default-bar"
            )
        elif isinstance(spec, SheetSpec):
            problems.append(f"{title}: its stock is sheet, but the parts are cut to length")
        else:
            if options.kerf_mm is not None:
                spec = replace(spec, kerf_mm=options.kerf_mm)
            found = _plan_group(stock, material, spec, members, {labels[id(row)]: row for row in members}, options)
            if isinstance(found, str):
                problems.append(f"{title}: {found}")
            else:
                groups.append(found)
            if any(size.on_hand for size in spec.lengths):
                notes.append(f"{title}: on_hand bars are not used yet")
    return CutPlan(name, parts, tuple(groups), tuple(problems), tuple(notes), options)


def _plan_group(
    stock: str,
    material: str,
    spec: BarSpec,
    rows: Sequence[CutRow],
    by_label: Mapping[int, CutRow],
    options: PlanOptions,
) -> GroupPlan | str:
    """The bars of one stock, or what is wrong with it."""
    kerf, trim = units(spec.kerf_mm), units(spec.trim_mm)
    pieces = [(label, units(row.piece.length_mm)) for label, row in by_label.items() for _ in range(row.count)]
    longest_usable = max(units(size.length_mm) - 2 * trim for size in spec.lengths)
    too_long = sorted({label for label, length in pieces if length > longest_usable})
    if too_long:
        names = ", ".join(f"{by_label[label].part} ({by_label[label].piece.length_mm:g} mm)" for label in too_long)
        return f"{names} longer than the longest bar ({longest_usable / UNIT:g} mm usable)"
    best: list[tuple[BarLength, list[int]]] | None = None
    best_key: tuple[float, int, float] | None = None
    for candidate in sorted(spec.lengths, key=lambda size: size.length_mm):
        capacity = units(candidate.length_mm) - 2 * trim
        if capacity < max(length for _, length in pieces):
            continue
        bins = pack([length + kerf for _, length in pieces], capacity + kerf, options.effort, options.seed)
        bars = [(_smallest_holding(spec, [pieces[i][1] for i in indices], kerf, trim), indices) for indices in bins]
        key = _cost_key(spec, bars)
        if best_key is None or key < best_key:
            best, best_key = bars, key
    assert best is not None  # the longest bar holds the longest piece
    built = [_build_bar(size, [pieces[i] for i in indices], by_label, spec, kerf, trim) for size, indices in best]
    return GroupPlan(stock, material, spec, _collapse(built))


def _smallest_holding(spec: BarSpec, lengths: Sequence[int], kerf: int, trim: int) -> BarLength:
    """The cheapest bar (the shortest if there are no prices) that holds pieces of ``lengths``."""
    needed = sum(lengths) + kerf * (len(lengths) - 1) + 2 * trim
    holding = [size for size in spec.lengths if units(size.length_mm) >= needed]
    return min(holding, key=lambda size: _price(spec, size))


def _price(spec: BarSpec, size: BarLength) -> float:
    """What a bar costs: its price, or its length if some bar has none (so the plan then goes by
    the length bought)."""
    if size.price is not None and all(other.price is not None for other in spec.lengths):
        return size.price
    return size.length_mm


def _cost_key(spec: BarSpec, bars: Sequence[tuple[BarLength, list[int]]]) -> tuple[float, int, float]:
    """Smaller is better: the cost, then the number of bars, then the length bought."""
    return sum(_price(spec, size) for size, _ in bars), len(bars), sum(size.length_mm for size, _ in bars)


def _build_bar(
    size: BarLength,
    pieces: Sequence[tuple[int, int]],
    by_label: Mapping[int, CutRow],
    spec: BarSpec,
    kerf: int,
    trim: int,
) -> Bar:
    """A bar with ``pieces`` (label, length in units) cut from it, longest first."""
    ordered = sorted(pieces, key=lambda piece: (-piece[1], piece[0]))
    usable = units(size.length_mm) - 2 * trim
    placements: list[Placement] = []
    cuts: list[Cut] = []
    position = 0
    for label, length in ordered:
        placements.append(Placement(label, by_label[label].part, (trim + position) / UNIT, length / UNIT))
        position += length
        leftover = usable - position
        if leftover > 0 or len(placements) < len(ordered):  # the last piece of a used-up bar needs no cut
            cuts.append(Cut(len(cuts) + 1, (trim + position) / UNIT))
            position += min(kerf, leftover) if len(placements) == len(ordered) else kerf
    offcut = max(0, usable - position)
    return Bar(
        size,
        trim / UNIT,
        kerf / UNIT,
        tuple(placements),
        tuple(cuts),
        offcut / UNIT,
        offcut / UNIT > spec.min_offcut_mm,
    )


def _collapse(bars: Sequence[Bar]) -> tuple[tuple[Bar, int], ...]:
    """Identical bars (the same length, the same pieces in the same order) as one with a count."""
    counts: Counter[tuple[float, tuple[int, ...]]] = Counter()
    first: dict[tuple[float, tuple[int, ...]], Bar] = {}
    for bar in bars:
        key = (bar.size.length_mm, tuple(placement.label for placement in bar.placements))
        counts[key] += 1
        first.setdefault(key, bar)
    keys = sorted(counts, key=lambda key: (-key[0], key[1]))
    return tuple((first[key], counts[key]) for key in keys)
