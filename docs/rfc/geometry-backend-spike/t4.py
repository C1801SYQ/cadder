import time, numpy as np
from occt_cad import *
from build123d import *
svg="/Users/shahar/Documents/CAD/cadder/src/cadder/hardware/vslot_2020.svg"
f=import_svg(svg)[0]
print("occt svg: area",round(f.area,3),"bbox",f.bounding_box().min.X,f.bounding_box().min.Y,f.bounding_box().max.X,f.bounding_box().max.Y,"holes(inner wires)",len(f.inner_wires()))
beam=extrude(f,amount=100); print("beam volume",round(beam.volume,2), "valid",beam.is_valid)
# --- STEP with face colours and instanced assembly
a=cube([20,20,10]).color("red"); b=cylinder(h=30,d=6,center=True).translate([10,10,5]).color("blue")
part=a-b
sh=part.shape
for fc in sh.faces(): fc.color=Color(*part.colors[hash(fc.wrapped)][:3])
sh.label="plate"
screw=(cylinder(h=5,d=8)|cylinder(h=20,d=5).translate([0,0,-20])); ss=screw.shape; ss.label="screw"; ss.color=Color(0.3,0.3,0.3)
asm=Compound(label="assembly",children=[sh]+[copy_shape if False else ss.moved(Location((i*12,0,0))) for i in range(5)])
t0=time.perf_counter(); export_step(asm,"/tmp/_asm.step"); print("step written",f"{time.perf_counter()-t0:.3f}s")
back=import_step("/tmp/_asm.step")
print("readback: solids",len(back.solids()),"labels",[c.label for c in back.children][:3],"volume",round(back.volume,2),"expected",round(sh.volume+5*ss.volume,2))
cols=[tuple(round(x,2) for x in tuple(fc.color)[:3]) if fc.color else None for s0 in back.solids()[:1] for fc in s0.faces()]
from collections import Counter; print("face colours after roundtrip (plate):",Counter(cols))
import os; txt=open("/tmp/_asm.step").read(); print("step bytes",len(txt),"| MANIFOLD_SOLID_BREP:",txt.count("MANIFOLD_SOLID_BREP"),"| CYLINDRICAL_SURFACE:",txt.count("CYLINDRICAL_SURFACE"),"| 'screw' product defs:",txt.count("'screw'"))
# --- gmsh on the STEP directly
import gmsh
gmsh.initialize(["-nopopup"]); gmsh.option.setNumber("General.Terminal",0)
export_step(part.shape,"/tmp/_p.step")
t0=time.perf_counter(); gmsh.model.occ.importShapes("/tmp/_p.step"); gmsh.model.occ.synchronize()
gmsh.option.setNumber("Mesh.MeshSizeMax",3); gmsh.model.mesh.generate(3)
nt=len(gmsh.model.mesh.getElementsByType(4)[0]); print("gmsh tets from STEP:",nt,f"{time.perf_counter()-t0:.3f}s")
gmsh.finalize()
