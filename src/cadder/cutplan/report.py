"""A cut plan as text, CSV and plain data (the JSON the studio will read, RFC cutplan §6a).

Every function returns a string or a dict: writing files is the caller's (:func:`write_cut_plan`).
"""

import csv
import io
import json
from collections.abc import Callable
from pathlib import Path

from cadder.cutplan.plan import Bar, CutPlan, GroupPlan

#: bumped when the data of :func:`plan_dict` changes in a way a client must know about
SCHEMA = 1


def mm(value: float) -> str:
    """A length with at most two decimals: ``600``, ``12.5``."""
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _percent(part: float, whole: float) -> str:
    return f"{100 * part / whole:.1f} %" if whole else "-"


def group_totals(group: GroupPlan) -> dict[str, float]:
    """What the group's bars are made of, in mm: ``bought``, ``pieces``, ``kerf``, ``kept`` (offcuts
    long enough to keep) and ``waste`` (trimmed ends and short remainders)."""
    totals = {"bought": 0.0, "pieces": 0.0, "kerf": 0.0, "kept": 0.0, "waste": 0.0}
    for bar, count in group.boards:
        totals["bought"] += count * bar.size.length_mm
        totals["pieces"] += count * bar.pieces_mm
        totals["kerf"] += count * bar.kerf_total_mm
        totals["kept"] += count * (bar.offcut_mm if bar.reusable else 0)
        totals["waste"] += count * bar.waste_mm
    return totals


def shares(group: GroupPlan) -> str:
    """``"pieces 91.2 %, kerf 1.1 %, kept offcuts 0.0 %, waste 7.7 %"``: of the length bought."""
    totals = group_totals(group)
    bought = totals["bought"]
    return (
        f"pieces {_percent(totals['pieces'], bought)}, kerf {_percent(totals['kerf'], bought)}, "
        f"kept offcuts {_percent(totals['kept'], bought)}, waste {_percent(totals['waste'], bought)}"
    )


def plan_text(plan: CutPlan) -> str:
    """The plan as text: what to buy, then each group's bars, what is wrong, what was left out."""
    lines = [f"Cut plan{f' for {plan.name}' if plan.name else ''}"]
    if plan.groups:
        lines += ["", "Buy:"]
        for line in plan.purchase():
            price = "" if line.price is None else f", {mm(line.price)} each, {mm(line.cost or 0)} in all"
            title = line.stock + (f" ({line.material})" if line.material else "")
            lines.append(f"  {line.count} × {mm(line.size_mm)} mm  {title}{price}")
        if plan.total_cost is not None:
            lines.append(f"  Total {mm(plan.total_cost)}")
    for group in plan.groups:
        bars = f"{group.bar_count} bar{'s' if group.bar_count != 1 else ''}"
        lines += ["", f"{group.title}: {bars}, kerf {mm(group.spec.kerf_mm)} mm", f"  {shares(group)}"]
        lines += [_bar_line(bar, count) for bar, count in group.boards]
    if plan.problems:
        lines += ["", "Problems:", *(f"  {problem}" for problem in plan.problems)]
    if plan.notes:
        lines += ["", "Notes:", *(f"  {note}" for note in plan.notes)]
    return "\n".join(lines) + "\n"


def _bar_line(bar: Bar, count: int) -> str:
    pieces = " + ".join(f"{placement.label}:{mm(placement.length_mm)}" for placement in bar.placements)
    leftover = f"{'keep' if bar.reusable else 'waste'} {mm(bar.offcut_mm)}"
    return f"  {count:>3} × {mm(bar.size.length_mm)}: {pieces}  ({leftover})"


def plan_csv(plan: CutPlan) -> str:
    """The purchase list as CSV: stock, material, size_mm, count, price, cost."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["stock", "material", "size_mm", "count", "price", "cost"])
    for line in plan.purchase():
        price = "" if line.price is None else mm(line.price)
        cost = "" if line.cost is None else mm(line.cost)
        writer.writerow([line.stock, line.material, mm(line.size_mm), line.count, price, cost])
    return buffer.getvalue()


def plan_dict(plan: CutPlan, part_id: Callable[[str], str] = lambda name: name) -> dict[str, object]:
    """The plan as plain data, millimeters: all a client needs to draw the bars. ``part_id`` turns
    a part's name into the id the client knows it by (the studio's)."""
    return {
        "schema": SCHEMA,
        "name": plan.name,
        "problems": list(plan.problems),
        "notes": list(plan.notes),
        "total_cost": plan.total_cost,
        "parts": [
            {
                "label": line.label,
                "part": part_id(line.part),
                "name": line.part,
                "stock": line.stock,
                "material": line.material,
                "length_mm": line.length_mm,
                "count": line.count,
            }
            for line in plan.parts
        ],
        "purchase": [
            {
                "stock": line.stock,
                "material": line.material,
                "size_mm": line.size_mm,
                "count": line.count,
                "price": line.price,
                "cost": line.cost,
            }
            for line in plan.purchase()
        ],
        "groups": [_group_dict(group, part_id) for group in plan.groups],
    }


def _group_dict(group: GroupPlan, part_id: Callable[[str], str]) -> dict[str, object]:
    return {
        "kind": "bar",
        "stock": group.stock,
        "material": group.material,
        "kerf_mm": group.spec.kerf_mm,
        "trim_mm": group.spec.trim_mm,
        "totals_mm": group_totals(group),
        "boards": [
            {
                "count": count,
                "length_mm": bar.size.length_mm,
                "price": bar.size.price,
                "trim_mm": bar.trim_mm,
                "pieces": [
                    {
                        "label": placement.label,
                        "part": part_id(placement.part),
                        "start_mm": placement.start_mm,
                        "length_mm": placement.length_mm,
                    }
                    for placement in bar.placements
                ],
                "cuts": [{"number": cut.number, "at_mm": cut.at_mm} for cut in bar.cuts],
                "offcut_mm": bar.offcut_mm,
                "reusable": bar.reusable,
            }
            for bar, count in group.boards
        ],
    }


def write_cut_plan(plan: CutPlan, out_dir: Path, name: str, pdf: bytes | None = None) -> list[Path]:
    """Write ``<name>.txt``, ``.csv``, ``.json`` (and ``.pdf``, from ``pdf``) into ``out_dir``;
    returns the paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    contents: dict[str, str | bytes] = {
        f"{name}.txt": plan_text(plan),
        f"{name}.csv": plan_csv(plan),
        f"{name}.json": json.dumps(plan_dict(plan), indent=2, ensure_ascii=False) + "\n",
    }
    if pdf is not None:
        contents[f"{name}.pdf"] = pdf
    written = []
    for filename, content in contents.items():
        path = out_dir / filename
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content)
        written.append(path)
    return written
