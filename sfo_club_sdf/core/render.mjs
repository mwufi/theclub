#!/usr/bin/env node
// Headless render (v1):
//   node core/render.mjs scenes/room.json --cam IMG_4964 --w 450 --spp 32 --out out/x.png
// Options:
//   --mode 0..5     0 path trace (default), 1 fast preview, 2 normals, 3 albedo, 4 material ids, 5 light-selection heat map
//   --procs N       Chrome processes for path tracing (default 4). SwiftShader uses one core per process, so
//                   N processes render N disjoint sample ranges in parallel and are summed (near-linear speed-up).
//   --batch N       samples per draw (default 4); --tile px scissor tile per draw (default 128)
//   --denoise X     auto (default: OIDN if tools/oidn exists, else a-trous) | oidn | atrous | 0
//   --raw path.png  also write the un-denoised image
//   --hdr out.f32   linear float RGB of the final (denoised) image, header "W H\n", top-down rows
//   --aov prefix    also write prefix_albedo.png / prefix_normal.png
//   --exposure S --look L --maxBounce B --omega W   override scene values
//   --dumpShader f  write the assembled fragment shader
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { loadScene, buildShader, ROOT } from './assemble.mjs';
const require=createRequire(import.meta.url);
const puppeteer=require('puppeteer-core');
const argv=process.argv.slice(2); const opt={w:768,spp:32,mode:0,tile:128,batch:4,cam:'IMG_4964',out:'out/render.png',procs:4,denoise:'auto'};
const scenePath=argv.find(a=>!a.startsWith('--')&&a.endsWith('.json'));
for(let i=0;i<argv.length;i++) if(argv[i].startsWith('--')){ const k=argv[i].slice(2); const v=argv[i+1]; opt[k]=isNaN(+v)?v:+v; i++; }
const scene=loadScene(scenePath);
const cams=JSON.parse(fs.readFileSync(path.join(ROOT,'core/cams.json'),'utf8'));
Object.assign(cams, scene.cameras||{});
const cam=cams[opt.cam]; if(cam) cam.name=opt.cam; if(!cam) throw new Error('unknown camera '+opt.cam+'; have '+Object.keys(cams));
const W=opt.w, H=opt.h||Math.round(W/(cam.aspect||4/3));
for(const k of ['exposure','look','maxBounce','omega']) if(opt[k]!==undefined) scene[k]=opt[k];
const frag=buildShader(scene);
if(opt.dumpShader) fs.writeFileSync(opt.dumpShader,frag);
const html=`<!doctype html><canvas id=c></canvas><script>${fs.readFileSync(path.join(ROOT,'core/engine.js'),'utf8')}
window.b64f=a=>{ const u=new Uint8Array(a.buffer); let s=''; for(let i=0;i<u.length;i+=0x8000) s+=String.fromCharCode.apply(null,u.subarray(i,i+0x8000)); return btoa(s); };
window.f64b=s=>{ const b=atob(s); const u=new Uint8Array(b.length); for(let i=0;i<b.length;i++) u[i]=b.charCodeAt(i); return new Float32Array(u.buffer); };
</script>`;
const tmp=path.join(ROOT,'out','_render_'+process.pid+'.html'); fs.mkdirSync(path.dirname(tmp),{recursive:true}); fs.writeFileSync(tmp,html);
const toF32=s=>{ const b=Buffer.from(s,'base64'); return new Float32Array(b.buffer,b.byteOffset,b.length/4); };
const t0=Date.now(); const secs=()=>((Date.now()-t0)/1000).toFixed(1)+'s';
const nProc=opt.mode===0?Math.max(1,Math.min(opt.procs,opt.spp)):1;
const launch=()=>puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,
  args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--disable-gpu-watchdog','--disable-features=GpuWatchdog']});
