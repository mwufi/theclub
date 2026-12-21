# work/joint.json -> scenes/video.json (cameraPath)
import sys,json,numpy as np
J=json.load(open(sys.argv[1])); out=sys.argv[2]
frames=[dict(t=round((int(k)-1)/12.0,4),src_frame=int(k),pos=[round(v,4) for v in J[k]['pos']],R_cv2world=np.round(np.array(J[k]['R']),6).tolist()) for k in sorted(J,key=int)]
sc=dict(title="S17 video walk-through: the phone video's camera path through the SDF room",include=["room.json"],
        cameraPath=dict(note="solved from the phone video (tools/video, contrib/s17-video). t in seconds at 12 fps; R_cv2world columns = camera right, down, forward in world (same as core/cams.json); f on the 1920 px side",
                        f_px_long=1575,long_px=1920,aspect=0.5625,portrait=True,fps=12,frames=frames))
json.dump(sc,open(out,'w'),indent=1); print(len(frames),'->',out)
