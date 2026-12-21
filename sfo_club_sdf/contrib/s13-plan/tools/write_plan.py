import json,numpy as np
P=json.load(open('params_solved.json')); C=json.load(open('cams_solved.json'))
EXTRA=json.load(open('cams_closeups.json')) if __import__('os').path.exists('cams_closeups.json') else {}
yx=lambda X: P['pa']+P['pb']*(X-4)+P['pc']*(X-4)**2
r=lambda v: round(float(v),3)
xs=np.linspace(P['xF'],P['xE'],9)
plan=dict(
 version="v2 (S13 joint refit, 2026-12-20)",
 frame="SPEC frame: metres; x along desk wall from lattice front/base line (x=0); y from storefront glass (y=0); z up",
 gauge_note="No photo links the storefront to the desk wall, so the room depth (desk-wall y) cannot be measured from these photos. It is held at P7's 6.64 +-0.10 by a prior, and every y below moves with it. Distances measured from the desk wall are solid.",
 desk_wall=dict(y_stone_face=r(P['yD']),x=[r(P['xS']),r(P['xE'])]),
 lattice_wall=dict(x_front=0.0,x_stone_face=r(P['xS'])),
 end_wall=dict(x_slat_face=r(P['xE']),y=[r(yx(P['xE'])),r(P['yD'])],width_m=r(P['yD']-yx(P['xE'])),conf="width +-0.05 (solid); x +-0.2 (tied to overall scale)"),
 partition_room_face=dict(polyline=[[r(x),r(yx(x))] for x in xs],free_end=[r(P['xF']),r(yx(P['xF']))],junction_with_end_wall=[r(P['xE']),r(yx(P['xE']))],
   angle_deg_mean=r(np.degrees(np.arctan(P['pb']))),
   quadratic=dict(a=r(P['pa']),b=r(P['pb']),c=r(P['pc']),form="y = a + b(x-4) + c(x-4)^2"),
   bow_m=r(-P['pc']*((P['xE']-P['xF'])/2)**2), bow_sign="away from the room (toward the storefront) at mid-span; weak, the data allow 0..0.25",
   conf="angle +-1.5 deg; junction +-0.08 from the desk wall; free end x +-0.15 (seen only in IMG_4974)"),
 bench=dict(top_z=r(P['zB']),shape="crescent: ~0.55 deep at the rounded end round the free end, tapering to a point on the partition face",
   front_edge_z045=[[1.33,2.61],[1.57,2.86],[1.76,2.99],[1.99,3.10],[2.30,3.25],[2.47,3.32],[2.72,3.45],[2.93,3.54],[3.06,3.57]],
   tip_on_partition=[r(P['xpb0']),r(yx(P['xpb0']))],conf="+-0.08 (back-projected from IMG_4974 / IMG_4964 at z 0.45)"),
 heights=dict(soffit_underside=r(P['zS']),ceiling_field=r(P['zC']),credenza_top=r(P['zCr']),shelf_tops=[r(P['zS2']),r(P['zS1'])],storefront_head=r(P['zH']),
   conf="ceiling: P7's tile grid gives 3.12, a free fit here gives 3.35; kept as a soft prior -> overall scale uncertain ~3%"),
 desks=dict(front_y=r(P['yD']-P['dd']),depth=r(P['dd']),x_edges=[r(P['xD1L']),r(P['xD12']),r(P['xD23']),r(P['xD3R'])]),
 prints=dict(outer_w=r(P['pw']),outer_h=r(P['ph']),centers_x=[r(P['xP%sL'%k]+P['pw']/2) for k in 'ABC'],center_z=[r(P['zP%sT'%k]-P['ph']/2) for k in 'ABC']),
 credenza=dict(depth_from_end_wall=r(P['dC']),top_z=r(P['zCr']),right_end="follows the partition face"),
 shelves=dict(depth=r(P['dS']),tops_z=[r(P['zS2']),r(P['zS1'])]),
 ceiling_fixtures_xy=dict(supply_diffuser=[r(P['xDF']),r(P['yDF'])],smoke_detector_a=[r(P['xSM1']),r(P['ySM1'])],speaker_a=[r(P['xSPa']),r(P['ySPa'])],
   smoke_detector_b=[r(P['xSMb']),r(P['ySMb'])],downlight_b=[r(P['xDLb']),r(P['yDLb'])]),
 end_wall_outlet=dict(y=r(P['yOE']),z=r(P['zOE'])),
 storefront=dict(corner_x=r(P['xSC']),door_mullion_x=r(P['xSM']),hinge_jamb_x=r(P['xSJ']),head_z=r(P['zH']),
   conf="from IMG_4963 + video 7 s only; scale set by assumed camera heights (~1.6); head z +-0.15"),
 cameras={k:dict(pos=v['pos']) for k,v in {**C,**EXTRA}.items()})
json.dump(plan,open('/home/claude/sfo_sdf/contrib/s13-plan/plan_v2.json','w'),indent=1)
cams={k:v for k,v in {**C,**EXTRA}.items() if k.startswith('IMG')}
json.dump({"title":"Refined photo cameras (owned by S13). Keys override core/cams.json.","cameras":cams},open('/home/claude/sfo_sdf/scenes/cameras.json','w'),indent=1)
print(json.dumps(plan['partition_room_face'])); print(plan['end_wall'])
