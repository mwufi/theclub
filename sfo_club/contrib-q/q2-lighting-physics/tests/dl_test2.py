import sys; exec(open('/root/q2/tests/dl_test.py').read().split("lux,ext")[0])
import numpy as np
def meas(tag):
    lux,ext=LP.illuminance_map(s, z_cam=2.5, px_per_m=8, samples=32, bounds=(-2,2,-2,2)); c=lux.shape[0]//2
    print(tag, round(float(lux[c-1:c+1,c-1:c+1].mean()),1))
r['trim'].hide_render=True; meas('no trim')
ce.hide_render=True; meas('no trim no ceiling')
r['light'].data.node_tree.nodes['IES Texture'].mute=True if 'IES Texture' in r['light'].data.node_tree.nodes else None
print([n.name for n in r['light'].data.node_tree.nodes])
