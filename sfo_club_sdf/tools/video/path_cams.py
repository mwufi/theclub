# scenes/video.json cameraPath -> a scene with one named camera per frame (v000..), for core/render.mjs --cam vNNN
import json,sys
v=json.load(open(sys.argv[1])); cp=v['cameraPath']; cams={}
for i,f in enumerate(cp['frames']):
    cams['v%03d'%i]=dict(pos=f['pos'],R_cv2world=f['R_cv2world'],f_px_long=cp['f_px_long'],long_px=cp['long_px'],portrait=True,aspect=cp['aspect'])
json.dump(dict(title='per-frame cameras of '+sys.argv[1],include=[sys.argv[3]],cameras=cams),open(sys.argv[2],'w'))
