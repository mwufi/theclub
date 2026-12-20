import sys, json; sys.path.insert(0,'/root/work/lib'); sys.path.insert(0,'/root/q2')
import bpy, lighting_physical as LP
scn=bpy.context.scene; scn.view_settings.view_transform='AgX'; scn.view_settings.look='AgX - Base Contrast'
d=json.load(open(sys.argv[1]))['data']
W=json.loads(sys.argv[2]); B=json.loads(sys.argv[3]) if len(sys.argv)>3 else None
r=LP.fit_light_balance(scn, [], data=d, weights=W, bounds=B, fixed=tuple(sys.argv[4].split(",")) if len(sys.argv)>4 else ("down",))
r.pop('data'); print(json.dumps(r))
