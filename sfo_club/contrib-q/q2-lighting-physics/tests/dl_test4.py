import sys; exec(open('/root/q2/tests/dl_test.py').read().split("lux,ext")[0])
me=ce.evaluated_get(dg).data
down=[p for p in me.polygons if p.normal.z<-0.9]
print('down area', sum(p.area for p in down), 'expected', 100-3.14159*0.049**2)
lux,ext=LP.illuminance_map(s, z_cam=2.5, px_per_m=8, samples=32, bounds=(-2,2,-2,2)); c=lux.shape[0]//2
print('lux centre', lux[c-1:c+1,c-1:c+1].mean())
