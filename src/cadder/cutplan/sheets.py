"""Two-dimensional packing: rectangles cut from sheets by guillotine cuts (RFC cutplan §4.2).

Lengths are whole units of 0.01 mm (:func:`cadder.cutplan.bars.units`). The kerf is built in the
usual exact way: every piece, and the sheet's usable area, is made larger by one kerf, so that
the pieces tile the sheet with no gap and the kerf of a cut is the strip at the end of the piece
before it. (A piece's real size is its box minus a kerf; the sheet's edge needs no cut there.)

:func:`pack_sheets` packs boxes into as few sheets as its search finds, by free-rectangle
guillotine placement: where a piece goes, and which way the free space is split after it, are
tried in all combinations and in seeded random ones. Every split is a full-length cut, so the
result can be cut on a table saw or a panel saw; :func:`cut_tree` reads those cuts back from the
placements, in the order to make them: breadth first, the cuts along the sheet's length (rips)
before the crosscuts.
"""

import random
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass

Rect = tuple[int, int, int, int]  #: x, y, width (along x), height (along y)
Item = tuple[int, int, bool]  #: the extents along x and y it is cut in, and whether it may be turned 90°


@dataclass(frozen=True)
class Box:
    """A packed item: its box (the item and a kerf) at ``x``, ``y``; ``turned``: 90° from its item's extents."""

    index: int
    x: int
    y: int
    width: int
    height: int
    turned: bool

    @property
    def rect(self) -> Rect:
        """The box as a rectangle."""
        return self.x, self.y, self.width, self.height


@dataclass(frozen=True)
class CutNode:
    """A guillotine cut: along the line ``x = at`` (``axis`` "x": across the length, a crosscut) or
    ``y = at`` (``axis`` "y": along the length, a rip) through the whole of ``region``, which it
    divides. ``at`` is the far edge of the box of what lies before it (the kerf is just before)."""

    number: int
    axis: str
    at: int
    region: Rect


