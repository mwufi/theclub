#!/usr/bin/env node
// S15: compute conservative world bounds for every module of a scene, from its own distance field.
//   node tools/bounds.mjs scenes/room.json [--cell 0.1] [--out scenes/bounds.json] [--modules a,b]
// For each module alone, map_<name>() is sampled on a grid of cells (default 10 cm) over a large extent.  Module
// distances never overestimate (module contract), so a cell whose centre is farther than its half-diagonal from
// the module's surfaces contains none of them.  The other cells are grouped into connected clusters (dilated by
// 2 cells) and each cluster's AABB, padded by half a cell + 2 cm, becomes one box.  A module whose surfaces reach the
// edge of the extent (half-spaces like a floor slab) gets no bounds.
// Output: scenes/bounds.json {"<module>": {"hash": <code hash>, "boxes": [[x0,y0,z0,x1,y1,z1],...]}}.  assemble.mjs
// uses a module's boxes only while its code hash matches (any edit to the module makes its entry stale and unused
// until this tool is run again), and a module's own "// @bounds" lines always win.
import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto'; import { createRequire } from 'node:module';
import { loadScene, buildCore, moduleInfo, codeHash, ROOT } from '../core/assemble.mjs';
const require=createRequire(import.meta.url); const puppeteer=require('puppeteer-core');
const argv=process.argv.slice(2); const opt={cell:0.1,out:'scenes/bounds.json',ext:'-14 -14 -1.5 16 14 6.5',maxBoxes:6};
const scenePath=argv.find(a=>!a.startsWith('--')&&a.endsWith('.json'));
for(let i=0;i<argv.length;i++) if(argv[i].startsWith('--')){ const k=argv[i].slice(2); const v=argv[i+1]; opt[k]=isNaN(+v)?v:+v; i++; }
const scene=loadScene(scenePath);
const E=String(opt.ext).split(/\s+/).map(Number); const C=opt.cell;
const N=[0,1,2].map(i=>Math.ceil((E[i+3]-E[i])/C));            // cells per axis
const SL=Math.ceil(Math.sqrt(N[2])); const TW=N[0]*SL, TH=N[1]*Math.ceil(N[2]/SL);   // z slices tiled in 2D
const MAIN=name=>`
uniform int uFrame; out vec4 o;
void main(){
  ivec2 q=ivec2(gl_FragCoord.xy); int sx=q.x/${N[0]}, sy=q.y/${N[1]}; int iz=sy*${SL}+sx;
  if(iz>=${N[2]}){ o=vec4(1e9); return; }
  vec3 p=vec3(${E[0].toFixed(3)},${E[1].toFixed(3)},${E[2].toFixed(3)})+(vec3(q.x-sx*${N[0]}, q.y-sy*${N[1]}, iz)+0.5)*${C.toFixed(4)};
  gFoot=2e-4; gPixAngle=1e-4; gS15Exact=true;
  vec2 res=vec2(1e9,0.0); map_${name}(p,res);
  o=vec4(res.x);
}`;
const html=`<!doctype html><canvas id=c></canvas><script>
window.B={ run(fs,W,H){ const c=document.getElementById('c'); c.width=W; c.height=H; const gl=this.gl||(this.gl=c.getContext('webgl2'));
  gl.getExtension('EXT_color_buffer_float');
  const sh=(ty,s)=>{ const x=gl.createShader(ty); gl.shaderSource(x,s); gl.compileShader(x); if(!gl.getShaderParameter(x,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; };
  const p=gl.createProgram(); gl.attachShader(p,sh(gl.VERTEX_SHADER,'#version 300 es\\nin vec2 aPos; void main(){ gl_Position=vec4(aPos,0,1); }')); gl.attachShader(p,sh(gl.FRAGMENT_SHADER,fs));
  gl.bindAttribLocation(p,0,'aPos'); gl.linkProgram(p); if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p)); gl.useProgram(p);
  const vb=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,vb); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
  const t=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,t); gl.texStorage2D(gl.TEXTURE_2D,1,gl.R32F,W,H);
  const fb=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER,fb); gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);
  gl.viewport(0,0,W,H); gl.enable(gl.SCISSOR_TEST); const T=128;
  for(let y=0;y<H;y+=T) for(let x=0;x<W;x+=T){ gl.scissor(x,y,T,T); gl.drawArrays(gl.TRIANGLES,0,3); gl.readPixels(0,0,1,1,gl.RED,gl.FLOAT,new Float32Array(4)); }
  gl.disable(gl.SCISSOR_TEST); const a=new Float32Array(W*H); gl.readPixels(0,0,W,H,gl.RED,gl.FLOAT,a); return Array.from(a); } };</script>`;

