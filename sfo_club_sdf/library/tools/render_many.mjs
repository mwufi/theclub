// Render many views of one scene with a single shader compile (the compile is most of a small render's
// cost in SwiftShader).  Same engine and shader as core/render.mjs; only the batching differs.
//   import { renderMany, lookAt } from './render_many.mjs'
//   await renderMany('scenes/demo_x.json', [{cam:{...}|'key', w:320, spp:32, mode:0, out:'a.png'}, ...])
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
import { loadScene, buildShader, ROOT } from '../../core/assemble.mjs';
const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

// camera in the core/cams.json schema from position + target (+ horizontal field of view in degrees)
export function lookAt(pos, target, hfov=30, aspect=4/3){
  const sub=(a,b)=>a.map((x,i)=>x-b[i]), nrm=a=>{const l=Math.hypot(...a); return a.map(x=>x/l);};
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  const f=nrm(sub(target,pos)); let r=cross(f,[0,0,1]); if(Math.hypot(...r)<1e-6) r=[1,0,0]; r=nrm(r);
  const d=cross(f,r);                                   // cv: x right, y down, z forward
  const R=[[r[0],d[0],f[0]],[r[1],d[1],f[1]],[r[2],d[2],f[2]]];
  const long=1000, w=aspect>=1?long:long*aspect;
  return {pos, R_cv2world:R, f_px_long: (w/2)/Math.tan(hfov*Math.PI/360)*(long/w), long_px:long, aspect, portrait:aspect<1, lookat:target};
}

export async function renderMany(scenePath, jobs, {log=console.log}={}){
  const scene = loadScene(scenePath);
  const cams = JSON.parse(fs.readFileSync(path.join(ROOT,'core/cams.json'),'utf8')); Object.assign(cams, scene.cameras||{});
  const needPT = jobs.some(j=>!j.mode), needPV = jobs.some(j=>j.mode>0);
  const fragPT = needPT ? buildShader(scene,{preview:false}) : null, fragPV = needPV ? buildShader(scene,{preview:true}) : null;
  const html=`<!doctype html><canvas id=c></canvas><script>${fs.readFileSync(path.join(ROOT,'core/engine.js'),'utf8')}</script>`;
  const tmp=path.join(ROOT,'out','_rmany_'+process.pid+'.html'); fs.mkdirSync(path.dirname(tmp),{recursive:true}); fs.writeFileSync(tmp,html);
  const browser=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,
    args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--disable-gpu-watchdog','--disable-features=GpuWatchdog']});
  const stats=[];
  try{
    const page=await browser.newPage(); page.on('pageerror',e=>log('[pageerror] '+e.message));
    page.on('console',m=>{ const t=m.text(); if(/error|ERROR/.test(t)) log('[page] '+t.slice(0,2000)); });
    await page.goto('file://'+tmp);
    // order: all path-traced jobs, then all preview jobs (one program switch)
    const order=[...jobs.filter(j=>!j.mode), ...jobs.filter(j=>j.mode>0)];
    let cur=null, lastLights=null;
    for(const j of order){
      const cam = typeof j.cam==='string' ? cams[j.cam] : j.cam; if(!cam) throw new Error('unknown camera '+j.cam);
      const W=j.w, H=j.h||Math.round(W/(cam.aspect||4/3)); const want=j.mode>0?'pv':'pt';
      const t0=Date.now();
      const sc = j.lights ? {...scene, lights:j.lights} : scene;     // per-job lights force a re-init
      await page.evaluate((frag,scene,cam,W,H,mode,first,switchTo)=>{
        const c=document.getElementById('c');
        if(first){ c.width=W; c.height=H; SDF.init(c,frag,scene); }
        else { if(switchTo) SDF.setProgram(frag); if(W!==SDF.W||H!==SDF.H) SDF.resize(W,H); }
        SDF.mode=mode; SDF.setCamera(cam); }, want==='pt'?fragPT:fragPV, sc, cam, W, H, j.mode||0, cur===null||!!j.lights||!!lastLights, cur!==null&&cur!==want);
      lastLights=j.lights;
      const tc=(Date.now()-t0)/1000; cur=want;
      const total=j.mode>0?1:(j.spp||32); let done=0;
      while(done<total){ const n=Math.min(j.batch||4,total-done);
        await page.evaluate((n,tile)=>{ SDF.spp=n; SDF.pass(tile); const g=SDF.gl; g.bindFramebuffer(g.FRAMEBUFFER,SDF.tex[SDF.cur].fb); g.readPixels(0,0,1,1,g.RGBA,g.FLOAT,new Float32Array(4)); }, n, j.tile||128);
        done+=n; }
      const png=await page.evaluate(()=>{ SDF.display(); return SDF.canvas.toDataURL('image/png'); });
      fs.mkdirSync(path.dirname(path.resolve(j.out)),{recursive:true}); fs.writeFileSync(j.out, Buffer.from(png.split(',')[1],'base64'));
      const s={out:j.out, w:W, h:H, mode:j.mode||0, spp:total, setup_s:+tc.toFixed(1), total_s:+((Date.now()-t0)/1000).toFixed(1)}; stats.push(s);
      log(`  ${path.relative(ROOT,j.out)}  ${W}x${H} ${j.mode?'mode '+j.mode:total+' spp'}  ${s.total_s}s (setup ${s.setup_s}s)`);
    }
  } finally { await browser.close(); fs.rmSync(tmp,{force:true}); }
  return stats;
}
