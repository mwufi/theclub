import sys; exec(open('/root/q2/tests/dl_test.py').read().split("lux,ext")[0])
me=ce.evaluated_get(dg).data
inside=[p.center.length for p in me.polygons if (p.center.x**2+p.center.y**2)**.5<0.06]
print('polys near hole', len(inside), sorted(round(v,3) for v in inside)[:10])
print('area', sum(p.area for p in me.polygons), 'expected', 100-3.14159*0.049**2)