function boxesFrom(occ){ // occ: Uint8Array over N; returns null if unbounded
  const idx=(x,y,z)=>(z*N[1]+y)*N[0]+x; let any=false;
  for(let z=0;z<N[2];z++) for(let y=0;y<N[1];y++) for(let x=0;x<N[0];x++) if(occ[idx(x,y,z)]){ any=true;
    if(x===0||y===0||z===0||x===N[0]-1||y===N[1]-1||z===N[2]-1) return null; }
  if(!any) return [];
  // connected components over occupied cells, neighbours within 2 cells (= dilation by 2)
  const lab=new Int32Array(occ.length).fill(-1); const comps=[];
  for(let i=0;i<occ.length;i++){ if(!occ[i]||lab[i]>=0) continue;
    const bb=[1e9,1e9,1e9,-1e9,-1e9,-1e9]; const st=[i]; lab[i]=comps.length;
    while(st.length){ const j=st.pop(); const x=j%N[0], y=Math.floor(j/N[0])%N[1], z=Math.floor(j/(N[0]*N[1]));
      bb[0]=Math.min(bb[0],x); bb[1]=Math.min(bb[1],y); bb[2]=Math.min(bb[2],z); bb[3]=Math.max(bb[3],x); bb[4]=Math.max(bb[4],y); bb[5]=Math.max(bb[5],z);
      for(let dz=-2;dz<=2;dz++) for(let dy=-2;dy<=2;dy++) for(let dx=-2;dx<=2;dx++){ const X=x+dx, Y=y+dy, Z=z+dz;
        if(X<0||Y<0||Z<0||X>=N[0]||Y>=N[1]||Z>=N[2]) continue; const k=idx(X,Y,Z); if(occ[k]&&lab[k]<0){ lab[k]=comps.length; st.push(k); } } }
    comps.push(bb); }
  // split boxes that are mostly empty (an L of two walls, a row of desks): best axis-aligned cut of the cells
  // inside a box = smallest summed child volume; accept cuts that save >= 25 % volume, while boxes < maxBoxes
  const vol=b=>(b[3]-b[0]+1)*(b[4]-b[1]+1)*(b[5]-b[2]+1);
  const cellsIn=b=>{ const r=[]; for(let z=b[2];z<=b[5];z++) for(let y=b[1];y<=b[4];y++) for(let x=b[0];x<=b[3];x++) if(occ[idx(x,y,z)]) r.push([x,y,z]); return r; };
  const bbOf=cs=>{ const b=[1e9,1e9,1e9,-1e9,-1e9,-1e9]; for(const c of cs) for(let a=0;a<3;a++){ b[a]=Math.min(b[a],c[a]); b[a+3]=Math.max(b[a+3],c[a]); } return b; };
  let boxes=comps.map(b=>({b, cs:null}));
  for(let guard=0; guard<32 && boxes.length<opt.maxBoxes; guard++){
    let best=null;
    for(let i=0;i<boxes.length;i++){ const B=boxes[i]; B.cs=B.cs||cellsIn(B.b); if(B.cs.length<2) continue;
      for(let a=0;a<3;a++){ const lo=B.b[a], hi=B.b[a+3];
        // prefix/suffix bounding boxes along axis a
        const byPos=new Map(); for(const c of B.cs){ const k=c[a]; if(!byPos.has(k)) byPos.set(k,[]); byPos.get(k).push(c); }
        const keys=[...byPos.keys()].sort((x,y)=>x-y); const pre=[], suf=[];
        let acc=null; for(const k of keys){ const bb=bbOf(byPos.get(k)); acc=acc?[Math.min(acc[0],bb[0]),Math.min(acc[1],bb[1]),Math.min(acc[2],bb[2]),Math.max(acc[3],bb[3]),Math.max(acc[4],bb[4]),Math.max(acc[5],bb[5])]:bb; pre.push(acc); }
        acc=null; for(let j=keys.length-1;j>=0;j--){ const bb=bbOf(byPos.get(keys[j])); acc=acc?[Math.min(acc[0],bb[0]),Math.min(acc[1],bb[1]),Math.min(acc[2],bb[2]),Math.max(acc[3],bb[3]),Math.max(acc[4],bb[4]),Math.max(acc[5],bb[5])]:bb; suf[j]=acc; }
        for(let j=0;j<keys.length-1;j++){ const v=vol(pre[j])+vol(suf[j+1]); const gain=vol(B.b)-v;
          if(!best||gain>best.gain) best={gain,i,a,cut:keys[j],l:pre[j],r:suf[j+1]}; } } }
    if(!best || best.gain < 0.25*vol(boxes[best.i].b)) break;
    const B=boxes[best.i]; const L=B.cs.filter(c=>c[best.a]<=best.cut), R=B.cs.filter(c=>c[best.a]>best.cut);
    boxes.splice(best.i,1,{b:best.l,cs:L},{b:best.r,cs:R});
  }
  // too many: merge greedily (smallest added volume)
  const un=(a,b)=>[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.min(a[2],b[2]),Math.max(a[3],b[3]),Math.max(a[4],b[4]),Math.max(a[5],b[5])];
  boxes=boxes.map(x=>x.b);
  while(boxes.length>opt.maxBoxes){ let best=null;
    for(let i=0;i<boxes.length;i++) for(let j=i+1;j<boxes.length;j++){ const u=un(boxes[i],boxes[j]); const c=vol(u)-vol(boxes[i])-vol(boxes[j]); if(!best||c<best[0]) best=[c,i,j,u]; }
    boxes.splice(best[2],1); boxes[best[1]]=best[3]; }
  const comps2=boxes;
  const pad=C*0.5+0.02; const r=v=>Math.round(v*1000)/1000;
  return comps2.map(b=>[0,1,2,3,4,5].map(k=>{ const a=k%3; return r(k<3 ? E[a]+b[k]*C-pad : E[a]+(b[k]+1)*C+pad); }));
}

