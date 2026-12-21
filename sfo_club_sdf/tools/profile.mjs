#!/usr/bin/env node
// S15 scene profiler.
//   node tools/profile.mjs scenes/room.json [--cams IMG_4964,IMG_4965] [--w 240] [--ablate] [--micro] [--plain]
//        [--out contrib/s15-perf/profile] [--modules arch,stone]
// Measures, per camera:
//   compile   time to compile+link the preview program and run its first 1-pixel draw (SwiftShader JITs lazily)
//   preview   wall time of one --mode 1 preview frame (compile excluded)
//   steps     primary-ray march steps per pixel + shadow-ray steps toward the room centre light -> heat map PNGs
// --ablate   preview time with each module removed (render-time delta = what the module costs in practice)
// --micro    each module alone: ns per map_<name>() call at points along the real primary rays
//            (res pre-set to the blockout shell distance, so the module's own bound tests act as they do in the room)
// --plain    assemble without S15's dispatch (for before/after numbers)
// Writes <out>.json + <out>_<cam>_steps.png + <out>_<cam>_shadow.png and prints a table.
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
import { loadScene, buildShader, buildCore, moduleInfo, ROOT } from '../core/assemble.mjs';
const require=createRequire(import.meta.url);
const puppeteer=require('puppeteer-core'); const {PNG}=require('pngjs');
const argv=process.argv.slice(2); const opt={w:240,cams:'IMG_4964',out:'contrib/s15-perf/profile',tile:120};
const scenePath=argv.find(a=>!a.startsWith('--')&&a.endsWith('.json'));
for(let i=0;i<argv.length;i++) if(argv[i].startsWith('--')){ const k=argv[i].slice(2); const v=argv[i+1];
  if(v===undefined||v.startsWith('--')) opt[k]=true; else { opt[k]=isNaN(+v)?v:+v; i++; } }
const scene=loadScene(scenePath);
const cams=Object.assign(JSON.parse(fs.readFileSync(path.join(ROOT,'core/cams.json'),'utf8')), scene.cameras||{});
const camList=String(opt.cams).split(',');
const bopts={plain:!!opt.plain};

// ---- profiling fragment shader: same march thresholds as pt.glsl kind 0 / kind 1 ----
const PROF_MAIN=`
uniform vec3 uCamPos; uniform mat3 uCamR; uniform float uFpx; uniform vec2 uRes; uniform int uFrame; uniform vec3 uLightPos;
out vec4 outColor;
void main(){
  vec2 pc=vec2(gl_FragCoord.x, uRes.y-gl_FragCoord.y);
  vec3 rd=normalize(uCamR*vec3(pc.x-uRes.x*0.5, pc.y-uRes.y*0.5, uFpx)); vec3 ro=uCamPos;
  gPixAngle=1.0/uFpx;
  float t=0.0; int n=0; float id=-1.0; bool hit=false;
  for(int i=ZERO;i<384;i++){ vec3 p=ro+rd*t; gFoot=max(t*gPixAngle,2e-4); vec2 r=map(p); n++;
    if(r.x<1.5e-4+t*1.5e-4){ hit=true; id=r.y; break; } t+=r.x; if(t>60.0) break; }
  int ns=0;
  if(hit){ vec3 p=ro+rd*t; vec3 nn=vec3(0);
    for(int i=ZERO;i<4;i++){ vec3 k=0.5773*(2.0*vec3((((i+3)>>1)&1),((i>>1)&1),(i&1))-1.0); nn+=k*map(p+k*2e-4).x; } nn=normalize(nn);
    if(dot(nn,rd)>0.0) nn=-nn;
    vec3 L=uLightPos-p; float dist=length(L); vec3 wl=L/dist; vec3 o=p+nn*2e-3; float s=0.0;
    for(int i=ZERO;i<256;i++){ vec2 r=map(o+wl*s); ns++; if(r.x<1e-4+s*5e-5) break; s+=r.x; if(s>=dist-0.01) break; } }
  outColor=vec4(float(n), hit?t:-1.0, id, float(ns));
}`;
// micro benchmark: module alone, at K points along the stored primary ray (clustered toward the hit like a march)
const MICRO_MAIN=(name,K)=>`
uniform vec3 uCamPos; uniform mat3 uCamR; uniform float uFpx; uniform vec2 uRes; uniform int uFrame; uniform sampler2D uHit;
out vec4 outColor;
vec2 rbShell(vec3 p){ vec2 res=vec2(1e9,0.0); map_room_blockout(p,res); return res; }
void main(){
  vec2 pc=vec2(gl_FragCoord.x, uRes.y-gl_FragCoord.y);
  vec3 rd=normalize(uCamR*vec3(pc.x-uRes.x*0.5, pc.y-uRes.y*0.5, uFpx)); vec3 ro=uCamPos;
  gPixAngle=1.0/uFpx;
  float th=texelFetch(uHit,ivec2(gl_FragCoord.xy),0).y; if(th<0.0) th=8.0;
  float acc=0.0;
  for(int i=ZERO;i<${K};i++){ float u=1.0-float(i)/float(${K}); float t=th*(1.0-u*u*u); vec3 p=ro+rd*t; gFoot=max(t*gPixAngle,2e-4);
    vec2 res=${name==='__shell__'?'vec2(1e9,0.0)':'rbShell(p)'};
    ${name==='__shell__'?'res=rbShell(p);':`map_${name}(p,res);`}
    acc+=res.x+res.y*1e-3; }
  outColor=vec4(acc,0,0,1);
}`;

