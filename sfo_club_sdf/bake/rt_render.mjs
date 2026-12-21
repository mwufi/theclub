#!/usr/bin/env node
// Headless test of the built viewer (SwiftShader): renders N realtime frames from a camera and saves a PNG.
//   node bake/rt_render.mjs out/sfo_sdf.html --cam IMG_4964 --w 300 --frames 64 --out out/rt.png [--view 0] [--gi 1] [--move 0.02]
// --move d: move the camera by d metres per frame (tests reprojection / ghosting)
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
const require=createRequire(import.meta.url); const puppeteer=require('puppeteer-core');
const argv=process.argv.slice(2); const opt={cam:'IMG_4964',w:300,frames:64,out:'out/rt.png',view:0,gi:1,move:0,mode:'rt',tile:100};
const htmlPath=argv.find(a=>!a.startsWith('--')&&a.endsWith('.html'));
for(let i=0;i<argv.length;i++) if(argv[i].startsWith('--')){ const k=argv[i].slice(2), v=argv[i+1]; opt[k]=isNaN(+v)?v:+v; i++; }
const browser=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,
  args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--disable-gpu-watchdog','--disable-features=GpuWatchdog']});
try{
  const page=await browser.newPage(); page.on('pageerror',e=>console.error('[pageerror]',e.message));
  page.on('console',m=>{ const t=m.text(); if(!/GPU stall/.test(t)) console.log('[page]',t); });
  const t0=Date.now(); await page.goto('file://'+path.resolve(htmlPath)+'#headless'); await page.evaluate(()=>V.ready);
  console.log(`loaded + compiled in ${((Date.now()-t0)/1000).toFixed(1)}s`);
  const asp=await page.evaluate(c=>CAMS[c].aspect||4/3, opt.cam); const H=opt.h||Math.round(opt.w/asp);
  await page.evaluate((c,w,h,view,gi,mode)=>{ V.mode(mode); V.setSize(w,h); V.jump(c); V.set('view',view); V.set('gi',gi); }, opt.cam,opt.w,H,opt.view,opt.gi,opt.mode);
  const t1=Date.now(); let first=0;
  for(let i=0;i<opt.frames;i++){ if(opt.move) await page.evaluate(d=>V.move(d,d*0.5,0,0), opt.move); await page.evaluate(t=>V.run(1,t),opt.tile); if(i===0) first=Date.now()-t1; }
  const ms=(Date.now()-t1)/opt.frames; if(await page.evaluate(()=>V.lost())) throw new Error('WebGL context lost');
  const png=await page.evaluate(()=>V.png()); fs.mkdirSync(path.dirname(path.resolve(opt.out)),{recursive:true});
  fs.writeFileSync(opt.out,Buffer.from(png.split(',')[1],'base64'));
  if(opt.hdr){ const a=await page.evaluate(()=>V.hdr()); const W=opt.w; const out=new Float32Array(W*H*3);
    for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const i=((H-1-y)*W+x)*4, o=(y*W+x)*3; out[o]=a[i]; out[o+1]=a[i+1]; out[o+2]=a[i+2]; }
    fs.writeFileSync(opt.hdr, Buffer.concat([Buffer.from(`${W} ${H}\n`), Buffer.from(out.buffer)])); }
  console.log(`wrote ${opt.out} ${opt.w}x${H}: ${opt.frames} frames, ${ms.toFixed(0)} ms/frame on SwiftShader (first ${first} ms)`);
} finally { await browser.close(); }
