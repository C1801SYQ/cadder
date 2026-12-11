"""Spike: a minimal OpenSCAD-style facade on build123d (OCCT), with face colours kept through booleans."""

import math

import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.collections import List_TopoDS_Shape as TopTools_ListOfShape
from build123d import (
    Align, Axis, Box, Circle, Cone, Cylinder, Location, Plane, Polygon, Pos, Rectangle, Shape,
    Solid as BSolid, Sphere, Vector, extrude, make_hull, offset as b_offset, Compound, Face, Wire,
)
from build123d import import_svg
from OCP.gp import gp_GTrsf, gp_Mat, gp_XYZ, gp_Trsf
from OCP.BRepBuilderAPI import BRepBuilderAPI_GTransform, BRepBuilderAPI_Transform

BOTTOM = (Align.CENTER, Align.CENTER, Align.MIN)
MIN3 = (Align.MIN, Align.MIN, Align.MIN)


def _hc(face):
    w = getattr(face, 'wrapped', face)
    return hash(w)


class Solid:
    """A 2D (Face/Sketch) or 3D shape plus a colour per face (``colors``: hash → rgba)."""

    def __init__(self, shape, colors=None, default=None):
        self.shape = shape
        self.colors = dict(colors or {})
        self.default = default

    # --- transforms
    def _moved(self, loc_or_fn):
        shape = self.shape.moved(loc_or_fn) if isinstance(loc_or_fn, Location) else loc_or_fn(self.shape)
        # moved() keeps TShapes: faces' hashes change with location, so remap by face order
        old, new = self.shape.faces(), shape.faces()
        colors = {_hc(n): self.colors[_hc(o)] for o, n in zip(old, new) if _hc(o) in self.colors}
        return Solid(shape, colors, self.default)

    def translate(self, v):
        v = list(v) + [0] * (3 - len(v))
        return self._moved(Location(Vector(*v)))

    def rotate(self, v):
        x, y, z = (list(v) + [0, 0, 0])[:3]
        loc = Location((0, 0, 0), (0, 0, 1), z) * Location((0, 0, 0), (0, 1, 0), y) * Location((0, 0, 0), (1, 0, 0), x)
        return self._moved(loc)

    def mirror(self, v):
        n = np.asarray(v, float)
        n /= np.linalg.norm(n)
        m = np.eye(4)
        m[:3, :3] -= 2 * np.outer(n, n)
        return self.align(m)

    def align(self, mat):
        m = np.asarray(mat, float)
        t = gp_GTrsf()
        t.SetVectorialPart(gp_Mat(*m[:3, :3].ravel()))
        t.SetTranslationPart(gp_XYZ(*m[:3, 3]))
        det = np.linalg.det(m[:3, :3])
        # BRepBuilderAPI_Transform (gp_Trsf) handles rotation+translation+mirror (det -1) exactly
        trsf = gp_Trsf()
        if det < 0:
            # mirror = point-reflection composed with a proper rotation: -R' with R' = -R
            trsf.SetValues(*m[:3, :4].ravel())  # accepts a general orthogonal matrix incl. det<0
        else:
            trsf.SetValues(*m[:3, :4].ravel())
        old = self.shape.faces()
        res = BRepBuilderAPI_Transform(self.shape.wrapped, trsf, True)  # copy
        shape = Shape.cast(res.Shape())
        modified = {}
        new = shape.faces()
        colors = {_hc(n): self.colors[_hc(o)] for o, n in zip(old, new) if _hc(o) in self.colors}
        return Solid(shape, colors, self.default)

    def offset(self, delta=None, r=None, chamfer=False):
        from build123d import Kind
        d = delta if delta is not None else r
        face = self.shape.faces()[0]
        kind = Kind.INTERSECTION if delta is not None else Kind.ARC
        res = Face(face.outer_wire().offset_2d(d, kind=kind))
        if chamfer:  # spike: right-angle corners only; OpenSCAD cuts at distance delta from the vertex
            c = d * (2 - math.sqrt(2)); res = res.chamfer_2d(c, c, res.vertices())
        return Solid(res)

    def color(self, c):
        rgba = _rgba(c)
        return Solid(self.shape, {_hc(f): rgba for f in self.shape.faces()}, rgba)

    # --- booleans with colour history
    def _bool(self, op, other):
        others = other if isinstance(other, (list, tuple)) else [other]
        return self._boolN(op, others)

    def _boolN(self, op, others):
        algo = op()
        a, b = TopTools_ListOfShape(), TopTools_ListOfShape()
        a.Append(self.shape.wrapped)
        for o in others:
            b.Append(o.shape.wrapped)
        algo.SetArguments(a)
        algo.SetTools(b)
        algo.SetRunParallel(True)
        algo.Build()
        if not algo.IsDone():
            raise RuntimeError("boolean failed")
        shape = Shape.cast(algo.Shape())
        colors = {}
        for src in (self, *others):
            for f in src.shape.faces():
                col = src.colors.get(_hc(f))
                if col is None or algo.IsDeleted(f.wrapped):
                    continue
                mods = algo.Modified(f.wrapped)
                if mods.Size() == 0:
                    colors[_hc(f)] = col
                for g in mods:
                    colors[_hc(g)] = col
        default = self.default or next((o.default for o in others if o.default), None) or _DEFAULT
        for f in shape.faces():
            colors.setdefault(_hc(f), default)
        return Solid(shape, colors, self.default)

    def __or__(self, o):
        return self._bool(BRepAlgoAPI_Fuse, o) if self.is3d else Solid(self.shape.fuse(*(x.shape for x in _l(o))))

    __add__ = __or__

    def __sub__(self, o):
        return self._bool(BRepAlgoAPI_Cut, o) if self.is3d else Solid(self.shape.cut(*(x.shape for x in _l(o))))

    def __and__(self, o):
        return self._bool(BRepAlgoAPI_Common, o) if self.is3d else Solid(self.shape.intersect(*(x.shape for x in _l(o))))

    @property
    def is3d(self):
        return bool(self.shape.solids())

    # --- output
    def mesh(self, triangulate=True, color=False, tol=0.05):
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.BRep import BRep_Tool
        from OCP.TopLoc import TopLoc_Location
        BRepMesh_IncrementalMesh(self.shape.wrapped, tol, False, 0.2, True)
        verts, tris, cols = [], [], []
        for f in self.shape.faces():
            loc = TopLoc_Location()
            tri = BRep_Tool.Triangulation_s(f.wrapped, loc)
            if tri is None:
                continue
            tr = loc.Transformation()
            base = len(verts)
            for k in range(1, tri.NbNodes() + 1):
                p = tri.Node(k).Transformed(tr)
                verts.append((p.X(), p.Y(), p.Z()))
            rev = f.wrapped.Orientation().name == "TopAbs_REVERSED" if hasattr(f.wrapped.Orientation(), "name") else False
            col = self.colors.get(_hc(f), _DEFAULT)
            for k in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(k).Get()
                tris.append((base + a - 1, base + c - 1, base + b - 1) if rev else (base + a - 1, base + b - 1, base + c - 1))
                cols.append(col)
        return (verts, tris, cols) if color else (verts, tris)

    @property
    def volume(self):
        return self.shape.volume


