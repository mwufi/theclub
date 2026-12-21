from PIL import Image, ImageDraw, ImageFont
import math
S=36; X0,Y0=-19,-8; W,H=int(31*S),int(28*S)
im=Image.new('RGB',(W,H),(250,248,242)); d=ImageDraw.Draw(im)
try: F=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15); FB=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',17)
except: F=FB=None
P=lambda x,y:((x-X0)*S,H-(y-Y0)*S)
def rect(x0,y0,x1,y1,fill,out=(60,60,60),w=2): d.rectangle([P(x0,y1),P(x1,y0)],fill=fill,outline=out,width=w)
def ell(cx,cy,a,b,col,w=3,fill=None): d.ellipse([P(cx-a,cy+b),P(cx+a,cy-b)],outline=col,width=w,fill=fill)
def t(x,y,s,f=None,c=(20,20,20)): d.multiline_text(P(x,y),s,font=f or F,fill=c,anchor='mm',align='center')
def num(x,y,n):
    cx,cy=P(x,y); d.ellipse([cx-13,cy-13,cx+13,cy+13],fill=(200,30,30)); d.text((cx,cy),str(n),font=FB,fill='white',anchor='mm')
# zones
rect(-17,6,-5,17,(233,214,190)); t(-11,11,'BAR ZONE\n(coffered wood ceiling)',FB)
rect(-17,0,-5,6,(222,228,214)); t(-11,1.2,'FIREPLACE NOOK',FB)
rect(-5.7,-6.6,0.5,0,(225,225,232)); t(-2.6,-3.5,'WORK ROOM\n(already built)',FB)
# window
d.line([P(-17.3,-0.5),P(-17.3,17)],fill=(70,140,220),width=8); t(-18.3,8,'W\nI\nN\nD\nO\nW',FB,(40,100,200))
# bar
rect(-16.5,16.2,-7.5,16.9,(90,60,40)); t(-12,17.5,'back bar + neon loops   (bar faces -y)')
rect(-16.5,15.2,-7.8,15.6,(60,60,60)); d.line([P(-7.3,16.2),P(-6.3,16.2)],fill=(150,150,150),width=6); t(-6.8,17.4,'kitchen\ndoors')
# columns
for cx,cy in [(-13,9),(-9,9),(-13,13),(-9,13)]: rect(cx-0.4,cy-0.4,cx+0.4,cy+0.4,(30,30,40))
# partition: mural (north face) / diamond wood (south face)
rect(-17,5.8,-6,6.3,(120,90,60)); t(-11,6.9,'mural + green banquette (faces bar zone)'); t(-11,5.1,'diamond wood wall (faces nook)')
d.text(P(-6,6.05),' TV',font=F,fill=(0,0,0),anchor='lm')
# fireplace
ell(-11,3,2,1.3,(200,150,60),2); d.ellipse([P(-11.3,3.3),P(-10.7,2.7)],fill=(20,20,20)); t(-11,4.2,'oval cove + hanging fireplace')
d.arc([P(-16.5,4.5),P(-12.5,0.5)],90,270,fill=(100,100,100),width=6); t(-14.8,0.6,'grey banquette,\nfern trough, glass rail')
# bookcase
rect(-5.6,8,-5.1,12,(170,120,70)); t(-4.3,10,'cube\nbook-\ncase')
# star ovals
ell(1,7,7,6,(150,150,20),4); t(1,9,'BIG STAR OVAL',FB,(110,110,0)); t(1,7.8,'olive tub chairs, green rug,\nclub chairs, dining tables')
ell(-2,14.5,3.5,2.4,(150,150,20),3); t(-2,14.8,'2nd star oval\n+ chandelier')
# phone rooms back wall
rect(-4,17.6,4,18.2,(60,60,60)); t(0,18.8,'phone rooms (etched glass)   + louvered wood panels')
# buffet
rect(8,3,8.7,13,(200,160,90)); t(10.2,8,'B\nU\nF\nF\nE\nT',FB)
t(5,14.5,'shimmer wall,\nkitchen doors?')
# entry
rect(-1,0,1,1.5,(240,240,240),(150,150,150),1); t(2.6,0.7,'hex marble entry')
d.line([P(-0.44,0),P(0.44,0)],fill=(0,0,0),width=6); num(0.9,-0.6,0)
# cameras
cams={'4975':(-0.7,-3,7.6),'4976':(1,3,-78),'4985':(3,2,-18),'4986':(4,1,5),'4979':(2,3,51),'4987':(-6,10,-72),'4989':(-11,10,-25),'4992':(-8,15,-80),'4991':(-6,14,30),'4990':(-10,9,66),'4996':(-10,10,148)}
for k,(x,y,yaw) in cams.items():
    a=math.radians(yaw); x1,y1=x+1.6*math.sin(a),y+1.6*math.cos(a)
    d.line([P(x,y),P(x1,y1)],fill=(200,30,30),width=3); cx,cy=P(x,y); d.ellipse([cx-5,cy-5,cx+5,cy+5],fill=(200,30,30))
    d.text((cx+6,cy+6),k[2:],font=F,fill=(200,30,30))
# axes / scale
d.line([P(10,-6),P(15,-6)],fill=(0,0,0),width=3); t(12.5,-6.6,'5 m (rough)')
d.line([P(14,-4),P(14,-2)],fill=(0,0,0),width=3); t(14,-1.6,'+y'); t(15.5,-4,'+x')
d.line([P(14,-4),P(15,-4)],fill=(0,0,0),width=3)
t(0,-7.3,'v0 = my reading of the photos (red = where each photo was taken from, and which way it looks). NOT measured yet.')
im.save('/mnt/project-files/sfo_club_main/contrib/m0-plan-measure/layout_sketch_v0.png'); im.save('v/sketch_v0.png')
