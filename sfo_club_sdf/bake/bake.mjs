#!/usr/bin/env node
// S12 GI bake: path-traces an irradiance probe grid with the engine's own radiance() and writes it compactly.
//   node bake/bake.mjs scenes/room.json [--spp 512] [--batch 8] [--spacing 0.25] [--procs 4] [--out out/room.bake.json]
// Output JSON {version:2, grid:{min,spacing,n}, encoding:'gzip+f16', data:<base64>, ...}, 6 RGBA texels per probe
// (see `layout`): L1 radiance SH (c = 4pi/N sum L*Y), validity, relocation offset, mean first-hit distance per axis
// bin (visibility, so light does not leak through walls).  Probes are relocated out of geometry in the shader;
// ones still inside are filled from neighbours here, then a light edge-aware smoothing takes the grain out.
//   --clamp C   caps each GI ray at C x display white (default 32; core/pt.glsl already clamps indirect paths)
//   --smooth s  neighbour smoothing 0..1 (default 0.35)       --foot a  LOD angle for GI rays (default 0.004)
//   --procs P   Chrome processes (SwiftShader runs one core per process; default 4); ray ranges are split and summed
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib'; import { createRequire } from 'node:module';
import { loadScene, ROOT } from '../core/assemble.mjs';
import { shaderParts, bakeShader, gridOf } from './shaders.mjs';
const require=createRequire(import.meta.url); const puppeteer=require('puppeteer-core');
const argv=process.argv.slice(2); const opt={spp:512,batch:8,out:null,foot:0.004,tile:0,smooth:0.35,depthRays:128,clamp:32,procs:4};
const scenePath=argv.find(a=>!a.startsWith('--')&&a.endsWith('.json'));
for(let i=0;i<argv.length;i++) if(argv[i].startsWith('--')){ const k=argv[i].slice(2), v=argv[i+1]; opt[k]=isNaN(+v)?v:+v; i++; }
if(!scenePath) throw new Error('usage: node bake/bake.mjs scenes/x.json [--spp 512] [--spacing 0.25] [--out out/x.bake.json]');
opt.out=opt.out||path.join('out', path.basename(scenePath,'.json')+'.bake.json');
const scene=loadScene(scenePath); if(opt.maxBounce!==undefined) scene.maxBounce=opt.maxBounce;
const grid=gridOf(scene,opt); const N=grid.n[0]*grid.n[1]*grid.n[2];
const texW=Math.min(256,N), texH=Math.ceil(N/texW);
opt.spp=Math.ceil(opt.spp/opt.batch)*opt.batch; const dRays=Math.ceil(opt.depthRays/16)*16;
console.log(`grid ${grid.n.join('x')} = ${N} probes @ ${grid.spacing} m, ${opt.spp} GI rays + ${dRays} visibility rays per probe, maxBounce ${scene.maxBounce??5}, ${opt.procs} processes`);
const parts=shaderParts(scene); const frag=bakeShader(parts), fragDepth=bakeShader(parts,true);
const html=`<!doctype html><canvas id=c></canvas><script>${fs.readFileSync(path.join(ROOT,'core/engine.js'),'utf8')}</script>`;
const tmp=path.join(ROOT,'out','_bake_'+process.pid+'.html'); fs.mkdirSync(path.dirname(tmp),{recursive:true}); fs.writeFileSync(tmp,html);
const t0=Date.now();

