from PIL import Image, ImageDraw, ImageFont
import math
S=36; X0,Y0=-19,-8; W,H=int(36*S),int(28*S)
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
rect(-5.7,-6.6,0.5,0,(225,225,232)); t(-2.6,-3.5,'WORK ROOM\n(already built)',FB)
d.line([P(-17.3,5.5),P(-17.3,17)],fill=(70,140,220),width=8); t(-18.3,11,'W\nI\nN\nD\nO\nW',FB,(40,100,200))
rect(-16.5,16.2,-7.5,16.9,(90,60,40)); t(-12,17.5,'back bar + neon loops   (bar faces -y)')
rect(-16.5,15.2,-7.8,15.6,(60,60,60)); d.line([P(-7.3,16.2),P(-6.3,16.2)],fill=(150,150,150),width=6); t(-6.8,17.4,'kitchen\ndoors')
for cx,cy in [(-13,9),(-9,9),(-13,13),(-9,13)]: rect(cx-0.4,cy-0.4,cx+0.4,cy+0.4,(30,30,40))
rect(-17,5.8,-6,6.3,(120,90,60)); t(-11,6.9,'mural + green banquette (faces bar zone)'); t(-11,5.0,'(what is behind the mural wall?)')
d.text(P(-6,6.05),' TV',font=F,fill=(0,0,0),anchor='lm')
rect(-5.6,8,-5.1,12,(170,120,70)); t(-4.3,10,'cube\nbook-\ncase')
ell(1,7,6.5,6,(150,150,20),4); t(0.5,9,'BIG STAR OVAL',FB,(110,110,0)); t(0.5,7.8,'olive tub chairs, green rug,\nclub chairs, dining tables')
ell(-2,14.5,3.5,2.4,(150,150,20),3); t(-2,14.8,'2nd star oval\n+ chandelier')
rect(-4,17.6,4,18.2,(60,60,60)); t(0,18.8,'phone rooms (etched glass)   + louvered wood panels')
rect(10,7,10.7,16,(200,160,90)); t(12,11.5,'B\nU\nF\nF\nE\nT',FB)
t(6,16.5,'shimmer wall, kitchen')
rect(7,0.8,11.5,5.5,(222,228,214)); t(9.2,4.8,'FIREPLACE NOOK',FB); ell(9,3.2,1.6,1.1,(200,150,60),2); d.ellipse([P(8.8,3.4),P(9.2,3.0)],fill=(20,20,20))
d.line([P(11.5,0.8),P(11.5,5.5)],fill=(120,190,230),width=5); t(11,6.2,'fern trough + glass rail')
rect(11.6,-4,16,5.5,(205,215,230)); t(13.8,2.6,'STAIR VOID\n(double height)\nstone mobile',FB,(40,80,140))
rect(7,0.3,16,0.8,(120,70,40)); t(11.5,-0.3,'diamond wood wall (runs down the stair)')
rect(12,-4,15.5,-0.4,(235,235,235),(120,120,120),1); t(13.7,-2.3,'stairs down to\nreception /\ncheckout')
d.arc([P(3,1),P(8,-3)],180,360,fill=(80,80,80),width=6); t(5.5,-2.0,'curved shelf wall +\nstone counter (4980-82)?')
rect(5.8,0.2,7,1.5,(245,245,245)); t(6.4,1.9,'TV')
d.line([P(1,0.7),P(12,0.7)],fill=(150,150,150),width=1)
t(5,-0.5,'hex marble entry path  >>>',None,(90,90,90))
# entry
rect(-1,0,1,1.5,(240,240,240),(150,150,150),1); t(2.6,0.7,'hex marble entry')
d.line([P(-0.44,0),P(0.44,0)],fill=(0,0,0),width=6); num(0.9,-0.6,0)
# cameras
cams={'4978':(4,4,107),'4975':(-0.7,-3,7.6),'4976':(1,5,102),'4985':(3,2,-18),'4986':(4,1,5),'4979':(2,3,51),'4987':(-6,10,-72),'4989':(-11,10,-25),'4992':(-8,15,-80),'4991':(-6,14,30),'4990':(-10,9,66),'4996':(-10,10,148)}
for k,(x,y,yaw) in cams.items():
    a=math.radians(yaw); x1,y1=x+1.6*math.sin(a),y+1.6*math.cos(a)
    d.line([P(x,y),P(x1,y1)],fill=(200,30,30),width=3); cx,cy=P(x,y); d.ellipse([cx-5,cy-5,cx+5,cy+5],fill=(200,30,30))
    d.text((cx+6,cy+6),k[2:],font=F,fill=(200,30,30))
# axes / scale
d.line([P(10,-6),P(15,-6)],fill=(0,0,0),width=3); t(12.5,-6.6,'5 m (rough)')
d.line([P(14,-4),P(14,-2)],fill=(0,0,0),width=3); t(14,-1.6,'+y'); t(15.5,-4,'+x')
d.line([P(14,-4),P(15,-4)],fill=(0,0,0),width=3)
t(2,-7.3,'v1, corrected after the stair photos (red = where each photo was taken from, and which way it looks). Not measured yet.')
im.save('/mnt/project-files/sfo_club_main/contrib/m0-plan-measure/layout_sketch_v1.png'); im.save('v/sketch_v1.png')
