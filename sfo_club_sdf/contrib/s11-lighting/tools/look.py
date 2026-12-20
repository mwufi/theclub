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
