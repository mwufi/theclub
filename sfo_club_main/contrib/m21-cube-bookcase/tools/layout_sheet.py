"""Draw packing layouts for many seeds (system python3, no bpy): python3 tools/layout_sheet.py out.png s0 s1"""
import sys, types, importlib.util
sys.modules['bpy']=types.ModuleType('bpy'); sys.modules['bmesh']=types.ModuleType('bmesh')
mu=types.ModuleType('mathutils'); mu.Vector=mu.Matrix=type('X',(),{'Identity':staticmethod(lambda n:None)}); sys.modules['mathutils']=mu
for n in ('materials',):
    sys.modules[n]=types.ModuleType(n)
wc=types.ModuleType('woodcraft'); wc.WOOD_PRESETS={}; sys.modules['woodcraft']=wc
sys.path.insert(0,'/home/user/m21')
import main_cube_bookcase as CB
from PIL import Image, ImageDraw
out, s0, s1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
S=110; W=int(4.2*S)+20; H=int(1.75*S)+30
cols=4; seeds=list(range(s0,s1)); rows=(len(seeds)+cols-1)//cols
im=Image.new('RGB',(cols*W,rows*H),'white'); d=ImageDraw.Draw(im)
for k,s in enumerate(seeds):
    ox,oy=(k%cols)*W+10,(k//cols)*H+10
    for a,b,c,e in (CB.layout_4990(4.162,0.05,1.30) if s<0 else CB.layout_boxes(4.162,0.05,1.30,seed=s)):
        d.rectangle([ox+a*S,oy+(1.72-e)*S,ox+b*S,oy+(1.72-c)*S],outline=(150,80,40),width=3,fill=(225,205,185))
    d.rectangle([ox,oy,ox+4.162*S,oy+0.42*S],fill=(210,200,190))
    d.text((ox,oy+1.73*S),f"seed {s}",fill='black')
im.save(out)
