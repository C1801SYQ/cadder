import time
from occt_cad import *
def t(label, f):
    t0=time.perf_counter(); r=f(); print(f"OCCT {label:34s} {time.perf_counter()-t0:7.3f}s"); return r
def nema():
    outline = square([42.3-2*3]*2, center=True).offset(delta=3, chamfer=True)
    body = linear_extrude(outline, height=40).translate([0,0,-40])
    holes=[cylinder(d=3,h=5,fn=12).translate([sx*15.5,sy*15.5,-4]) for sx in(-1,1) for sy in(-1,1)]
    flat=cube([5,10,16]).translate([2.5-0.5,-5,22-15])
    shaft=cylinder(d=5,h=22,fn=24)-flat
    boss=cylinder(d=22,h=2,fn=48)
    return (body-holes).color("#2a2a2a")|(boss|shaft).color("Silver")
def plate(n=8,m=8,size=100,pitch=12,off=8):
    p=cube([size,size,5])
    holes=[cylinder(d=5.4,h=7).translate([off+x*pitch,off+y*pitch,-1]) for x in range(n) for y in range(m)]
    return p-holes
def screw():
    head=cylinder(d=8.5,h=5); shank=cylinder(d=5,h=20).translate([0,0,-20])
    return head|shank
def teardrops(k=20):
    base=cube([100,30,10])
    td=lambda: (circle(d=5.4)|square([2.7,2.7]).rotate([0,0,45]))
    return base-[linear_extrude(td(),height=12).rotate([90,0,0]).translate([5+i*4.5,20,-1]) for i in range(k)]
t("nema17 build+mesh", lambda: nema().mesh(color=True))
t("plate 64 holes build+mesh", lambda: plate().mesh())
t("plate 256 holes build+mesh", lambda: plate(16,16,200,12,6).mesh())
t("20 teardrop holes build+mesh", lambda: teardrops().mesh())
def asm_mesh(n=300):
    s=screw(); n_=nema(); out=0
    # naive: rebuild per instance (what a translate-per-instance port would do)
    for i in range(n):
        v,f=s.translate([i%20*10,i//20*10,0]).mesh(); out+=len(f)
    v,f=n_.translate([300,0,0]).mesh(); return out+len(f)
print("tris",t("assembly 300 screws+motor mesh", asm_mesh))
def asm_inst(n=300):
    s=screw(); sm=s.mesh(); import numpy as np
    return n*len(sm[1])
print("tris",t("(mesh once, instance 300)", asm_inst))
from build123d import export_stl
t("plate STL export", lambda: export_stl(plate().shape,"/tmp/_occ_plate.stl"))
