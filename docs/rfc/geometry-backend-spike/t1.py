import numpy as np
from occt_cad import *
# 1 basics + colours through booleans
a = cube([20,20,10]).color("red")
b = cylinder(h=30, d=6, center=True).translate([10,10,5]).color("blue")
r = a - b
print("volume", r.volume, "expected", 20*20*10 - np.pi*9*10*0.25*... if False else 4000-np.pi*9*10/4*1)  # quarter of cyl inside
v,t,c = r.mesh(color=True)
from collections import Counter
print("face colours", Counter(c))
u = (cube([10,10,10]).color("red") | cube([10,10,10]).translate([10,0,0]).color("blue"))
print("union colours", Counter(u.mesh(color=True)[2]), "faces", len(u.shape.faces()))
# 2 mirror
m = a.translate([5,0,0]).mirror([1,0,0])
print("mirror vol", m.volume, "bbox", m.shape.bounding_box().min.X, m.shape.bounding_box().max.X, "valid", m.shape.is_valid)
# rotate order check: rotate([90,0,0]) of z-axis cylinder -> along -y? OpenSCAD: rotate x 90 maps +z to -y
cy = cylinder(h=10,d=2).rotate([90,0,0]); bb=cy.shape.bounding_box(); print("rot x90 y-range", bb.min.Y, bb.max.Y)
cy = cylinder(h=10,d=2).rotate([0,90,0]); bb=cy.shape.bounding_box(); print("rot y90 x-range", bb.min.X, bb.max.X)
# 3 offset chamfer? 2D
sq = square([20,20], center=True)
print("offset", sq.offset(delta=2).shape.area)
o = square([10,10], center=True).offset(delta=2, chamfer=True)
print("offset chamfer area", o.shape.area, "(OpenSCAD: 14*14 - 4*0.5*(2*(2-1.4142))**2 =", 196-4*0.5*(2*(2-1.41421356))**2, ")")
