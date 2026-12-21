#!/usr/bin/env node
// S12: single self-contained HTML viewer with realtime baked-GI rendering (default) and the progressive path tracer (R).
//   node bake/build_viewer.mjs scenes/room.json --bake out/room.bake.json --out out/sfo_sdf.html
// Controls: WASD/QE move (shift = fast), drag look, 1-9/0 photo cameras, R realtime <-> path trace, G GI on/off,
//   B cycle buffers (full/direct/indirect/AO/albedo/normals/probes), [ ] exposure, - = resolution, H hud,
//   V play/pause the video walk-through, , . step its frames, F its start (when the scene or --path has a cameraPath:
//   S17's solved phone-video path, schema in scenes/video.json).
import fs from 'node:fs'; import path from 'node:path';
import { loadScene, ROOT } from '../core/assemble.mjs';
import { shaderParts, gridOf, rtLib } from './shaders.mjs';
const HERE=path.dirname(new URL(import.meta.url).pathname);
const argv=process.argv.slice(2); const opt={out:'out/sfo_sdf.html'};
const scenePath=argv.find(a=>!a.startsWith('--')&&a.endsWith('.json'));
for(let i=0;i<argv.length;i++) if(argv[i].startsWith('--')){ opt[argv[i].slice(2)]=argv[i+1]; i++; }
const scene=loadScene(scenePath); const parts=shaderParts(scene);
const cams=Object.assign(JSON.parse(fs.readFileSync(path.join(ROOT,'core/cams.json'),'utf8')), scene.cameras||{});
const bake=opt.bake?JSON.parse(fs.readFileSync(opt.bake,'utf8')):null;
const cameraPath=opt.path?loadScene(opt.path).cameraPath:scene.cameraPath;
if(bake){ const g=gridOf(scene); if(JSON.stringify(g)!==JSON.stringify(bake.grid)) console.warn('note: bake grid differs from the scene default grid (fine if baked with --spacing)'); }
const js=s=>JSON.stringify(s).replace(/<\/script/gi,'<\\/script');
const html=`<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>${scene.title||'SFO Club — SDF'}</title>
<style>html,body{margin:0;height:100%;background:#111;color:#ddd;font:12px system-ui;overflow:hidden}canvas{width:100%;height:100%;display:block;touch-action:none}
#hud{position:fixed;left:8px;top:8px;background:#000a;padding:6px 8px;border-radius:6px;pointer-events:none;white-space:pre;line-height:1.4}</style></head><body>
<canvas id=c></canvas><div id=hud>compiling shaders…</div>
<script>${fs.readFileSync(path.join(ROOT,'core/engine.js'),'utf8')}</script>
<script>${fs.readFileSync(path.join(HERE,'rt_engine.js'),'utf8')}</script>
<script>
const BASE=${js(parts.base)}, PT_TAIL=${js(parts.pt)}, RT_TAIL=${js(rtLib(parts)+'\n'+parts.rt)};
const SCENE=${js({...scene,modules:undefined,cameraPath:undefined})}; const VPATH=${cameraPath?js(cameraPath):'null'}; const CAMS=${js(cams)}; const BAKE=${bake?js(bake):'null'};
const HEADLESS=location.hash.includes('headless');
const c=document.getElementById('c'), hud=document.getElementById('hud');
let scale=SCENE.viewerScale||0.6, mode='rt', ptReady=false, views=['full','direct','indirect','AO','albedo','normals','probes'];
const dpr=Math.min(devicePixelRatio||1,2);
function size(){ return [Math.max(64,Math.round(innerWidth*dpr*scale)), Math.max(64,Math.round(innerHeight*dpr*scale))]; }
let [W,H]=HEADLESS?[300,400]:size(); c.width=W; c.height=H;
SDF.init(c,BASE+PT_TAIL,SCENE);   // gl, lights, camera, tone map; the path tracer itself compiles on first use (R)
SDFRT.init(SDF,BASE+RT_TAIL);
const ready=BAKE?SDFRT.loadProbes(BAKE):Promise.resolve();
function ensurePT(){ ptReady=true; }
const names=Object.keys(CAMS); let cam=JSON.parse(JSON.stringify(CAMS[names.includes('IMG_4964')?'IMG_4964':names[0]]));
function toYP(R){ const f=[R[0][2],R[1][2],R[2][2]]; return [Math.atan2(f[1],f[0]), Math.asin(Math.max(-1,Math.min(1,f[2])))]; }
let [yaw,pitch]=toYP(cam.R_cv2world); let pos=[...cam.pos];
function apply(){ const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
  const f=[cy*cp,sy*cp,sp], r=[sy,-cy,0], d=[f[1]*r[2]-f[2]*r[1], f[2]*r[0]-f[0]*r[2], f[0]*r[1]-f[1]*r[0]]; // down = forward x right (core/build_html.mjs negates this: upside-down image)
  cam.pos=pos; cam.R_cv2world=[[r[0],d[0],f[0]],[r[1],d[1],f[1]],[r[2],d[2],f[2]]]; SDF.setCamera(cam); still=0; }
function jump(name){ cam=JSON.parse(JSON.stringify(CAMS[name])); [yaw,pitch]=toYP(cam.R_cv2world); pos=[...cam.pos]; SDF.setCamera(cam); still=0; }
let still=0, keys={};
// ---- video walk-through (S17 cameraPath): frames {t,pos,R_cv2world}, interpolated (lerp + normalised quaternion) ----
let playing=false, tp=0, tp0=0, pidx=-1;
function m2q(M){ const [a,b,c]=M; const tr=a[0]+b[1]+c[2]; let w,x,y,z;
  if(tr>0){ const s=Math.sqrt(tr+1)*2; w=s/4; x=(c[1]-b[2])/s; y=(a[2]-c[0])/s; z=(b[0]-a[1])/s; }
  else if(a[0]>b[1]&&a[0]>c[2]){ const s=Math.sqrt(1+a[0]-b[1]-c[2])*2; w=(c[1]-b[2])/s; x=s/4; y=(a[1]+b[0])/s; z=(a[2]+c[0])/s; }
  else if(b[1]>c[2]){ const s=Math.sqrt(1+b[1]-a[0]-c[2])*2; w=(a[2]-c[0])/s; x=(a[1]+b[0])/s; y=s/4; z=(b[2]+c[1])/s; }
  else { const s=Math.sqrt(1+c[2]-a[0]-b[1])*2; w=(b[0]-a[1])/s; x=(a[2]+c[0])/s; y=(b[2]+c[1])/s; z=s/4; } return [w,x,y,z]; }
const q2m=([w,x,y,z])=>[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]];
const PQ=VPATH?VPATH.frames.map(f=>m2q(f.R_cv2world)):[];
function showPath(t){ const fr=VPATH.frames; let i=0; while(i<fr.length-2&&fr[i+1].t<=t) i++; const a=fr[i],b=fr[i+1];
  const u=Math.max(0,Math.min(1,(t-a.t)/(b.t-a.t))); let qa=PQ[i], qb=PQ[i+1]; if(qa.reduce((s,v,k)=>s+v*qb[k],0)<0) qb=qb.map(v=>-v);
  let qq=qa.map((v,k)=>v*(1-u)+qb[k]*u); const n=Math.hypot(...qq); qq=qq.map(v=>v/n);
  cam={...cam, pos:a.pos.map((v,k)=>v*(1-u)+b.pos[k]*u), R_cv2world:q2m(qq), f_px_long:VPATH.f_px_long, long_px:VPATH.long_px};
  pos=[...cam.pos]; [yaw,pitch]=toYP(cam.R_cv2world); SDF.setCamera(cam); still=0; pidx=i; tp=t; }
function setScale(s){ scale=Math.max(0.2,Math.min(1,s)); const [w,h]=size(); SDF.resize(w,h); SDF.setCamera(cam); SDFRT.reset(); still=0; }
addEventListener('resize',()=>{ if(!HEADLESS) setScale(scale); });
addEventListener('keydown',e=>{ const k=e.key.toLowerCase(); keys[k]=1; const n=e.key==='0'?10:parseInt(e.key); if(n>=1&&n<=names.length) jump(names[n-1]);
  if(k==='r'){ mode=mode==='rt'?'pt':'rt'; if(mode==='pt') ensurePT(); SDF.reset(); SDFRT.reset(); still=0; }
  if(k==='g'){ SDFRT.gi=SDFRT.gi>0?0:1; SDFRT.reset(); }
  if(k==='b'){ SDFRT.view=(SDFRT.view+1)%views.length; SDFRT.reset(); }
  if(VPATH){ if(k==='v'){ playing=!playing; tp0=performance.now()/1000-tp; } if(k==='f'){ playing=false; showPath(0); }
    if(k===','||k==='.'){ playing=false; const fr=VPATH.frames; const j=Math.max(0,Math.min(fr.length-1,(pidx<0?0:pidx)+(k==='.'?1:-1))); showPath(fr[j].t); } }
  if(k==='h') hud.style.display=hud.style.display==='none'?'':'none';
  if(e.key==='['){SDF.exposure-=0.25;} if(e.key===']'){SDF.exposure+=0.25;}
  if(e.key==='-') setScale(scale/1.2); if(e.key==='='||e.key==='+') setScale(scale*1.2); });
addEventListener('keyup',e=>keys[e.key.toLowerCase()]=0);
let drag=null; c.addEventListener('pointerdown',e=>{drag=[e.clientX,e.clientY]; c.setPointerCapture(e.pointerId);}); addEventListener('pointerup',()=>drag=null);
addEventListener('pointermove',e=>{ if(!drag) return; yaw-=(e.clientX-drag[0])*0.004; pitch=Math.max(-1.5,Math.min(1.5,pitch-(e.clientY-drag[1])*0.004)); drag=[e.clientX,e.clientY]; apply(); });
let last=performance.now(), ft=16, adaptN=0;
function step(dt){ const sp=(keys.shift?4:1.5)*dt; let mv=false;
  const f=[Math.cos(yaw),Math.sin(yaw),0], r=[Math.sin(yaw),-Math.cos(yaw),0];
  const add=(v,s)=>{ pos=pos.map((p,i)=>p+v[i]*s); mv=true; };
  if(keys.w) add(f,sp); if(keys.s) add(f,-sp); if(keys.d) add(r,sp); if(keys.a) add(r,-sp); if(keys.e) add([0,0,1],sp); if(keys.q) add([0,0,1],-sp);
  if(mv){ playing=false; apply(); }
  if(playing&&VPATH){ const T=VPATH.frames[VPATH.frames.length-1].t; showPath((performance.now()/1000-tp0)%T); }
  if(mode==='rt'){ if(still<2048){ SDFRT.frame(); } SDFRT.display(); }
  else { SDF.mode=0; SDF.spp=1; SDF.pass(0); SDF.display(); }
  still++; }
function loop(t){ const dt=Math.min(0.05,(t-last)/1000); ft=ft*0.9+(t-last)*0.1; last=t; step(dt);
  // dynamic resolution while moving (resizing restarts accumulation, so not while still)
  if(mode==='rt' && still<3 && ++adaptN>20){ if(ft>45&&scale>0.25){ setScale(scale/1.15); adaptN=0; } else if(ft<22&&scale<0.95){ setScale(scale*1.1); adaptN=0; } }
  hud.textContent=(mode==='rt'?'realtime · baked GI'+(BAKE?'':' (no bake!)')+' · '+views[SDFRT.view]+(SDFRT.gi?'':' · GI off')+' · frames '+Math.min(still,2048):'path trace · spp '+SDF.samples)
    +'  ·  '+SDF.W+'x'+SDF.H+' · '+ft.toFixed(0)+' ms\\n1-9,0 cameras: '+names.slice(0,10).join(' ')
    +'\\nWASD/QE move (shift fast), drag look, R path trace, G GI, B buffers, [ ] exposure, - = res, H hud'+(VPATH?'\\nvideo walk-through: V play/pause, , . step, F start'+(pidx>=0?'  t='+tp.toFixed(2)+'s':''):'');
  requestAnimationFrame(loop); }
window.V={ ready, jump, setSize(w,h){ SDF.resize(w,h); SDF.setCamera(cam); SDFRT.reset(); },
  run(n,tile=0){ for(let i=0;i<n;i++){ if(mode==='rt') SDFRT.frame(tile); else { SDF.mode=0; SDF.spp=1; SDF.pass(tile); } } const g=SDF.gl; g.readPixels(0,0,1,1,g.RGBA,g.FLOAT,new Float32Array(4)); },
  hdr(){ const g=SDF.gl, R=SDFRT; g.bindFramebuffer(g.FRAMEBUFFER,R.sets[R.cur].fb); g.readBuffer(g.COLOR_ATTACHMENT0); const a=new Float32Array(R.W*R.H*4); g.readPixels(0,0,R.W,R.H,g.RGBA,g.FLOAT,a); return Array.from(a); },
  lost(){ return SDF.gl.isContextLost(); },
  png(){ if(mode==='rt') SDFRT.display(); else SDF.display(); return c.toDataURL('image/png'); },
  set(k,v){ SDFRT[k]=v; SDFRT.reset(); }, mode(m){ mode=m; if(m==='pt') ensurePT(); SDF.reset(); SDFRT.reset(); },
  path(t){ showPath(t); },
  move(dx,dy,dz,dyaw){ pos=[pos[0]+dx,pos[1]+dy,pos[2]+dz]; yaw+=dyaw||0; apply(); } };
ready.then(()=>{ if(!HEADLESS){ apply(); requestAnimationFrame(loop); } else { SDF.setCamera(cam); } });
</script></body></html>`;
fs.mkdirSync(path.dirname(path.resolve(opt.out)),{recursive:true}); fs.writeFileSync(opt.out,html);
console.log('wrote',opt.out,(html.length/1024).toFixed(0)+' KB'+(bake?'':' (no bake: GI off)'));
