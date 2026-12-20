import sys, numpy as np
def load(f):
    b=open(f,'rb').read(); i=b.index(b'\n'); W,H=map(int,b[:i].split()); return np.frombuffer(b[i+1:],np.float32).reshape(H,W,3)
a=load(sys.argv[1]); Y=a@np.array([0.2126,0.7152,0.0722],np.float32)
print('mean',Y.mean(),'median',np.median(Y),'p90',np.percentile(Y,90),'p99',np.percentile(Y,99),'max',Y.max())