// material compile probe: one getMaterial() call
const MAT_MAIN=`
uniform vec3 uCamPos; uniform int uFrame; out vec4 outColor;
void main(){ vec3 p=uCamPos+vec3(gl_FragCoord.xy*0.01,0.0); Mat m=defaultMat(vec3(0,0,1)); getMaterial(uFrame+int(gl_FragCoord.x),p,m);
  outColor=vec4(m.albedo+m.n+m.emit,m.rough+m.metal+m.spec+m.trans); }`;
// material cost probe: getMaterial(uId) at each pixel's primary hit point (all pixels the same id: the cost one
// evaluation of that material has when every SIMD lane needs it, as after incoherent bounces)
const MATCOST_MAIN=`
uniform vec3 uCamPos; uniform mat3 uCamR; uniform float uFpx; uniform vec2 uRes; uniform int uFrame; uniform int uId; uniform sampler2D uHit;
out vec4 outColor;
void main(){
  vec2 pc=vec2(gl_FragCoord.x, uRes.y-gl_FragCoord.y);
  vec3 rd=normalize(uCamR*vec3(pc.x-uRes.x*0.5, pc.y-uRes.y*0.5, uFpx));
  float t=texelFetch(uHit,ivec2(gl_FragCoord.xy),0).y; if(t<0.0) t=3.0;
  vec3 p=uCamPos+rd*t; gPixAngle=1.0/uFpx; gFoot=max(t*gPixAngle,2e-4);
  Mat m=defaultMat(-rd); getMaterial(uId,p,m);
  outColor=vec4(m.albedo+m.n+m.emit,m.rough+m.metal+m.spec+m.trans);
}`;
const html=`<!doctype html><canvas id=c></canvas><script>
window.P={
 init(W,H){ const c=document.getElementById('c'); c.width=W; c.height=H; const gl=c.getContext('webgl2',{antialias:false});
   gl.getExtension('EXT_color_buffer_float'); this.gl=gl; this.W=W; this.H=H;
   const vb=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,vb); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
   gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
   const mk=()=>{ const t=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,t); gl.texStorage2D(gl.TEXTURE_2D,1,gl.RGBA32F,W,H);
     gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
     const fb=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER,fb); gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0); return {t,fb}; };
   this.hitT=mk(); this.tmp=mk(); this.acc=mk(); },
 prog(fs){ const gl=this.gl; const t0=performance.now();
   const sh=(ty,s)=>{ const x=gl.createShader(ty); gl.shaderSource(x,s); gl.compileShader(x); if(!gl.getShaderParameter(x,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; };
   const p=gl.createProgram(); gl.attachShader(p,sh(gl.VERTEX_SHADER,'#version 300 es\\nin vec2 aPos; void main(){ gl_Position=vec4(aPos,0,1); }'));
   gl.attachShader(p,sh(gl.FRAGMENT_SHADER,fs)); gl.bindAttribLocation(p,0,'aPos'); gl.linkProgram(p);
   if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
   this.p=p; this.cam(this.camv); this.draw(this.tmp,1); return performance.now()-t0; },
 setCam(c){ this.camv=c; },
 cam(c){ const gl=this.gl,p=this.p; gl.useProgram(p); const u=n=>gl.getUniformLocation(p,n);
   gl.uniform3fv(u('uCamPos'),c.pos); gl.uniformMatrix3fv(u('uCamR'),false,c.mat); gl.uniform1f(u('uFpx'),c.f); gl.uniform2f(u('uRes'),this.W,this.H);
   gl.uniform1i(u('uFrame'),0); gl.uniform1i(u('uId'),this.uid||0); gl.uniform3fv(u('uLightPos'),[3.0,4.4,3.0]); gl.uniform1i(u('uMode'),1); gl.uniform1i(u('uSpp'),1);
   gl.uniform1i(u('uMaxBounce'),5); gl.uniform3fv(u('uEnv'),[0.1,0.1,0.1]); gl.uniform1i(u('uNumLights'),0);
   gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D,this.hitT.t); gl.uniform1i(u('uHit'),0); gl.uniform1i(u('uAccum'),1);
   gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D,this.acc.t); gl.activeTexture(gl.TEXTURE0); },
 draw(target,limit,tile){ const gl=this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER,target.fb); gl.viewport(0,0,this.W,this.H); const t0=performance.now();
   gl.enable(gl.SCISSOR_TEST);
   const sync=()=>gl.readPixels(0,0,1,1,gl.RGBA,gl.FLOAT,this.px1||(this.px1=new Float32Array(4)));   // readPixels blocks; finish() does not in Chrome
   if(limit===1){ gl.scissor(0,0,1,1); gl.drawArrays(gl.TRIANGLES,0,3); sync(); }
   else for(let y=0;y<this.H;y+=tile) for(let x=0;x<this.W;x+=tile){ gl.scissor(x,y,tile,tile); gl.drawArrays(gl.TRIANGLES,0,3); sync(); }
   gl.disable(gl.SCISSOR_TEST); return performance.now()-t0; },
 run(which,tile){ this.cam(this.camv); return this.draw(which==='hit'?this.hitT:this.tmp,0,tile); },
 read(){ const gl=this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER,this.hitT.fb); const a=new Float32Array(this.W*this.H*4); gl.readPixels(0,0,this.W,this.H,gl.RGBA,gl.FLOAT,a); return Array.from(a); },
};</script>`;

