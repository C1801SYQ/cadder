"""Cut plans: how much stock a project needs and how to cut it (RFC ``docs/rfc/cutplan.md``).

This package holds what the command line and the studio share: it computes and renders to text
and bytes, and does no I/O of its own.

* :mod:`~cadder.cutplan.spec`: the stock catalog (:class:`SheetSpec`, :class:`BarSpec`), registered
  in ``Project.stock`` under the name the cut list gives the stock, found by :func:`find_spec`.
* :mod:`~cadder.cutplan.bars`: the one-dimensional packer.
* :mod:`~cadder.cutplan.plan`: :func:`plan` turns the cut list's rows into a :class:`CutPlan`.
* :mod:`~cadder.cutplan.report`: the plan as text, CSV and plain data (``plan_dict``, the studio's JSON).
* :mod:`~cadder.cutplan.draw`: the plan as a PDF.

So far it plans bar stock; sheets come next (the RFC's phase 2)::

    rows = cut_list(assembly.model())
    cut_plan = plan(rows, project.stock(), name=assembly.name)
    print(plan_text(cut_plan))
"""

from cadder.cutplan.draw import PAPERS, bar_svg, plan_pages, plan_pdf
from cadder.cutplan.plan import Bar, CutPlan, GroupPlan, PlanOptions, PurchaseLine, plan
from cadder.cutplan.report import plan_csv, plan_dict, plan_text, write_cut_plan
from cadder.cutplan.spec import BarLength, BarSpec, SheetSize, SheetSpec, StockSpec, find_spec

__all__ = [
    "PAPERS",
    "Bar",
    "BarLength",
    "BarSpec",
    "CutPlan",
    "GroupPlan",
    "PlanOptions",
    "PurchaseLine",
    "SheetSize",
    "SheetSpec",
    "StockSpec",
    "bar_svg",
    "find_spec",
    "plan",
    "plan_csv",
    "plan_dict",
    "plan_pages",
    "plan_pdf",
    "plan_text",
    "write_cut_plan",
]