const browsers=[];
try{
  // ---- start N renderers, each with its own slice of the sample sequence ----
  const per=[...Array(nProc)].map((_,k)=>Math.floor(opt.spp/nProc)+(k<opt.spp%nProc?1:0));
  const bases=per.map((_,k)=>per.slice(0,k).reduce((a,b)=>a+b,0));
  // SwiftShader's compile of a big scene peaks at several GB per process: limit simultaneous compiles by free memory
  const big=frag.length>60000; let inFlight=0;
  const slot=async()=>{ for(;;){ const free=os.freemem(); if(inFlight===0 || !big || free>(opt.compileGB??6)*1e9){ inFlight++; return; } await new Promise(r=>setTimeout(r,1000)); } };
  const pages=await Promise.all(per.map(async(n,k)=>{
    await new Promise(r=>setTimeout(r,k*1500)); await slot();
    const b=await launch(); browsers.push(b); const page=await b.newPage();
    page.on('console',m=>{ const t=m.text(); if(!/GL Driver Message|GPU stall/.test(t)) console.log(`[page${k}]`,t); }); page.on('pageerror',e=>console.error('[pageerror]',e.message));
    await page.goto('file://'+tmp);
    await page.evaluate((frag,scene,cam,W,H,mode,base)=>{ const c=document.getElementById('c'); c.width=W;c.height=H; SDF.init(c,frag,scene); SDF.mode=mode; SDF.setCamera(cam); SDF.sampleBase=base; SDF.warmup(); }, frag, scene, cam, W, H, opt.mode, bases[k]);
    await new Promise(r=>setTimeout(r,3000)); inFlight--;   // let the compiler's memory drain
    const lost=await page.evaluate(()=>SDF.gl.isContextLost()); if(lost) throw new Error('WebGL context lost in process '+k+' (shader too big for SwiftShader, or out of memory: try --procs 1)');
    return page; }));
  console.log(`compiled in ${nProc} process(es) ${secs()}`);
  const total=opt.mode===0?opt.spp:1; let doneAll=0; const tR=Date.now();
  await Promise.all(pages.map(async(page,k)=>{ const tot=opt.mode===0?per[k]:1; let done=0;
    while(done<tot){ const n=Math.min(opt.batch,tot-done);
      await page.evaluate((n,tile)=>{ SDF.spp=n; SDF.pass(tile); const g=SDF.gl; g.bindFramebuffer(g.FRAMEBUFFER,SDF.tex[SDF.cur].fb); g.readPixels(0,0,1,1,g.RGBA,g.FLOAT,new Float32Array(4)); }, n, opt.tile);
      done+=n; doneAll+=n; if(k===0) console.log(`spp ${doneAll}/${total}  ${secs()}`); } }));
  const rtime=(Date.now()-tR)/1000;
  console.log(`rendered ${total} spp in ${rtime.toFixed(1)}s  (${(rtime/total*nProc).toFixed(2)} s per spp per process, ${(W*H*total/rtime/1000).toFixed(1)}k samples/s)`);
  // ---- gather and sum ----
  const parts=await Promise.all(pages.map(p=>p.evaluate(()=>{ const [a1,a2]=SDF.readAux(); return [b64f(SDF.readHDR()),b64f(a1),b64f(a2)]; })));
  const N=W*H; const col=new Float32Array(N*4), aux1=new Float32Array(N*4), aux2=new Float32Array(N*4);
  for(const pr of parts){ const [c,a,b]=pr.map(toF32); for(let i=0;i<N*4;i++){ col[i]+=c[i]; aux1[i]+=a[i]; aux2[i]+=b[i]; } }
  // per-pixel averages (rows bottom-up, as GL reads them)
  const img=new Float32Array(N*3), alb=new Float32Array(N*3), nrm=new Float32Array(N*3), dep=new Float32Array(N), vari=new Float32Array(N);
  for(let i=0;i<N;i++){ const s=col[i*4+3]||1; let l=0;
    for(let c=0;c<3;c++){ img[i*3+c]=col[i*4+c]/s; alb[i*3+c]=aux1[i*4+c]/s; nrm[i*3+c]=aux2[i*4+c]/s; }
    l=0.2126*img[i*3]+0.7152*img[i*3+1]+0.0722*img[i*3+2];
    const nl=Math.hypot(nrm[i*3],nrm[i*3+1],nrm[i*3+2])||1; for(let c=0;c<3;c++) nrm[i*3+c]/=nl;
    dep[i]=aux2[i*4+3]/s; vari[i]=Math.max(0,aux1[i*4+3]/s-l*l)/s; }
  const page=pages[0];
  const show=async(rgb,file)=>{ const a=new Float32Array(N*4); for(let i=0;i<N;i++){ a[i*4]=rgb[i*3]; a[i*4+1]=rgb[i*3+1]; a[i*4+2]=rgb[i*3+2]; a[i*4+3]=1; }
    const png=await page.evaluate(s=>{ SDF.loadHDR(f64b(s)); SDF.display(); return SDF.canvas.toDataURL('image/png'); }, Buffer.from(a.buffer).toString('base64'));
    fs.mkdirSync(path.dirname(path.resolve(file)),{recursive:true}); fs.writeFileSync(file, Buffer.from(png.split(',')[1],'base64')); };
  let final=img;
  if(opt.mode===0){
    if(opt.raw) await show(img,opt.raw);
    const cs=await page.evaluate(()=>SDF.cs);
    let dn=String(opt.denoise); const oidn=findOIDN();
    if(dn==='auto') dn=oidn?'oidn':'atrous';
    if(dn==='oidn'&&!oidn){ console.log('OIDN not found (tools/oidn or $OIDN_DIR): using a-trous'); dn='atrous'; }
    const td=Date.now();
    if(dn==='oidn') final=denoiseOIDN(oidn,img,alb,nrm,W,H);
    else if(dn==='atrous') final=denoiseAtrous(img,alb,nrm,dep,vari,W,H);
    if(dn!=='0') console.log(`denoised (${dn}) in ${((Date.now()-td)/1000).toFixed(1)}s`);
    if(cs.bloom>0) final=bloom(final,W,H,cs.bloom,cs.bloomRadius);
    if(opt.aov){ writePNG8(alb.map(x=>Math.pow(Math.min(1,Math.max(0,x)),1/2.2)),W,H,opt.aov+'_albedo.png'); writePNG8(nrm.map(x=>x*0.5+0.5),W,H,opt.aov+'_normal.png'); }
  }
  if(opt.mode===0) await show(final,opt.out);
  else { const png=await page.evaluate(()=>{ SDF.display(); return SDF.canvas.toDataURL('image/png'); }); fs.mkdirSync(path.dirname(path.resolve(opt.out)),{recursive:true}); fs.writeFileSync(opt.out, Buffer.from(png.split(',')[1],'base64')); }
  if(opt.hdr){ const out=new Float32Array(N*3);
    for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const i=((H-1-y)*W+x)*3, o=(y*W+x)*3; out[o]=final[i]; out[o+1]=final[i+1]; out[o+2]=final[i+2]; }
    fs.writeFileSync(opt.hdr, Buffer.concat([Buffer.from(`${W} ${H}\n`), Buffer.from(out.buffer)])); }
  console.log(`wrote ${opt.out} ${W}x${H} in ${secs()}`);
} finally { await Promise.all(browsers.map(b=>b.close())); fs.rmSync(tmp,{force:true}); }