function camFrom(cam,W,H){ const f=cam.f_px_long*Math.max(W,H)/cam.long_px; const R=cam.R_cv2world;
  return {pos:cam.pos, mat:[R[0][0],R[1][0],R[2][0],R[0][1],R[1][1],R[2][1],R[0][2],R[1][2],R[2][2]], f}; }
function heat(vals,W,H,vmax,file){ const png=new PNG({width:W,height:H});
  for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const v=Math.min(1,vals[(H-1-y)*W+x]/vmax); const o=(y*W+x)*4;
    // inferno-ish ramp
    const r=Math.min(1,1.6*v), g=Math.max(0,Math.min(1,2.2*v-0.9)), b=v<0.35?0.6*v/0.35:Math.max(0,0.6-1.2*(v-0.35))+Math.max(0,(v-0.85)*4);
    png.data[o]=r*255; png.data[o+1]=g*255; png.data[o+2]=Math.min(1,b)*255; png.data[o+3]=255; }
  fs.writeFileSync(file,PNG.sync.write(png)); }
const pct=(a,q)=>{ const s=[...a].sort((x,y)=>x-y); return s[Math.floor(q*(s.length-1))]; };

const browser=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,
  args:[...(opt.udd?['--user-data-dir='+opt.udd]:[]),'--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--disable-gpu-watchdog','--disable-features=GpuWatchdog']});
