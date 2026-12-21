#!/usr/bin/env node
// Render a camera path with ONE Chrome + ONE shader compile.
//   node tools/video/render_path.mjs scenes/video.json --w 270 --mode 1 --outdir renders/video/prev [--spp 16 --batch 4]
//        [--from 0 --to 85 --every 1] [--hdr 1]
// Camera path = scene.cameraPath = {f_px_long, long_px, aspect, fps, frames:[{t,pos,R_cv2world}]}
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
import { loadScene, buildShader, ROOT } from '../../core/assemble.mjs';
const require=createRequire(import.meta.url);
const puppeteer=require('puppeteer-core');
const argv=process.argv.slice(2); const opt={w:270,spp:16,mode:1,tile:256,batch:4,outdir:'renders/video/prev',from:0,to:1e9,every:1};
const scenePath=argv.find(a=>!a.startsWith('--')&&a.endsWith('.json'));
for(let i=0;i<argv.length;i++) if(argv[i].startsWith('--')){ const k=argv[i].slice(2); const v=argv[i+1]; opt[k]=isNaN(+v)?v:+v; i++; }
const scene=loadScene(scenePath); const cp=scene.cameraPath; if(!cp) throw new Error('scene has no cameraPath');
const W=opt.w, H=opt.h||Math.round(W/(cp.aspect||0.5625));
for(const k of ['exposure','look','maxBounce']) if(opt[k]!==undefined) scene[k]=opt[k];
const frag=buildShader(scene,{preview:opt.mode>0});
const html=`<!doctype html><canvas id=c></canvas><script>${fs.readFileSync(path.join(ROOT,'core/engine.js'),'utf8')}</script>`;
const tmp=path.join(ROOT,'out','_vpath_'+process.pid+'.html'); fs.mkdirSync(path.dirname(tmp),{recursive:true}); fs.writeFileSync(tmp,html);
fs.mkdirSync(opt.outdir,{recursive:true});
const browser=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,
  args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--disable-gpu-watchdog','--disable-features=GpuWatchdog']});
try{
  const page=await browser.newPage(); page.on('pageerror',e=>console.error('[pageerror]',e.message));
  await page.goto('file://'+tmp); let t0=Date.now();
  await page.evaluate((frag,scene,W,H,mode)=>{ const c=document.getElementById('c'); c.width=W;c.height=H; SDF.init(c,frag,scene); SDF.mode=mode; }, frag, scene, W, H, opt.mode);
  console.log(`init ${((Date.now()-t0)/1000).toFixed(1)}s`);
  const frames=cp.frames;
  for(let k=opt.from;k<=Math.min(opt.to,frames.length-1);k+=opt.every){
    const fn=path.join(opt.outdir,`r_${String(k).padStart(3,'0')}.png`);
    if(opt.skip && fs.existsSync(fn)) continue;
    t0=Date.now(); const f=frames[k];
    const cam={pos:f.pos,R_cv2world:f.R_cv2world,f_px_long:cp.f_px_long,long_px:cp.long_px};
    await page.evaluate(cam=>SDF.setCamera(cam),cam);
    const total=opt.mode===0?opt.spp:1; let done=0;
    while(done<total){ const n=Math.min(opt.batch,total-done);
      await page.evaluate((n,tile)=>{ SDF.spp=n; SDF.pass(tile); const g=SDF.gl; g.bindFramebuffer(g.FRAMEBUFFER,SDF.tex[SDF.cur].fb); g.readPixels(0,0,1,1,g.RGBA,g.FLOAT,new Float32Array(4)); }, n, opt.tile);
      done+=n; }
    const png=await page.evaluate(()=>{ SDF.display(); return SDF.canvas.toDataURL('image/png'); });
    fs.writeFileSync(fn, Buffer.from(png.split(',')[1],'base64'));
    if(opt.hdr){ const a=await page.evaluate(()=>Array.from(SDF.readHDR())); const out=new Float32Array(W*H*3);
      for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const i=((H-1-y)*W+x)*4, o=(y*W+x)*3; const s=a[i+3]||1; out[o]=a[i]/s; out[o+1]=a[i+1]/s; out[o+2]=a[i+2]/s; }
      fs.writeFileSync(fn.replace('.png','.f32'), Buffer.concat([Buffer.from(`${W} ${H}\n`), Buffer.from(out.buffer)])); }
    console.log(`frame ${k} ${((Date.now()-t0)/1000).toFixed(1)}s`);
  }
} finally { await browser.close(); fs.rmSync(tmp,{force:true}); }
