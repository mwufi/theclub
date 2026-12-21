#!/usr/bin/env node
// Single-file viewer that can PLAY the video camera path:  node tools/video/build_player.mjs scenes/video.json out/sfo_sdf_video.html
// = core/build_html.mjs output + a small player: V plays/pauses the cameraPath (looping, real time), , . step frames,
// F jumps to the path start. Free-fly controls of the base viewer still work while paused.
import fs from 'node:fs'; import path from 'node:path'; import { execFileSync } from 'node:child_process';
import { loadScene, ROOT } from '../../core/assemble.mjs';
const [scenePath,outPath='out/sfo_sdf_video.html']=process.argv.slice(2);
const cp=loadScene(scenePath).cameraPath; if(!cp) throw new Error('no cameraPath in '+scenePath);
const tmp=path.join(ROOT,'out','_player_base.html');
execFileSync('node',[path.join(ROOT,'core/build_html.mjs'),scenePath,tmp],{stdio:'inherit'});
let html=fs.readFileSync(tmp,'utf8'); fs.rmSync(tmp);
const player=`<script>
const VPATH=${JSON.stringify(cp)};
(function(){
  const fr=VPATH.frames, T=fr[fr.length-1].t; let playing=false, t0=0, tp=0, idx=-1;
  const q=(m)=>{ const [a,b,c]=[m[0],m[1],m[2]]; const tr=a[0]+b[1]+c[2]; let w,x,y,z;
    if(tr>0){ const s=Math.sqrt(tr+1)*2; w=s/4; x=(c[1]-b[2])/s; y=(a[2]-c[0])/s; z=(b[0]-a[1])/s; }
    else if(a[0]>b[1]&&a[0]>c[2]){ const s=Math.sqrt(1+a[0]-b[1]-c[2])*2; w=(c[1]-b[2])/s; x=s/4; y=(a[1]+b[0])/s; z=(a[2]+c[0])/s; }
    else if(b[1]>c[2]){ const s=Math.sqrt(1+b[1]-a[0]-c[2])*2; w=(a[2]-c[0])/s; x=(a[1]+b[0])/s; y=s/4; z=(b[2]+c[1])/s; }
    else { const s=Math.sqrt(1+c[2]-a[0]-b[1])*2; w=(b[0]-a[1])/s; x=(a[2]+c[0])/s; y=(b[2]+c[1])/s; z=s/4; } return [w,x,y,z]; };
  const m=([w,x,y,z])=>[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]];
  const Q=fr.map(f=>q(f.R_cv2world));
  function at(t){ let i=0; while(i<fr.length-2&&fr[i+1].t<=t) i++; const a=fr[i],b=fr[i+1]; const u=Math.max(0,Math.min(1,(t-a.t)/(b.t-a.t)));
    let qa=Q[i], qb=Q[i+1]; if(qa[0]*qb[0]+qa[1]*qb[1]+qa[2]*qb[2]+qa[3]*qb[3]<0) qb=qb.map(v=>-v);
    let qq=qa.map((v,k)=>v*(1-u)+qb[k]*u); const n=Math.hypot(...qq); qq=qq.map(v=>v/n);
    return {pos:a.pos.map((v,k)=>v*(1-u)+b.pos[k]*u), R:m(qq), i}; }
  function show(t){ const s=at(t); cam={...cam, pos:s.pos, R_cv2world:s.R, f_px_long:VPATH.f_px_long, long_px:VPATH.long_px};
    pos=[...s.pos]; [yaw,pitch]=toYP(s.R); SDF.setCamera(cam); idx=s.i; tp=t; }
  addEventListener('keydown',e=>{ const k=e.key.toLowerCase();
    if(k==='v'){ playing=!playing; t0=performance.now()/1000-tp; }
    if(k==='f'){ playing=false; show(0); }
    if(k===','||k==='.'){ playing=false; const j=Math.max(0,Math.min(fr.length-1,(idx<0?0:idx)+(k==='.'?1:-1))); show(fr[j].t); } });
  const hud=document.getElementById('hud');
  function tick(){ if(playing){ show((performance.now()/1000-t0)%T); }
    hud.dataset.v='video path: V play/pause, , . step, F start'+(idx>=0?'   t='+tp.toFixed(2)+'s':'');
    if(!hud.textContent.includes('video path')) hud.textContent+='\\n'+hud.dataset.v; requestAnimationFrame(tick); }
  requestAnimationFrame(tick);
})();
</script>`;
html=html.replace('</body></html>', player+'</body></html>');
fs.mkdirSync(path.dirname(path.resolve(outPath)),{recursive:true}); fs.writeFileSync(outPath,html); console.log('wrote',outPath,(html.length/1024).toFixed(0)+' KB');
