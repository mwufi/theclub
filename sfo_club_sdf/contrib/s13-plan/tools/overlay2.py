import numpy as np, json, sys
from PIL import Image, ImageDraw
sys.path.insert(0,'.')
from geo import project
P=json.load(open('params_solved.json')); C=json.load(open('cams_solved.json'))
yx=lambda X: P['pa']+P['pb']*(X-4)+P['pc']*(X-4)**2
def wire():
    L=[]; yd,xe,zs,zc,xs=P['yD'],P['xE'],P['zS'],P['zC'],P['xS']
    def seg(n,*pts): L.append((n,np.array(pts,float)))
    xsP=np.linspace(P['xF'],xe,30); part=np.c_[xsP,yx(xsP)]
    seg('wall',(xs,yd,0),(xe,yd,0)); seg('wall',(xs,yd,zs),(xe,yd,zs)); seg('wall',(xe,yd,0),(xe,yd,zs)); seg('wall',(xs,yd,0),(xs,yd,zs))
    yj=yx(xe); seg('wall',(xe,yd,0),(xe,yj,0)); seg('wall',(xe,yd,zs),(xe,yj,zs)); seg('part',(xe,yj,0),(xe,yj,zs))
    L.append(('part',np.c_[part,np.zeros(30)])); L.append(('part',np.c_[part,np.full(30,zs)])); L.append(('part',np.c_[part,np.full(30,P['zB'])]))
    seg('part',(P['xF'],yx(P['xF']),0),(P['xF'],yx(P['xF']),zs))
    seg('lat',(0,0,0),(0,yd,0))
    for k in ['PA','PB','PC']:
        if 'x%sL'%k in P:
            x0=P['x%sL'%k]; z0=P['z%sT'%k]; y=yd-0.035
            seg('print',(x0,y,z0),(x0+P['pw'],y,z0),(x0+P['pw'],y,z0-P['ph']),(x0,y,z0-P['ph']),(x0,y,z0))
    xf=xe-P['dC']; seg('cred',(xe,yd,P['zCr']),(xf,yd,P['zCr']),(xf,yx(xf),P['zCr']),(xe,yj,P['zCr']))
    xsh=xe-P['dS']
    for z in (P['zS1'],P['zS2']): seg('cred',(xe,yd,z),(xsh,yd,z),(xsh,yx(xsh),z))
    dd=P['dd']
    for k in ['xD1L','xD12','xD23','xD3R']:
        if k in P: seg('desk',(P[k],yd,0.74),(P[k],yd-dd,0.74),(P[k],yd-dd,0))
    seg('desk',(P.get('xD1L',0.18),yd-dd,0.74),(P.get('xD3R',4.83),yd-dd,0.74))
    for k in ['xSC','xSM','xSJ']: seg('sf',(P[k],0,0),(P[k],0,P['zH']))
    seg('sf',(0,0,P['zH']),(P['xSC'],0,P['zH'])); seg('sf',(0,0,0),(P['xSC'],0,0))
    seg('sf',(P['xSC'],0,0),(P['xSC']+1.5,1.5,0)); seg('sf',(P['xSC'],0,P['zH']),(P['xSC']+1.5,1.5,P['zH']))
    return L
cols=dict(wall=(255,255,255),part=(0,220,255),lat=(255,255,0),print=(255,0,0),cred=(255,0,255),desk=(0,255,0),sf=(60,120,255))
def draw(key,src,out):
    im=Image.open(src).convert('RGB'); W,H=im.size; c=C[key]
    f=c['f_px_long']*max(W,H)/c['long_px']; R=np.array(c['R_cv2world']); p=np.array(c['pos'])
    d=ImageDraw.Draw(im)
    for n,pl in wire():
        pts=np.concatenate([np.linspace(a,b,25) for a,b in zip(pl[:-1],pl[1:])])
        uv,ok=project(pts,p,R,f,W,H)
        for i in range(len(uv)-1):
            if ok[i] and ok[i+1] and abs(uv[i]).max()<5000: d.line([tuple(uv[i]),tuple(uv[i+1])],fill=cols[n],width=2)
    d.text((10,10),key+' S13 refit',fill=(255,255,0)); im.save(out,quality=88)
if __name__=='__main__':
    R='/mnt/project-files/sfo_club/ref/'
    for k in C:
        src=R+k+'.jpeg' if k.startswith('IMG') else 'vid/v%s.jpg'%k.split('_t')[1]
        draw(k,src,'ovl_%s.jpg'%k)
