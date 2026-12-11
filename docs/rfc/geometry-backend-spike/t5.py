from occt_cad import *
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorType
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer, STEPCAFControl_Reader
from OCP.STEPControl import STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from collections import Counter
a=cube([20,20,10]).color("red"); b=cylinder(h=30,d=6,center=True).translate([10,10,5]).color("blue")
part=a-b
app=XCAFApp_Application.GetApplication_s()
doc=TDocStd_Document(TCollection_ExtendedString("XmlOcaf")); app.NewDocument(TCollection_ExtendedString("MDTV-XCAF"),doc)
st=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); ct=XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
lab=st.AddShape(part.shape.wrapped, False)
for f in part.shape.faces():
    r,g,bl,_=part.colors[hash(f.wrapped)]
    ct.SetColor(f.wrapped, Quantity_Color(r,g,bl,Quantity_TOC_RGB), XCAFDoc_ColorType.XCAFDoc_ColorSurf)
w=STEPCAFControl_Writer(); w.SetColorMode(True); w.SetNameMode(True)
w.Transfer(doc, STEPControl_AsIs); print("write", w.Write("/tmp/_cf.step"))
print("STYLED_ITEM", open("/tmp/_cf.step").read().count("STYLED_ITEM"), "faces", len(part.shape.faces()))
# read back
doc2=TDocStd_Document(TCollection_ExtendedString("XmlOcaf")); app.NewDocument(TCollection_ExtendedString("MDTV-XCAF"),doc2)
rd=STEPCAFControl_Reader(); rd.SetColorMode(True); print("read", rd.ReadFile("/tmp/_cf.step")==IFSelect_RetDone); rd.Transfer(doc2)
ct2=XCAFDoc_DocumentTool.ColorTool_s(doc2.Main()); st2=XCAFDoc_DocumentTool.ShapeTool_s(doc2.Main())
from OCP.TDF import TDF_LabelSequence
seq=TDF_LabelSequence(); st2.GetFreeShapes(seq); top=st2.GetShape_s(seq.Value(1))
from build123d import Shape
cnt=Counter()
for f in Shape.cast(top).faces():
    c=Quantity_Color()
    ok=ct2.GetColor(f.wrapped, XCAFDoc_ColorType.XCAFDoc_ColorSurf, c)
    cnt[(round(c.Red(),2),round(c.Green(),2),round(c.Blue(),2)) if ok else None]+=1
print("per-face colours after STEP roundtrip:", cnt)