def pack_sheets(items: Sequence[Item], region: tuple[int, int], effort: int = 100, seed: int = 0) -> list[list[Box]]:
    """The items packed into as few ``region`` (width, height) sheets as the search finds, then with
    the fewest cuts (rips first), then with the free space gathered on few sheets; per sheet, its boxes.
    ``effort`` is the number of seeded random placements tried after the fixed ones."""
    width, height = region
    for item_width, item_height, may_turn in items:
        if not _fits(item_width, item_height, may_turn, width, height):
            raise ValueError("an item is larger than the sheet")
    if not items:
        return []
    decreasing = [_decreasing(items, measure) for measure in _MEASURES]
    best: list[list[Box]] | None = None
    best_key: tuple[int, int, int, int] | None = None
    candidates = [(order, place, split) for place in _PLACES for split in _SPLITS for order in decreasing]
    generator = random.Random(seed)
    for _ in range(effort):
        order = list(generator.choice(decreasing))
        for _ in range(max(1, len(order) // 6)):
            first = generator.randrange(len(order))
            second = min(len(order) - 1, first + generator.randrange(1, 4))
            order[first], order[second] = order[second], order[first]
        candidates.append((order, generator.choice(_PLACES), generator.choice(_SPLITS)))
    for order, place, split in candidates:
        found = _run(items, width, height, order, place, split)
        key = _key(found, width, height, best_key)
        if key is not None and (best_key is None or key < best_key):
            best, best_key = found, key
    assert best is not None
    return best


def _fits(item_width: int, item_height: int, may_turn: bool, width: int, height: int) -> bool:
    return (item_width <= width and item_height <= height) or (
        may_turn and item_height <= width and item_width <= height
    )


def _key(
    sheets: Sequence[Sequence[Box]], width: int, height: int, bound: tuple[int, int, int, int] | None
) -> tuple[int, int, int, int] | None:
    """Smaller is better: the sheets, the cuts, the sheets that start with a crosscut instead of a
    rip, then the free space gathered on few sheets (the sum of the squares of what is used).
    ``None`` if it cannot beat ``bound``, which spares the cuts' count."""
    if bound is not None and len(sheets) > bound[0]:
        return None
    trees = [cut_tree((0, 0, width, height), boxes)[0] for boxes in sheets]
    crosscut_first = sum(1 for cuts in trees if cuts and cuts[0].axis == "x")
    used = sum(sum(box.width * box.height for box in boxes) ** 2 for boxes in sheets)
    return len(sheets), sum(len(cuts) for cuts in trees), crosscut_first, -used


# --- how pieces are placed -------------------------------------------------------------------


def _decreasing(items: Sequence[Item], measure: Callable[[Item], int]) -> list[int]:
    """The items' indices, the largest by ``measure`` first."""
    return sorted(range(len(items)), key=lambda index: (-measure(items[index]), index))


def _area(item: Item) -> int:
    return item[0] * item[1]


def _longer_side(item: Item) -> int:
    return max(item[0], item[1])


def _shorter_side(item: Item) -> int:
    return min(item[0], item[1])


def _perimeter(item: Item) -> int:
    return item[0] + item[1]


_MEASURES: tuple[Callable[[Item], int], ...] = (_area, _longer_side, _shorter_side, _perimeter)

Score = Callable[[int, int, int, int], tuple[int, int]]


def _best_short_side(free_width: int, free_height: int, width: int, height: int) -> tuple[int, int]:
    left = sorted((free_width - width, free_height - height))
    return left[0], left[1]


def _best_long_side(free_width: int, free_height: int, width: int, height: int) -> tuple[int, int]:
    left = sorted((free_width - width, free_height - height))
    return left[1], left[0]


def _best_area(free_width: int, free_height: int, width: int, height: int) -> tuple[int, int]:
    return free_width * free_height - width * height, min(free_width - width, free_height - height)


_PLACES: tuple[Score, ...] = (_best_short_side, _best_long_side, _best_area)
#: how the free rectangle is split around a placed box: always by a cut across (H: the box's top
#: edge, a rip), always by a cut up (V), by the shorter or the longer leftover axis, or so that
#: the larger of the two new rectangles is as large as possible
_SPLITS = ("H", "V", "SLAS", "LLAS", "MAXAS")


def _split(free: Rect, width: int, height: int, rule: str) -> list[Rect]:
    """The free rectangle around a box of ``width`` × ``height`` in its lower left corner: two
    rectangles (the ones that are not empty) divided by a full-length cut."""
    free_x, free_y, free_width, free_height = free
    left_width, left_height = free_width - width, free_height - height
    across = [(free_x + width, free_y, left_width, height), (free_x, free_y + height, free_width, left_height)]
    up = [(free_x + width, free_y, left_width, free_height), (free_x, free_y + height, width, left_height)]
    if rule == "H":
        chosen = across
    elif rule == "V":
        chosen = up
    elif rule == "SLAS":
        chosen = across if left_width < left_height else up
    elif rule == "LLAS":
        chosen = across if left_width >= left_height else up
    else:  # MAXAS
        chosen = across if max(r[2] * r[3] for r in across) >= max(r[2] * r[3] for r in up) else up
    return [rect for rect in chosen if rect[2] > 0 and rect[3] > 0]


@dataclass
class _Open:
    """A sheet being filled: its free rectangles and the boxes on it."""

    free: list[Rect]
    boxes: list[Box]


def _run(
    items: Sequence[Item], width: int, height: int, order: Sequence[int], place: Score, rule: str
) -> list[list[Box]]:
    """One pass: the items in ``order``, each in the best free rectangle of any open sheet (a new
    sheet if none holds it)."""
    sheets: list[_Open] = []
    for index in order:
        item_width, item_height, may_turn = items[index]
        turns = [(item_width, item_height, False)]
        if may_turn and item_width != item_height:
            turns.append((item_height, item_width, True))
        found = _best_spot(sheets, turns, place)
        if found is None:
            sheets.append(_Open([(0, 0, width, height)], []))
            found = _best_spot(sheets[-1:], turns, place, offset=len(sheets) - 1)
        assert found is not None  # the item fits an empty sheet
        _, sheet_index, free_index, box_width, box_height, turned = found
        sheet = sheets[sheet_index]
        free = sheet.free.pop(free_index)
        sheet.boxes.append(Box(index, free[0], free[1], box_width, box_height, turned))
        sheet.free.extend(_split(free, box_width, box_height, rule))
    return [sheet.boxes for sheet in sheets]


def _best_spot(
    sheets: Sequence[_Open], turns: Sequence[tuple[int, int, bool]], place: Score, offset: int = 0
) -> tuple[tuple[int, ...], int, int, int, int, bool] | None:
    best = None
    for sheet_number, sheet in enumerate(sheets, offset):
        for free_index, (free_x, free_y, free_width, free_height) in enumerate(sheet.free):
            for box_width, box_height, turned in turns:
                if box_width <= free_width and box_height <= free_height:
                    score = (*place(free_width, free_height, box_width, box_height), sheet_number, free_y, free_x)
                    if best is None or score < best[0]:
                        best = (score, sheet_number, free_index, box_width, box_height, turned)
    return best


# --- the cuts --------------------------------------------------------------------------------


def cut_tree(region: Rect, boxes: Sequence[Box]) -> tuple[list[CutNode], list[Rect]]:
    """The cuts that separate the boxes of a sheet and the free rectangles that are left, from the
    guillotine placement. Numbered in the order to make them: breadth first, along the length
    (rips, cuts ``y = at``) before across it where both are possible. Raises ``ValueError`` if
    the boxes cannot be separated by full cuts (no packer here makes that)."""
    queue: deque[tuple[Rect, list[Box], int]] = deque([(region, list(boxes), 0)])
    cuts: list[CutNode] = []
    free: list[Rect] = []
    while queue:
        rect, inside, depth = queue.popleft()
        if not inside:
            free.append(rect)
            continue
        if len(inside) == 1 and inside[0].rect == rect:
            continue
        axes = ("y", "x") if depth % 2 == 0 else ("x", "y")
        for axis in axes:
            at = _cut_position(rect, inside, axis)
            if at is not None:
                break
        else:
            raise ValueError("the boxes cannot be separated by cuts through the whole sheet")
        cuts.append(CutNode(len(cuts) + 1, axis, at, rect))
        x, y, width, height = rect
        if axis == "y":
            low = [box for box in inside if box.y + box.height <= at]
            high = [box for box in inside if box.y >= at]
            queue.append(((x, y, width, at - y), low, depth + 1))
            queue.append(((x, at, width, y + height - at), high, depth + 1))
        else:
            low = [box for box in inside if box.x + box.width <= at]
            high = [box for box in inside if box.x >= at]
            queue.append(((x, y, at - x, height), low, depth + 1))
            queue.append(((at, y, x + width - at, height), high, depth + 1))
    return cuts, free


def _cut_position(rect: Rect, inside: Sequence[Box], axis: str) -> int | None:
    """The lowest line inside ``rect`` that is the edge of a box and crosses none, or ``None``."""
    x, y, width, height = rect
    if axis == "y":
        lows, highs, start, end = [b.y for b in inside], [b.y + b.height for b in inside], y, y + height
    else:
        lows, highs, start, end = [b.x for b in inside], [b.x + b.width for b in inside], x, x + width
    for at in sorted({*lows, *highs}):
        if start < at < end and not any(low < at < high for low, high in zip(lows, highs, strict=True)):
            return at
    return None
