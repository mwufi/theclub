#!/usr/bin/env node
// Single self-contained HTML viewer:  node core/build_html.mjs scenes/room.json out/sfo_sdf.html
// Controls: WASD/QE move, drag to look, 1-9 jump to photo cameras, P toggles path trace / preview,
// [ ] exposure.  Path tracing accumulates while the camera is still.
import fs from 'node:fs'; import path from 'node:path';
import { loadScene, buildShader, ROOT } from './assemble.mjs';
const [scenePath,outPath='out/sfo_sdf.html']=process.argv.slice(2);
const scene=loadScene(scenePath); const fragPV=buildShader(scene,{preview:true}); const fragPT=buildShader(scene,{wave:false}); // viewer: single-shader tracer (S15 split tracer is for offline renders)
const cams=Object.assign(JSON.parse(fs.readFileSync(path.join(ROOT,'core/cams.json'),'utf8')), scene.cameras||{}); for(const k in cams) cams[k].name=k;
const engine=fs.readFileSync(path.join(ROOT,'core/engine.js'),'utf8');
const html=`<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>${scene.title||'SFO Club — SDF'}</title>
<style>html,body{margin:0;height:100%;background:#111;color:#ddd;font:12px system-ui;overflow:hidden}canvas{width:100%;height:100%;display:block;image-rendering:auto}
#hud{position:fixed;left:8px;top:8px;background:#0008;padding:6px 8px;border-radius:6px;pointer-events:none;white-space:pre}</style></head><body>
<canvas id=c></canvas><div id=hud></div>
<script>${engine}</script>
<script>
const FRAG_PV=${JSON.stringify(fragPV)}; const FRAG_PT=${JSON.stringify(fragPT)}; let ptProg=null, pvProg=null; const SCENE=${JSON.stringify({...scene,modules:undefined})}; const CAMS=${JSON.stringify(cams)};
const c=document.getElementById('c'), hud=document.getElementById('hud'); const scale=${scene.viewerScale||0.5};
function size(){ return [Math.round(innerWidth*scale), Math.round(innerHeight*scale)]; }
const [W,H]=size(); c.width=W; c.height=H; SDF.init(c,FRAG_PV,SCENE); SDF.mode=1; pvProg=SDF.pt;
const names=Object.keys(CAMS); let cam=JSON.parse(JSON.stringify(CAMS[names.includes('IMG_4964')?'IMG_4964':names[0]]));
// yaw/pitch from the camera matrix
function toYP(R){ const f=[R[0][2],R[1][2],R[2][2]]; return [Math.atan2(f[1],f[0]), Math.asin(f[2])]; }
let [yaw,pitch]=toYP(cam.R_cv2world); let pos=[...cam.pos];
function apply(){ const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
  const f=[cy*cp,sy*cp,sp], r=[sy,-cy,0], d=[f[1]*r[2]-f[2]*r[1], f[2]*r[0]-f[0]*r[2], f[0]*r[1]-f[1]*r[0]];
  cam.pos=pos; cam.R_cv2world=[[r[0],d[0],f[0]],[r[1],d[1],f[1]],[r[2],d[2],f[2]]]; SDF.setCamera(cam); still=0; }
let still=0, keys={}, pt=false;
addEventListener('resize',()=>{ const [w,h]=size(); SDF.resize(w,h); apply(); });
addEventListener('keydown',e=>{ keys[e.key.toLowerCase()]=1; const n=parseInt(e.key); if(n>=1&&n<=names.length){ cam=JSON.parse(JSON.stringify(CAMS[names[n-1]])); [yaw,pitch]=toYP(cam.R_cv2world); pos=[...cam.pos]; apply(); }
  if(e.key==='p'){ pt=!pt; still=0; if(pt&&!ptProg){ SDF.setProgram(FRAG_PT); ptProg=SDF.pt; } SDF.pt=pt?ptProg:pvProg; SDF.reset(); } if(e.key==='['){SDF.exposure-=0.25;} if(e.key===']'){SDF.exposure+=0.25;} });
addEventListener('keyup',e=>keys[e.key.toLowerCase()]=0);
let drag=null; c.addEventListener('pointerdown',e=>drag=[e.clientX,e.clientY]); addEventListener('pointerup',()=>drag=null);
addEventListener('pointermove',e=>{ if(!drag) return; yaw-=(e.clientX-drag[0])*0.004; pitch=Math.max(-1.5,Math.min(1.5,pitch-(e.clientY-drag[1])*0.004)); drag=[e.clientX,e.clientY]; apply(); });
apply(); let last=performance.now();
function loop(t){ const dt=Math.min(0.05,(t-last)/1000); last=t; const sp=1.5*dt; let mv=false;
  const f=[Math.cos(yaw),Math.sin(yaw),0], r=[Math.sin(yaw),-Math.cos(yaw),0];
  const add=(v,s)=>{ pos=pos.map((p,i)=>p+v[i]*s); mv=true; };
  if(keys.w) add(f,sp); if(keys.s) add(f,-sp); if(keys.d) add(r,sp); if(keys.a) add(r,-sp); if(keys.e) add([0,0,1],sp); if(keys.q) add([0,0,1],-sp);
  if(mv) apply();
  SDF.mode = pt ? 0 : 1; if(!pt || mv) SDF.reset();
  SDF.spp=1; SDF.pass(0); SDF.display(); still++;
  hud.textContent=(pt?'path trace  spp '+SDF.samples:'preview (P = path trace)')+'\\n1-'+names.length+': '+names.join(' ')+'\\nWASD/QE move, drag look, [ ] exposure';
  requestAnimationFrame(loop); }
requestAnimationFrame(loop);
</script></body></html>`;
fs.mkdirSync(path.dirname(path.resolve(outPath)),{recursive:true}); fs.writeFileSync(outPath,html); console.log('wrote',outPath,(html.length/1024).toFixed(0)+' KB');
