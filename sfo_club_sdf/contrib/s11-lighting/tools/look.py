"""numpy copy of core/engine.js display (exposure, WB, AgX, gamma) + HDR loader."""
import numpy as np
def load(f):
    b=open(f,'rb').read(); i=b.index(b'\n'); W,H=map(int,b[:i].split()); return np.frombuffer(b[i+1:],np.float32).reshape(H,W,3).copy()
M=np.array([[0.842479062253094,0.0423282422610123,0.0423756549057051],[0.0784335999999992,0.878468636469772,0.0784336],[0.0792237451477643,0.0791661274605434,0.879142973793104]])
MI=np.array([[1.19687900512017,-0.0528968517574562,-0.0529716355144438],[-0.0980208811401368,1.15190312990417,-0.0980434501171241],[-0.0990297440797205,-0.0989611768448433,1.15107367264116]])
def agx(c):
    v=c@M  # GLSL mat3(cols) * v  == v @ rows-as-cols
    v=np.clip(np.log2(np.maximum(v,1e-10)),-12.47393,4.026069); v=(v+12.47393)/16.500999
    x2=v*v; x4=x2*x2; v=15.5*x4*x2-40.14*x4*v+31.96*x4-6.868*x2*v+0.4298*x2+0.1191*v-0.00232
    v=v@MI; return np.clip(np.maximum(v,0)**2.2,0,1)
def display(lin, ev=0.0, wb=(1,1,1)):
    c=lin*(2.0**ev)*np.array(wb); return np.clip(agx(c),0,1)**(1/2.2)

# ---- engine.js wbMatrix: Bradford adaptation from a Planckian white at `kelvin` to D65 (linear sRGB) ----
def planckXY(T):
    T=min(25000,max(1667,T)); t=1e3/T; t2=t*t; t3=t2*t
    x=(-0.2661239*t3-0.2343589*t2+0.8776956*t+0.179910) if T<=4000 else (-3.0258469*t3+2.1070379*t2+0.2226347*t+0.240390)
    if T<=2222: y=-1.1063814*x**3-1.34811020*x*x+2.18555832*x-0.20219683
    elif T<=4000: y=-0.9549476*x**3-1.37418593*x*x+2.09137015*x-0.16748867
    else: y=3.0817580*x**3-5.87338670*x*x+3.75112997*x-0.37001483
    return x,y
def wb_matrix(kelvin, gains=(1,1,1)):
    M=np.eye(3)
    if kelvin:
        R2X=np.array([[0.4124,0.3576,0.1805],[0.2126,0.7152,0.0722],[0.0193,0.1192,0.9505]]); X2R=np.linalg.inv(R2X)
        BR=np.array([[0.8951,0.2664,-0.1614],[-0.7502,1.7135,0.0367],[0.0389,-0.0685,1.0296]])
        x,y=planckXY(kelvin); src=np.array([x/y,1,(1-x-y)/y]); dst=np.array([0.95047,1,1.08883])
        s=BR@src; d=BR@dst; M=X2R@np.linalg.inv(BR)@np.diag(d/s)@BR@R2X
    return M*np.array(gains)[None,:]
def display_k(lin, ev=0.0, kelvin=None, gains=(1,1,1)):
    c=(lin*(2.0**ev))@wb_matrix(kelvin,gains).T; c=np.maximum(c,0)
    return np.clip(agx(c),0,1)**(1/2.2)
