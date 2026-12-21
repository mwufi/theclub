import numpy as np, json
REF='/mnt/project-files/sfo_club/ref/'
CAMS=json.load(open('/home/claude/sfo_sdf/core/cams.json'))
def img_size(name):
    from PIL import Image
    return Image.open(REF+name+'.jpeg').size
def cam_params(c, W, H):
    f=c['f_px_long']*max(W,H)/c['long_px']; return np.array(c['pos']),np.array(c['R_cv2world']),f
def project(X, pos, R, f, W, H):
    v=(np.atleast_2d(X)-pos)@R   # cv coords
    z=v[:,2]; ok=z>0.05
    u=W/2+f*v[:,0]/np.where(ok,z,1); w=H/2+f*v[:,1]/np.where(ok,z,1)
    return np.stack([u,w],1), ok
def wire(P):
    """list of (name, polyline Nx3) from plan dict P"""
    L=[]
    yd=P['desk_y']; xe=P['end_x']; zs=P['soffit_z']; zc=P['ceil_z']
    part=np.array(P['partition'])
    def seg(n,*pts): L.append((n,np.array(pts,float)))
    # desk wall floor + soffit line
    seg('deskwall_floor',(0,yd,0),(xe,yd,0)); seg('deskwall_top',(0,yd,zs),(xe,yd,zs))
    # end wall
    yj=part[0,1]
    seg('endwall_floor',(xe,yd,0),(xe,yj,0)); seg('endwall_top',(xe,yd,zs),(xe,yj,zs))
    seg('corner_de',(xe,yd,0),(xe,yd,zs)); seg('corner_ep',(xe,yj,0),(xe,yj,zs))
    seg('corner_ld',(0,yd,0),(0,yd,zs))
    # lattice wall
    seg('lattice_floor',(0,0,0),(0,yd,0))
    # partition
    L.append(('part_floor',np.c_[part,np.zeros(len(part))])); L.append(('part_top',np.c_[part,np.full(len(part),zs)]))
    seg('part_freeend',(*part[-1],0),(*part[-1],zs))
    # prints
    for i,cx in enumerate(P['prints_x']):
        h=P['print_size']/2; z=P['print_z']; y=yd-0.03
        seg(f'print{i}',(cx-h,y,z-h),(cx+h,y,z-h),(cx+h,y,z+h),(cx-h,y,z+h),(cx-h,y,z-h))
    # desks
    x0,dw,dd,dh=P['desk_x0'],P['desk_w'],P['desk_d'],0.74
    for i in range(3):
        a=x0+i*dw; b=a+dw-0.004
        seg(f'desk{i}',(a,yd,dh),(a,yd-dd,dh),(b,yd-dd,dh),(b,yd,dh)); seg(f'deskleg{i}',(a,yd-dd,dh),(a,yd-dd,0))
    # credenza
    cd=P['cred_d']; cy0=P['cred_y0']; ch=0.87; xf=xe-0.04-cd
    seg('cred_top',(xe,yd,ch),(xf,yd,ch),(xf,cy0,ch),(xe,cy0+P['cred_skew'],ch))
    seg('cred_front_corner',(xf,cy0,ch),(xf,cy0,0))
    # shelves
    for z in (1.82,2.34): seg(f'shelf{z}',(xe,yd,z),(xe-0.25,yd,z),(xe-0.25,cy0,z))
    # bench front edge
    L.append(('bench',np.c_[np.array(P['bench']),np.full(len(P['bench']),0.45)]))
    # ceiling grid
    for gx in P['grid_x']: seg('gx',(gx,0.5,zc),(gx,yd-0.4,zc))
    for gy in P['grid_y']: seg('gy',(0,gy,zc),(xe,gy,zc))
    seg('soffit_edge',(0,yd-0.4,zs),(xe,yd-0.4,zs))
    # storefront
    for x in P['jambs_x']: seg('jamb',(x,0,0),(x,0,P['head_z']))
    seg('head',(0,0,P['head_z']),(P['jambs_x'][-1],0,P['head_z'])); seg('sill',(0,0,0),(P['jambs_x'][-1],0,0))
    return L
def plan_v1():
    pj=json.load(open('/mnt/project-files/sfo_club/contrib/p7-room-measure/plan.json'))
    r=pj['room']
    return dict(desk_y=6.64,end_x=6.2,soffit_z=3.0,ceil_z=3.12,partition=r['slat_wall']['points'],
        prints_x=[0.89,2.49,4.02],print_z=1.59,print_size=0.77,desk_x0=0.18,desk_w=1.55,desk_d=0.66,
        cred_d=0.55,cred_y0=4.70,cred_skew=0.0,bench=pj['furniture']['bench']['front_edge_pts'],
        grid_x=[1.7,2.92,4.13,5.35],grid_y=[3.74,4.35,4.97,5.59],jambs_x=[0.09,0.96,1.0,1.92,1.97],head_z=2.95)
