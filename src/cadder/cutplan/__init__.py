"""Cut plans: how much stock a project needs and how to cut it (RFC ``docs/rfc/cutplan.md``).

This package holds what the command line and the studio share: it computes and renders to text
and bytes, and does no I/O of its own. So far (phase 0) it has the stock catalog: what stock is
sold in (:class:`SheetSpec`, :class:`BarSpec`), registered in ``Project.stock`` under the name
the cut list gives it, found by :func:`find_spec`.
"""

from cadder.cutplan.spec import BarLength, BarSpec, SheetSize, SheetSpec, StockSpec, find_spec

__all__ = ["BarLength", "BarSpec", "SheetSize", "SheetSpec", "StockSpec", "find_spec"]