const browser=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,
  args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--disable-gpu-watchdog','--disable-features=GpuWatchdog']});
const outPath=path.resolve(opt.out); const out=fs.existsSync(outPath)?JSON.parse(fs.readFileSync(outPath,'utf8')):{};
try{
  const page=await browser.newPage(); page.on('pageerror',e=>console.error('[pageerror]',e.message));
  const tmp=path.join(ROOT,'out','_bounds_'+process.pid+'.html'); fs.mkdirSync(path.dirname(tmp),{recursive:true}); fs.writeFileSync(tmp,html);
  await page.goto('file://'+tmp); fs.rmSync(tmp,{force:true});
  const hd=Math.sqrt(3)*C*0.5;
  for(const m of moduleInfo(scene)){
    if(opt.modules && !String(opt.modules).split(',').includes(m.name)) continue;
    const t0=Date.now();
    // the module alone (plain map, no dispatch), sampled on the grid
    const src=buildCore(scene,{plain:true,only:[m.name]}).src+MAIN(m.name);
    const a=await page.evaluate((f,W,H)=>B.run(f,W,H), src, TW, TH);
    const occ=new Uint8Array(N[0]*N[1]*N[2]);
    for(let z=0;z<N[2];z++){ const sx=z%SL, sy=Math.floor(z/SL);
      for(let y=0;y<N[1];y++) for(let x=0;x<N[0];x++){ const d=a[(sy*N[1]+y)*TW + sx*N[0]+x]; if(d<=hd) occ[(z*N[1]+y)*N[0]+x]=1; } }
    const boxes=boxesFrom(occ);
    out[m.name]={hash:codeHash(m.code), cell:C, boxes, when:new Date().toISOString()};
    console.log(`${m.name.padEnd(14)} ${boxes===null?'unbounded':JSON.stringify(boxes)}  (${((Date.now()-t0)/1000).toFixed(1)} s)`);
  }
  fs.writeFileSync(outPath, JSON.stringify(out,null,1)); console.log('wrote', opt.out);
} finally { await browser.close(); }