// One Chrome process: runs the passes q = proc, proc+P, ... of a job (pass q traces rays q*batch .. q*batch+batch-1
// of the stratified sequence), driven by core/engine.js (SDF.pass binds every path-tracer uniform and ping-pongs
// the 3 float MRT targets; we add the bk_* uniforms).  Returns the 3 raw target sums.
async function runProc(proc, P, frag, total, batch, label, gate){
  const browser=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,
    args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--disable-gpu-watchdog','--disable-features=GpuWatchdog']});
  try{
    const page=await browser.newPage(); page.on('pageerror',e=>console.error('[pageerror]',e.message));
    page.on('console',m=>{ const t=m.text(); if(!/GPU stall|context lost/.test(t)) console.log('[page]',t); });
    await page.goto('file://'+tmp);
    await page.evaluate((frag,scene,grid,texW,texH,total,foot,clamp)=>{
      const c=document.getElementById('c'); c.width=texW; c.height=texH;
      SDF.init(c,frag,scene); SDF.mode=0;
      SDF.setCamera({pos:[0,0,0],R_cv2world:[[1,0,0],[0,1,0],[0,0,1]],f_px_long:1,long_px:1});
      const clampLin=clamp/(SDF.cs.mult*Math.pow(2,SDF.exposure));   // display-white units -> linear (as uClampInd)
      window.BK={grid,texW,texH,total,foot,clampLin};
    }, frag, {...scene,modules:undefined}, grid, texW, texH, total, opt.foot, opt.clamp);
    const Q=total/batch; const mine=[]; for(let q=proc;q<Q;q+=P) mine.push(q);
    await gate.wait;   // the big shader compiles on the first draw: one process at a time (memory)
    const tj=Date.now();
    for(let k=0;k<mine.length;k++){
      await page.evaluate((q,n,tile)=>{ const B=window.BK, gl=SDF.gl, p=SDF.program();
        gl.useProgram(p); const u=k=>gl.getUniformLocation(p,k);
        gl.uniform3fv(u('bk_gridMin'),B.grid.min); gl.uniform3iv(u('bk_gridN'),B.grid.n); gl.uniform1f(u('bk_spacing'),B.grid.spacing);
        gl.uniform1i(u('bk_texW'),B.texW); gl.uniform1i(u('bk_total'),B.total); gl.uniform1f(u('bk_foot'),B.foot); gl.uniform1f(u('bk_clamp'),B.clampLin);
        SDF.frame=q; SDF.sampleBase=q*n-SDF.samples; SDF.spp=n; SDF.pass(tile);
        gl.readPixels(0,0,1,1,gl.RGBA,gl.FLOAT,new Float32Array(4)); }, mine[k], batch, opt.tile);
      if(k===0) gate.open();
      if(proc===0){ const d=(k+1)*batch*P, el=(Date.now()-tj)/1000;
        if(k===0 || d%64===0 || k===mine.length-1) console.log(`${label} ~${Math.min(d,total)}/${total}  ${el.toFixed(1)}s  (eta ${(el/(k+1)*(mine.length-k-1)).toFixed(0)}s)`); }
    }
    if(!mine.length) gate.open();
    return await page.evaluate(()=>{ if(SDF.gl.isContextLost()) throw new Error('WebGL context lost during the bake');
      return [0,1,2].map(i=>Array.from(SDF.readTex(i))); });
  } finally { await browser.close(); }
}
async function job(frag,total,batch,label){
  const P=Math.max(1,Math.min(opt.procs,total/batch));
  const gates=[...Array(P+1)].map(()=>{ let open; const wait=new Promise(r=>open=r); return {wait,open}; }); gates[0].open();
  const res=await Promise.all([...Array(P).keys()].map(j=>runProc(j,P,frag,total,batch,label,{wait:gates[j].wait, open:gates[j+1].open})));
  const out=res[0].map(a=>Float64Array.from(a));
  for(let j=1;j<P;j++) for(let t=0;t<3;t++){ const a=res[j][t], o=out[t]; for(let i=0;i<o.length;i++) o[i]+=a[i]; }
  out.procs=P; out.first=res[0]; return out;
}
let sums, depth;
try{
  depth=await job(fragDepth,dRays,16,'visibility rays'); depth.total=dRays;
  console.log(`visibility done in ${((Date.now()-t0)/1000).toFixed(1)}s`);
  sums=await job(frag,opt.spp,opt.batch,'GI rays');
  console.log(`baked in ${((Date.now()-t0)/1000).toFixed(1)}s`);
} finally { fs.rmSync(tmp,{force:true}); }

// ---- normalise, fill invalid probes, smooth, encode ----
const Y0=0.282095, Y1=0.488603, K=4*Math.PI;
const TX=6, PS=TX*4; // texels per probe, floats per probe
const P=new Float32Array(N*PS); const valid=new Uint8Array(N); let nValid=0;
const D1=depth.first[1], D2=depth.first[2];   // valid flag + relocation offset are per-process identical: not summed
for(let i=0;i<N;i++){ const n=opt.spp; valid[i]=D1[i*4+2]>0.5?1:0; nValid+=valid[i];
  const g=k=>sums[k>>2][i*4+(k&3)];      // packed: s0.rgb sx.r | sx.gb sy.rg | sy.b sz.rgb
  for(let c=0;c<3;c++){ P[i*PS+c]=g(c)/n*K*Y0; P[i*PS+4+c]=g(3+c)/n*K*Y1; P[i*PS+8+c]=g(6+c)/n*K*Y1; P[i*PS+12+c]=g(9+c)/n*K*Y1; }
  P[i*PS+3]=valid[i];
  for(let c=0;c<3;c++) P[i*PS+4*(c+1)+3]=D2[i*4+c];                           // relocation offset (m)
  const dn=depth.total/6; for(let c=0;c<4;c++) P[i*PS+16+c]=depth[0][i*4+c]/dn; // mean hit distance +x -x +y -y
  P[i*PS+20]=depth[1][i*4]/dn; P[i*PS+21]=depth[1][i*4+1]/dn; }                // +z -z
