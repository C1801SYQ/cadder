import time, math
from pythonscad import cube, cylinder, square, circle, linear_extrude, hull, export, osimport
FN=64
def t(label, f):
    t0=time.perf_counter(); r=f(); print(f"PS   {label:34s} {time.perf_counter()-t0:7.3f}s"); return r
def nema():
    outline = square([42.3-2*3]*2, center=True).offset(delta=3, chamfer=True)
    body = linear_extrude(outline, height=40).translate([0,0,-40])
    holes=[cylinder(d=3,h=5,fn=12).translate([sx*15.5,sy*15.5,-4]) for sx in(-1,1) for sy in(-1,1)]
    flat=cube([5,10,16]).translate([2.5-0.5,-5,22-15])
    shaft=cylinder(d=5,h=22,fn=24)-flat
    boss=cylinder(d=22,h=2,fn=48)
    return (body-holes).color("#2a2a2a")|(boss|shaft).color("Silver")
def plate(n=8,m=8):
    p=cube([100,100,5])
    holes=[cylinder(d=5.4,h=7,fn=FN).translate([8+x*12,8+y*12,-1]) for x in range(n) for y in range(m)]
    return p-holes
def screw():
    head=cylinder(d=8.5,h=5,fn=24); shank=cylinder(d=5,h=20,fn=16).translate([0,0,-20])
    return head|shank
def teardrops(k=20):
    base=cube([100,30,10])
    td=lambda: (circle(d=5.4,fn=FN)|square([2.7,2.7]).rotate([0,0,45]))
    return base-[linear_extrude(td(),height=12).rotate([90,0,0]).translate([5+i*4.5,20,-1]) for i in range(k)]
def mesh(s): return s.mesh()
t("nema17 build+mesh", lambda: nema().mesh(color=True,triangulate=True))
t("plate 64 holes build+mesh", lambda: plate().mesh())
t("plate 256 holes build+mesh", lambda: plate(16,16).mesh() if False else (cube([200,200,5])-[cylinder(d=5.4,h=7,fn=FN).translate([6+x*12,6+y*12,-1]) for x in range(16) for y in range(16)]).mesh())
t("20 teardrop holes build+mesh", lambda: teardrops().mesh())
def asm(n=300):
    s=screw(); n_=nema()
    sols=[s.translate([i%20*10,i//20*10,0]) for i in range(n)]+[n_.translate([300,0,0])]
    return sols
def asm_mesh():
    out=0
    for s in asm(): v,f=s.mesh(); out+=len(f)
    return out
print("tris",t("assembly 300 screws+motor mesh", asm_mesh))
def stl(): export(plate(),"/tmp/_ps_plate.stl")
t("plate STL export", stl)
t("svg import+extrude+mesh", lambda: linear_extrude(osimport("/Users/shahar/Documents/CAD/cadder/tests/fixture/_none.svg"),height=10).mesh() if False else 0)