const report={scene:scenePath, w:opt.w, plain:!!opt.plain, when:new Date().toISOString(), cams:{}};
fs.mkdirSync(path.dirname(path.resolve(opt.out)),{recursive:true});
try{
  const page=await browser.newPage(); page.on('pageerror',e=>console.error('[pageerror]',e.message));
  const tmp=path.join(ROOT,'out','_prof_'+process.pid+'.html'); fs.mkdirSync(path.dirname(tmp),{recursive:true}); fs.writeFileSync(tmp,html);
  await page.goto('file://'+tmp); fs.rmSync(tmp,{force:true});
  const info=moduleInfo(scene);
  const frag=buildShader(scene,{...bopts,preview:true});
  console.log(`preview shader ${(frag.length/1024).toFixed(0)} KB, ${info.length} modules`);
  for(const cn of camList){
    const cam=cams[cn]; const W=opt.w, H=opt.h||Math.round(W/(cam.aspect||4/3));
    await page.evaluate((W,H,c)=>{ P.init(W,H); P.setCam(c); },W,H,camFrom(cam,W,H));
    const R={};
    // full preview (the same program render.mjs --mode 1 uses)
    R.compile_ms=await page.evaluate(f=>P.prog(f), frag);
    R.preview_ms=await page.evaluate(t=>P.run('tmp',t), opt.tile);
    if(opt.pt){ R.pt_compile_ms=Math.round(await page.evaluate(f=>P.prog(f), buildShader(scene,{...bopts})));
      R.pt_1spp_ms=Math.round(await page.evaluate(t=>P.run('tmp',t), opt.tile)); }
    // steps / heat map
    const core=buildCore(scene,{...bopts}).src;
    R.prof_compile_ms=await page.evaluate(f=>P.prog(f), core+PROF_MAIN);
    R.steps_pass_ms=await page.evaluate(t=>P.run('hit',t), opt.tile);
    const a=await page.evaluate(()=>P.read());
    const st=[],sh=[]; for(let i=0;i<W*H;i++){ st.push(a[i*4]); sh.push(a[i*4+3]); }
    R.steps={mean:+(st.reduce((x,y)=>x+y,0)/st.length).toFixed(1), p50:pct(st,0.5), p90:pct(st,0.9), p99:pct(st,0.99), max:st.reduce((a,b)=>Math.max(a,b),0),
             capped:st.filter(v=>v>=384).length};
    R.shadowSteps={mean:+(sh.reduce((x,y)=>x+y,0)/sh.length).toFixed(1), p90:pct(sh,0.9), max:sh.reduce((a,b)=>Math.max(a,b),0)};
    // which material ids the rays end on, and how many steps those rays took (who causes long rays)
    const byId={}; const idCount={}; for(let i=0;i<W*H;i++){ const id=Math.round(a[i*4+2]); if(id>=0) idCount[id]=(idCount[id]||0)+1; const k=id<0?'miss':String(Math.floor(id/100)*100); (byId[k]??={n:0,steps:0}); byId[k].n++; byId[k].steps+=a[i*4]; }
    R.stepsByIdRange=Object.fromEntries(Object.entries(byId).map(([k,v])=>[k,{pixels:v.n,meanSteps:+(v.steps/v.n).toFixed(1)}]));
    const base=opt.out+'_'+cn; heat(st,W,H,160,base+'_steps.png'); heat(sh,W,H,120,base+'_shadow.png');
    if(opt.mats){ R.mats={};
      // ids: every id the primary rays hit, plus every 'NAME <id>' #define in the modules' id ranges
      const ids=new Set(Object.keys(idCount).map(Number));
      for(const m of info) for(const x of m.code.matchAll(/^\s*#define\s+\w+\s+(\d{3,4})\b/gm)){ const v=+x[1]; if(v>=100&&v<1100) ids.add(v); }
      await page.evaluate(f=>P.prog(f), buildCore(scene,{...bopts}).src+MATCOST_MAIN);
      const base=await page.evaluate(t=>{ P.uid=0; return P.run('tmp',t); }, opt.tile);
      for(const id of [...ids].sort((a,b)=>a-b)){
        const t=await page.evaluate((id,t)=>{ P.uid=id; return P.run('tmp',t); }, id, opt.tile);
        R.mats[id]={ns_per_eval:Math.round((t-base)*1e6/(W*H)), hitPixels:idCount[id]||0}; }
      console.log('mats', JSON.stringify(R.mats)); }
    if(opt.ablateSteps){ R.ablateSteps={};   // primary+shadow march pass with one module's map call removed (geometry cost only)
      for(const m of info.map(x=>x.name)){ if(opt.modules && !String(opt.modules).split(',').includes(m)) continue;
        await page.evaluate(f=>P.prog(f), buildCore(scene,{...bopts,exclude:[m]}).src+PROF_MAIN);
        const t=await page.evaluate(t=>P.run('tmp',t), opt.tile);
        R.ablateSteps[m]={pass_ms:Math.round(t), saves_pct:+(100*(1-t/R.steps_pass_ms)).toFixed(1)}; console.log('ablateSteps',m,R.ablateSteps[m]); } }
    if(opt.micro){ R.micro={};
      const K=32, px=W*H*K;
      for(const m of ['__shell__',...info.map(x=>x.name)]){ if(opt.modules && m!=='__shell__' && !String(opt.modules).split(',').includes(m)) continue;
        const src=buildCore(scene,{...bopts,only:m==='__shell__'?[]:[m]}).src+MICRO_MAIN(m,K);
        const c=await page.evaluate(f=>P.prog(f), src); const t=await page.evaluate(t=>P.run('tmp',t), opt.tile);
        R.micro[m]={compile_ms:Math.round(c), ms:Math.round(t), ns_per_call:+(t*1e6/px).toFixed(1)}; }
      const sh0=R.micro.__shell__.ns_per_call; for(const m in R.micro) if(m!=='__shell__') R.micro[m].ns_net=+(R.micro[m].ns_per_call-sh0).toFixed(1);
    }
    if(opt.ablate){ R.ablate={};
      for(const m of info.map(x=>x.name)){ if(opt.modules && !String(opt.modules).split(',').includes(m)) continue;
        const f=buildShader(scene,{...bopts,preview:true,exclude:[m]});
        const c=await page.evaluate(f=>P.prog(f), f); const t=await page.evaluate(t=>P.run('tmp',t), opt.tile);
        R.ablate[m]={compile_ms:Math.round(c), preview_ms:Math.round(t), saves_ms:Math.round(R.preview_ms-t), saves_compile_ms:Math.round(R.compile_ms-c)}; }
    }
    if(opt.compile){ R.compileSplit={};
      const lib=buildCore(scene,{...bopts,only:[]}).src;
      R.compileSplit.__base__={geom:Math.round(await page.evaluate(f=>P.prog(f), lib+PROF_MAIN))};
      for(const m of info.map(x=>x.name)){ if(opt.modules && !String(opt.modules).split(',').includes(m)) continue;
        const g=Math.round(await page.evaluate(f=>P.prog(f), buildCore(scene,{...bopts,only:[m]}).src+PROF_MAIN));
        const t=Math.round(await page.evaluate(f=>P.prog(f), buildCore(scene,{...bopts,only:[],matOnly:m}).src+MAT_MAIN));
        R.compileSplit[m]={geom:g, mat:t}; console.log('compile',m,g,t); } }
    R.compile_ms=Math.round(R.compile_ms); R.preview_ms=Math.round(R.preview_ms); R.prof_compile_ms=Math.round(R.prof_compile_ms); R.steps_pass_ms=Math.round(R.steps_pass_ms);
    report.cams[cn]=R;
    console.log(cn, JSON.stringify(R,null,1));
  }
  report.modules=moduleInfo(scene).map(m=>({name:m.name,kb:+(m.bytes/1024).toFixed(1),bounds:m.bounds}));
  fs.writeFileSync(opt.out+'.json', JSON.stringify(report,null,1));
  console.log('wrote', opt.out+'.json');
} finally { await browser.close(); }