function writePNG8(rgb,W,H,file){ const {PNG}=require('pngjs'); const png=new PNG({width:W,height:H});
  for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const i=((H-1-y)*W+x)*3, o=(y*W+x)*4; for(let c=0;c<3;c++) png.data[o+c]=Math.round(255*Math.min(1,Math.max(0,rgb[i+c]))); png.data[o+3]=255; }
  fs.writeFileSync(file, PNG.sync.write(png)); }
// ---------------- denoisers ----------------
function findOIDN(){
  for(const d of [process.env.OIDN_DIR, path.join(ROOT,'tools/oidn'), path.join(os.homedir(),'oidn')]){
    if(!d || !fs.existsSync(path.join(d,'bin/oidnDenoise'))) continue;
    try{ fs.accessSync(path.join(d,'bin/oidnDenoise'),fs.constants.X_OK); return d; }catch(e){}
    // the shared mount drops the exec bit: keep an executable copy in the temp dir
    const loc=path.join(os.tmpdir(),'sfo-oidn-2.3.1');
    if(!fs.existsSync(path.join(loc,'bin/oidnDenoise'))){ fs.cpSync(d,loc,{recursive:true}); }
    fs.chmodSync(path.join(loc,'bin/oidnDenoise'),0o755); return loc; }
  return null;
}
function writePFM(f,a,W,H){ fs.writeFileSync(f, Buffer.concat([Buffer.from(`PF\n${W} ${H}\n-1.0\n`), Buffer.from(Float32Array.from(a).buffer)])); }
function readPFM(f){ const b=fs.readFileSync(f); let nl=0,i=0; while(nl<3){ if(b[i]===10) nl++; i++; }
  const c=Buffer.from(b.subarray(i)); return new Float32Array(c.buffer,c.byteOffset,c.length/4); }