_DEFAULT = (0.8, 0.8, 0.8, 1.0)
_NAMED = {"silver": (0.75, 0.75, 0.75, 1), "red": (1, 0, 0, 1), "blue": (0, 0, 1, 1)}


def _rgba(c):
    if isinstance(c, str):
        if c.lower() in _NAMED:
            return _NAMED[c.lower()]
        c = c.lstrip("#")
        return tuple(int(c[i : i + 2], 16) / 255 for i in (0, 2, 4)) + (1.0,)
    return tuple(c)


def _l(o):
    return o if isinstance(o, (list, tuple)) else [o]


def cube(size, center=False):
    sx, sy, sz = size
    return Solid(Box(sx, sy, sz, align=(Align.CENTER,) * 3 if center else MIN3).solid() if False else
                 Box(sx, sy, sz, align=(Align.CENTER,) * 3 if center else MIN3))


def cylinder(h, d=None, r=None, d1=None, d2=None, center=False, fn=None):
    align = (Align.CENTER, Align.CENTER, Align.CENTER if center else Align.MIN)
    if d1 is not None or d2 is not None:
        r1, r2 = (d1 or 0) / 2, (d2 or 0) / 2
        return Solid(Cone(r1, r2, h, align=align))
    rad = r if r is not None else d / 2
    return Solid(Cylinder(rad, h, align=align))


def sphere(r=None, d=None, fn=None):
    return Solid(Sphere(r if r is not None else d / 2))


def square(size, center=False):
    sx, sy = (size, size) if isinstance(size, (int, float)) else size
    return Solid(Rectangle(sx, sy, align=(Align.CENTER,) * 2 if center else (Align.MIN, Align.MIN)))


def circle(r=None, d=None, fn=None):
    return Solid(Circle(r if r is not None else d / 2))


def polygon(points):
    return Solid(Polygon(*points, align=None))


def linear_extrude(sketch, height, center=False):
    faces = sketch.shape.faces() if hasattr(sketch.shape, "faces") else [sketch.shape]
    solids = [extrude(f, amount=height) for f in faces]
    sol = solids[0] if len(solids) == 1 else Compound(solids)
    s = Solid(sol)
    return s.translate([0, 0, -height / 2]) if center else s


def hull2d(*shapes):
    pts = [e for s in shapes for e in s.shape.edges()]
    return Solid(Face(make_hull(pts)))


def export_step(solids, path):
    from build123d import export_step as ex
    comp = Compound([s.shape for s in solids])
    ex(comp, path)
