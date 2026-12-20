import sys
from PIL import Image, ImageDraw
R='/home/claude/ref/'; O='/home/claude/work/out/'; B='/home/claude/lib/previews/'; A='/home/claude/work/lib/previews/'
H=300
def fit(im,h=H):
    im=im.convert('RGB'); return im.resize((int(im.width*h/im.height),h))
rows=[
 ("quartz_white", Image.open(R+'IMG_4973.jpeg').crop((240,300,1040,520)), B+'mat_quartz_white.png', A+'mat_quartz_white.png', [O+'quartz_counter.png',O+'quartz_close.png']),
 ("moss_preserved", Image.open(R+'IMG_4967.jpeg').crop((250,150,750,560)), B+'mat_moss_preserved.png', A+'mat_moss_preserved.png', [O+'moss_close.png',O+'moss_disp_close.png']),
 ("plant_leaf", Image.open(R+'IMG_4972.jpeg').crop((450,190,830,540)), B+'mat_plant_leaf.png', A+'mat_plant_leaf.png', [O+'leaf_fern.png',O+'leaf_close.png']),
]
labels=["reference photo","before (v1)","after (v2) preview","v2 look-dev","v2 look-dev"]
tiles=[[fit(r[1]),fit(Image.open(r[2])),fit(Image.open(r[3]))]+[fit(Image.open(p)) for p in r[4]] for r in rows]
W=max(sum(t.width for t in row)+10*len(row) for row in tiles)
sheet=Image.new('RGB',(W,len(rows)*(H+40)+10),'white'); d=ImageDraw.Draw(sheet)
for i,(r,row) in enumerate(zip(rows,tiles)):
    x=0; y=i*(H+40)+30
    d.text((6,y-24),r[0],fill='black')
    for j,t in enumerate(row):
        sheet.paste(t,(x,y)); d.text((x+4,y+4),labels[j],fill='yellow'); x+=t.width+10
sheet.save(sys.argv[1]); print(sheet.size)