function denoiseOIDN(dir,img,alb,nrm,W,H){
  const t=fs.mkdtempSync(path.join(os.tmpdir(),'oidn-'));
  try{ writePFM(path.join(t,'c.pfm'),img,W,H); writePFM(path.join(t,'a.pfm'),alb,W,H); writePFM(path.join(t,'n.pfm'),nrm,W,H);
    execFileSync(path.join(dir,'bin/oidnDenoise'),['--hdr',path.join(t,'c.pfm'),'--alb',path.join(t,'a.pfm'),'--nrm',path.join(t,'n.pfm'),'-o',path.join(t,'o.pfm'),'-q','high'],
      {env:{...process.env,LD_LIBRARY_PATH:path.join(dir,'lib')+':'+(process.env.LD_LIBRARY_PATH||'')},stdio:['ignore','ignore','inherit']});
    return Float32Array.from(readPFM(path.join(t,'o.pfm')));
  } finally { fs.rmSync(t,{recursive:true,force:true}); }
}
// Edge-avoiding a-trous (SVGF-style): demodulated irradiance, normal/depth/luminance-variance edge stops
function denoiseAtrous(img,alb,nrm,dep,vari,W,H){
  const N=W*H; let c=new Float32Array(N*3), v=Float32Array.from(vari);
  const A=new Float32Array(N*3); for(let i=0;i<N*3;i++){ A[i]=Math.max(alb[i],0.02); c[i]=img[i]/A[i]; }
  // variance of the demodulated signal (approx)
  for(let i=0;i<N;i++){ const a=0.2126*A[i*3]+0.7152*A[i*3+1]+0.0722*A[i*3+2]; v[i]/=a*a; }
  const k=[1/16,1/4,3/8,1/4,1/16]; const L=x=>0.2126*x[0]+0.7152*x[1]+0.0722*x[2];
  for(let it=0;it<5;it++){ const st=1<<it; const nc=new Float32Array(N*3), nv=new Float32Array(N);
    for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const i=y*W+x; const li=L(c.subarray(i*3,i*3+3)); const zi=dep[i];
      // 3x3 gaussian of variance for the luminance stop
      let vs=0,vw=0; for(let dy=-1;dy<=1;dy++) for(let dx=-1;dx<=1;dx++){ const xx=x+dx,yy=y+dy; if(xx<0||yy<0||xx>=W||yy>=H) continue; const w=(dx?0.5:1)*(dy?0.5:1); vs+=v[yy*W+xx]*w; vw+=w; }
      const sl=4*Math.sqrt(Math.max(vs/vw,0))+1e-4;
      let s0=0,s1=0,s2=0,ws=0,vv=0;
      for(let j=-2;j<=2;j++){ const yy=y+j*st; if(yy<0||yy>=H) continue;
        for(let i2=-2;i2<=2;i2++){ const xx=x+i2*st; if(xx<0||xx>=W) continue; const q=yy*W+xx;
          const kw=k[j+2]*k[i2+2];
          const nd=nrm[i*3]*nrm[q*3]+nrm[i*3+1]*nrm[q*3+1]+nrm[i*3+2]*nrm[q*3+2]; const wn=Math.pow(Math.max(0,nd),64);
          const wz=Math.exp(-Math.abs(zi-dep[q])/(0.01*zi*st+1e-3));
          const lq=0.2126*c[q*3]+0.7152*c[q*3+1]+0.0722*c[q*3+2]; const wl=Math.exp(-Math.abs(li-lq)/sl);
          const w= q===i ? kw : kw*wn*wz*wl; /* centre tap always counts (zero-normal AOVs through glass) */ s0+=c[q*3]*w; s1+=c[q*3+1]*w; s2+=c[q*3+2]*w; ws+=w; vv+=w*w*v[q]; } }
      if(!(ws>1e-12)){ nc[i*3]=c[i*3]; nc[i*3+1]=c[i*3+1]; nc[i*3+2]=c[i*3+2]; nv[i]=v[i]; continue; }
      nc[i*3]=s0/ws; nc[i*3+1]=s1/ws; nc[i*3+2]=s2/ws; nv[i]=vv/(ws*ws); }
    c=nc; v=nv; }
  for(let i=0;i<N*3;i++) c[i]*=A[i];
  return c;
}
// mild veiling glare / bloom: energy-preserving mix with a wide blur (two scales, done at quarter resolution)
function bloom(img,W,H,k,r){
  const w=Math.max(1,Math.floor(W/4)), h=Math.max(1,Math.floor(H/4)); const s=new Float32Array(w*h*3);
  for(let y=0;y<h;y++) for(let x=0;x<w;x++) for(let c=0;c<3;c++){ let a=0; for(let j=0;j<4;j++) for(let i=0;i<4;i++) a+=img[((Math.min(H-1,y*4+j))*W+Math.min(W-1,x*4+i))*3+c]; s[(y*w+x)*3+c]=a/16; }
  const blur=(src,sig)=>{ const R=Math.ceil(sig*3), g=[...Array(2*R+1)].map((_,i)=>Math.exp(-((i-R)**2)/(2*sig*sig))); const gs=g.reduce((a,b)=>a+b); const t=new Float32Array(src.length), o=new Float32Array(src.length);
    for(let y=0;y<h;y++) for(let x=0;x<w;x++) for(let c=0;c<3;c++){ let a=0; for(let i=-R;i<=R;i++) a+=src[(y*w+Math.min(w-1,Math.max(0,x+i)))*3+c]*g[i+R]; t[(y*w+x)*3+c]=a/gs; }
    for(let y=0;y<h;y++) for(let x=0;x<w;x++) for(let c=0;c<3;c++){ let a=0; for(let i=-R;i<=R;i++) a+=t[(Math.min(h-1,Math.max(0,y+i))*w+x)*3+c]*g[i+R]; o[(y*w+x)*3+c]=a/gs; }
    return o; };
  const sig=Math.max(1,r*Math.hypot(W,H)/4); const b1=blur(s,sig), b2=blur(s,sig*4);
  const out=new Float32Array(img.length);
  for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const fx=Math.min(w-1.001,Math.max(0,(x+0.5)/4-0.5)), fy=Math.min(h-1.001,Math.max(0,(y+0.5)/4-0.5)); const x0=Math.floor(fx), y0=Math.floor(fy), ax=fx-x0, ay=fy-y0;
    for(let c=0;c<3;c++){ const sm=(b)=>(b[(y0*w+x0)*3+c]*(1-ax)+b[(y0*w+x0+1)*3+c]*ax)*(1-ay)+(b[((y0+1)*w+x0)*3+c]*(1-ax)+b[((y0+1)*w+x0+1)*3+c]*ax)*ay;
      const i=(y*W+x)*3+c; out[i]=img[i]*(1-k)+k*(0.6*sm(b1)+0.4*sm(b2)); } }
  return out;
}