const [nx,ny,nz]=grid.n; let filled=valid.slice();
for(let pass=0;pass<6;pass++){ const next=filled.slice(); let changed=0;
  for(let z=0;z<nz;z++) for(let y=0;y<ny;y++) for(let x=0;x<nx;x++){ const i=x+nx*(y+ny*z); if(filled[i]) continue;
    const acc=new Float32Array(16); let w=0;
    for(let dz=-1;dz<=1;dz++) for(let dy=-1;dy<=1;dy++) for(let dx=-1;dx<=1;dx++){ const X=x+dx,Y=y+dy,Z=z+dz; if(X<0||Y<0||Z<0||X>=nx||Y>=ny||Z>=nz) continue;
      const j=X+nx*(Y+ny*Z); if(!filled[j]) continue; const ww=1/(Math.abs(dx)+Math.abs(dy)+Math.abs(dz)); for(let k=0;k<16;k++) if(k%4!==3) acc[k]+=P[j*PS+k]*ww; w+=ww; }
    if(w>0){ for(let k=0;k<16;k++) if(k%4!==3) P[i*PS+k]=acc[k]/w; next[i]=1; changed++; } }
  filled=next; if(!changed) break; }
// edge-aware smoothing: mix each valid probe with its 6 valid neighbours, weighted by radiance similarity
if(opt.smooth>0){ const Q=P.slice(); const lum=i=>0.2126*P[i*PS]+0.7152*P[i*PS+1]+0.0722*P[i*PS+2]+1e-6;
  const nb=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]];
  for(let z=0;z<nz;z++) for(let y=0;y<ny;y++) for(let x=0;x<nx;x++){ const i=x+nx*(y+ny*z); if(!valid[i]) continue;
    const acc=new Float32Array(16); let w=0; const li=Math.log(lum(i));
    for(const [dx,dy,dz] of nb){ const X=x+dx,Y=y+dy,Z=z+dz; if(X<0||Y<0||Z<0||X>=nx||Y>=ny||Z>=nz) continue; const j=X+nx*(Y+ny*Z); if(!valid[j]) continue;
      const r=Math.log(lum(j))-li; const ww=Math.exp(-r*r/0.08); for(let k=0;k<16;k++) acc[k]+=P[j*PS+k]*ww; w+=ww; }
    if(w>0){ const s=opt.smooth*Math.min(1,w/3); for(let k=0;k<16;k++) if(k%4!==3) Q[i*PS+k]=(1-s)*P[i*PS+k]+s*acc[k]/w; } }
  P.set(Q); }
const h=new Uint16Array(N*PS); const f32=new Float32Array(1), u32=new Uint32Array(f32.buffer);
function toHalf(v){ f32[0]=v; const x=u32[0]; const s=(x>>>16)&0x8000; let e=((x>>>23)&0xff)-127+15; let m=x&0x7fffff;
  if(e<=0){ if(e<-10) return s; m=(m|0x800000)>>>(1-e); return s|((m+0x1000)>>>13); } if(e>=31) return s|0x7bff; return s|(e<<10)|((m+0x1000)>>>13); }
for(let i=0;i<P.length;i++) h[i]=toHalf(P[i]);
const gz=zlib.gzipSync(Buffer.from(h.buffer),{level:9});
let mean=[0,0,0]; for(let i=0;i<N;i++) if(valid[i]) for(let c=0;c<3;c++) mean[c]+=P[i*PS+c]/Y0/nValid;
const out={version:2, texelsPerProbe:TX, scene:path.basename(scenePath), grid, spp:opt.spp, visibilityRays:dRays, clamp:opt.clamp, smooth:opt.smooth,
  maxBounce:scene.maxBounce??5, valid:nValid, probes:N, bakedAt:new Date().toISOString(), seconds:Math.round((Date.now()-t0)/1000),
  encoding:'gzip+f16',
  layout:'per probe 6 RGBA: (SH0 rgb, valid) (SH1x rgb, off.x) (SH1y rgb, off.y) (SH1z rgb, off.z) (dist +x -x +y -y) (dist +z -z 0 0); radiance SH, Y0=0.282095 Y1=0.488603*(x,y,z); off = probe relocation; dist = mean first-hit distance per axis bin',
  data:gz.toString('base64')};
fs.mkdirSync(path.dirname(path.resolve(opt.out)),{recursive:true}); fs.writeFileSync(opt.out, JSON.stringify(out));
console.log(`wrote ${opt.out}: ${N} probes (${nValid} valid), ${(gz.length/1024).toFixed(0)} KB gzip, mean radiance ${mean.map(v=>v.toFixed(3)).join(' ')}, ${out.seconds}s`);
