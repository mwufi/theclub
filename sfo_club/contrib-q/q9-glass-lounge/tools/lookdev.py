import sys, os, math, time
sys.path.insert(0, "/home/claude/w/lib")
import bpy
from mathutils import Vector
args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
blend, outdir, res, spp, which = args[0], args[1], int(args[2]), int(args[3]), args[4].split(",")
bpy.ops.wm.open_mainfile(filepath=blend)
import lighting as L
scn = bpy.context.scene
VIEWS = {
 "door_hw": ((0.75, 1.25, 1.25), (0.14, 0.78, 1.02), 35.0),
 "glass_edge": ((1.75, 0.55, 1.35), (0.55, 0.0, 1.15), 24.0),
 "chairs": ((1.2, -1.6, 1.45), (0.4, -4.6, 0.55), 35.0),
 "chandelier": ((0.2, -8.9, 1.85), (0.2, -11.08, 2.75), 35.0),
 "ceiling": ((1.2, -2.5, 1.6), (1.4, -5.5, 3.75), 20.0),
}
for k in which:
    loc, tgt, lens = VIEWS[k]
    cd = bpy.data.cameras.new("ld_"+k); cd.lens = lens; cd.sensor_width = 34.6; cd.clip_start = 0.02
    co = bpy.data.objects.new("ld_"+k, cd); scn.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(tgt)-Vector(loc)).to_track_quat("-Z","Y").to_euler()
    L.setup_render(scn, resolution=(res, int(res*3/4)), samples=spp, exposure=1.4, white_balance_k=3500.0)
    scn.view_settings.white_balance_tint = -12
    cy = scn.cycles
    cy.use_light_tree = True; cy.use_guiding = True; cy.blur_glossy = 0.5
    cy.transmission_bounces = 12; cy.max_bounces = 16; cy.transparent_max_bounces = 16; cy.sample_clamp_indirect = 10.0
    scn.camera = co
    scn.render.filepath = os.path.join(outdir, f"ld_{k}.png")
    t=time.time(); bpy.ops.render.render(write_still=True); print("rendered", k, round(time.time()-t,1), flush=True)
