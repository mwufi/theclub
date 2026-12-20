#!/usr/bin/env python3
"""Top row: photo crops of the three prints; bottom row: out/s8/p{1,2,3}.png renders."""
from PIL import Image
F='/mnt/project-files/sfo_club/ref/full/'
crops=[('IMG_4965.jpeg',(650,360,795,500)),('IMG_4969.jpeg',(490,195,772,487)),('IMG_4971.jpeg',(270,60,945,770))]
ims=[]
for fn,(x0,y0,x1,y1) in crops:
    a=Image.open(F+fn); s=a.size[0]/1200; ims.append(a.crop((int(x0*s),int(y0*s),int(x1*s),int(y1*s))))
rs=[Image.open(f'out/s8/p{k}.png').convert('RGB') for k in (1,2,3)]
S=rs[0].height; c=Image.new('RGB',(3*S+16,2*S+8),(30,30,30))
for i in range(3):
    c.paste(ims[i].resize((S,S)),(i*(S+8),0)); c.paste(rs[i].resize((S,S)),(i*(S+8),S+8))
c.save('out/s8/prints_cmp.png'); print('wrote out/s8/prints_cmp.png')
