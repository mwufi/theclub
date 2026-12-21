// SFO SDF engine v1 (browser side). Used by the single-file viewer and the headless renderer.
// window.SDF = { init(canvas, fragSrc, scene), setCamera(cam), reset(), pass(), display(), readHDR(), readAux(), loadHDR() }
// Changes in core/CHANGELOG.md.
(function(){
const VS = `#version 300 es
in vec2 aPos; void main(){ gl_Position=vec4(aPos,0,1); }`;
const DISPLAY = `#version 300 es
precision highp float;
uniform sampler2D uAccum; uniform float uExposure; uniform mat3 uWBM; uniform int uLook; uniform vec2 uRes; uniform float uFpx; uniform float uVig; out vec4 o;
vec3 aces(vec3 x){ return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.0,1.0); }
vec3 agx(vec3 v){ // minimal AgX (Benjamin Wrensch), sigmoid approx
  const mat3 m=mat3(0.842479062253094,0.0423282422610123,0.0423756549057051,0.0784335999999992,0.878468636469772,0.0784336,0.0792237451477643,0.0791661274605434,0.879142973793104);
  v=m*v; v=clamp(log2(max(v,1e-10)),-12.47393,4.026069); v=(v+12.47393)/16.500999;
  vec3 x2=v*v, x4=x2*x2; v=15.5*x4*x2-40.14*x4*v+31.96*x4-6.868*x2*v+0.4298*x2+0.1191*v-0.00232;
  const mat3 mi=mat3(1.19687900512017,-0.0528968517574562,-0.0529716355144438,-0.0980208811401368,1.15190312990417,-0.0980434501171241,-0.0990297440797205,-0.0989611768448433,1.15107367264116);
  return clamp(pow(max(mi*v,0.0),vec3(2.2)),0.0,1.0); }
float h12(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
void main(){ ivec2 p=ivec2(gl_FragCoord.xy); vec4 a=texelFetch(uAccum,p,0); vec3 c=a.a>0.0?a.rgb/a.a:vec3(0);
  c=uWBM*(c*uExposure); c=max(c,0.0);
  if(uVig>0.0){ vec2 d=gl_FragCoord.xy-0.5*uRes; float ct=uFpx/sqrt(uFpx*uFpx+dot(d,d)); c*=mix(1.0,ct*ct*ct*ct,uVig); }
  if(uLook==0) c=agx(c); else if(uLook==1) c=aces(c); else c=clamp(c,0.0,1.0);
  c=pow(c,vec3(1.0/2.2)); c+=(h12(gl_FragCoord.xy)-0.5)/255.0; o=vec4(c,1); }`;

function compile(gl, type, src){ const s=gl.createShader(type); gl.shaderSource(s,src); gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){ const log=gl.getShaderInfoLog(s); throw new Error('shader compile: '+log); } return s; }
function program(gl, vs, fs){ const p=gl.createProgram(); gl.attachShader(p,compile(gl,gl.VERTEX_SHADER,vs)); gl.attachShader(p,compile(gl,gl.FRAGMENT_SHADER,fs));
  gl.bindAttribLocation(p,0,'aPos'); gl.linkProgram(p); if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw new Error('link: '+gl.getProgramInfoLog(p)); return p; }

const LV=6, MAXL=48;
const lumOf=c=>0.2126*c[0]+0.7152*c[1]+0.0722*c[2];
function packLights(lights){ // schema in README "Light schema"; 6 vec4 per light (layout in pt.glsl)
  const L=new Float32Array(MAXL*LV*4); let n=0;
  for(const l of lights||[]){ if(n>=MAXL) break; const o=n*LV*4;
    const col=(l.color||[1,1,1]).map(c=>c*(l.power??1));
    const sd=l.dir||[0,0,-1]; const norm=Math.hypot(...sd)||1; const dir=sd.map(v=>v/norm);
    const prof=(l._profile??-1);
    if(l.type==='sphere'||l.type==='point'||l.type==='spot'){
      // power [W] -> intensity [W/sr]: I = P/(4pi)  (spot keeps the point-light intensity, like Blender; profiles peak at 1)
      const I=col.map(c=>c/(4*Math.PI));
      let ref=l.azimuth||[1,0,0]; if(Math.abs(ref[0]*dir[0]+ref[1]*dir[1]+ref[2]*dir[2])>0.99) ref=[0,1,0];
      const isSpot=l.type==='spot'&&prof<0;
      L.set([...l.pos,0, ...I,l.radius||0, ...dir, isSpot?Math.cos((l.angle||60)*Math.PI/360):-2,
             ...ref, isSpot?Math.cos((l.angle||60)*(1-(l.blend??0.3))*Math.PI/360):-2, 0,0,0,0, lumOf(I),prof,0,0],o);
    } else if(l.type==='rect'){
      // size [w,h] along u,v; radiance from power: Le = P/(area*pi)
      const u=l.u||[1,0,0], v=l.v||[0,1,0]; const hu=u.map(x=>x*l.size[0]/2/Math.hypot(...u)), hv=v.map(x=>x*l.size[1]/2/Math.hypot(...v));
      const area=l.size[0]*l.size[1]; const Le=col.map(c=>c/(area*Math.PI*((l.twoSided)?2:1)));
            const ca=(l.coneAngle||120)*Math.PI/360; // coneBlend: soft edge from cos(angle/2) to cos(angle*(1-blend)/2); without it, to 1 (v0 behaviour)
      L.set([...l.pos,1, ...Le,0, ...(l.coneDir||[0,0,-1]), l.coneDir?Math.cos(ca):-2, ...hu,(l.coneDir&&l.coneBlend!==undefined)?Math.cos(ca*(1-l.coneBlend)):-2, ...hv,l.twoSided?1:0,
             lumOf(Le)*area*(l.twoSided?2:1),-1,0,0],o);
    } else continue;
    n++; }
  return {data:L,count:n};
}
// GGX split-sum table: A,B with  E_spec(F0) = F0*A + B,  32x32 over (n.v, perceptual roughness)
function dfgTable(){
  const N=32, S=128, out=new Float32Array(N*N*4);
  const rad=i=>{ let b=i; b=((b<<16)|(b>>>16))>>>0; b=(((b&0x55555555)<<1)|((b&0xAAAAAAAA)>>>1))>>>0; b=(((b&0x33333333)<<2)|((b&0xCCCCCCCC)>>>2))>>>0;
    b=(((b&0x0F0F0F0F)<<4)|((b&0xF0F0F0F0)>>>4))>>>0; b=(((b&0x00FF00FF)<<8)|((b&0xFF00FF00)>>>8))>>>0; return b/4294967296; };
  for(let j=0;j<N;j++){ const r=j/(N-1); const a=Math.max(r*r,0.0015), a2=a*a;
    for(let i=0;i<N;i++){ const nv=Math.max(i/(N-1),1e-3); const v=[Math.sqrt(1-nv*nv),0,nv]; let A=0,B=0;
      const lam=x=>Math.sqrt(a2+(1-a2)*x*x);
      for(let s=0;s<S;s++){ const u1=(s+0.5)/S, u2=rad(s);
        const vs=[v[0]*a,v[1]*a,v[2]]; const ln=Math.hypot(...vs); vs[0]/=ln; vs[1]/=ln; vs[2]/=ln;
        const ph=2*Math.PI*u1, z=(1-u2)*(1+vs[2])-vs[2], st=Math.sqrt(Math.max(0,1-z*z));
        let h=[st*Math.cos(ph)+vs[0], st*Math.sin(ph)+vs[1], z+vs[2]]; h=[h[0]*a,h[1]*a,Math.max(h[2],1e-6)]; const hl=Math.hypot(...h); h=h.map(x=>x/hl);
        const vh=v[0]*h[0]+v[1]*h[1]+v[2]*h[2]; const l=[2*vh*h[0]-v[0],2*vh*h[1]-v[1],2*vh*h[2]-v[2]]; const nl=l[2]; if(nl<=0) continue;
        const g2=2*nl*nv/(nv*lam(nl)+nl*lam(nv)), g1=2*nv/(nv+lam(nv)); const w=g2/g1; const fc=Math.pow(1-Math.max(vh,0),5);
        A+=(1-fc)*w; B+=fc*w; }
      const o=(j*N+i)*4; out[o]=A/S; out[o+1]=B/S; } }
  return out;
}
// white balance: chromatic adaptation (Bradford) from a Planckian white at `kelvin` to D65, in linear sRGB
function planckXY(T){ T=Math.min(25000,Math.max(1667,T)); const t=1e3/T, t2=t*t, t3=t2*t;
  const x= T<=4000? -0.2661239*t3-0.2343589*t2+0.8776956*t+0.179910 : -3.0258469*t3+2.1070379*t2+0.2226347*t+0.240390;
  const y= T<=2222? -1.1063814*x**3-1.34811020*x*x+2.18555832*x-0.20219683 : T<=4000? -0.9549476*x**3-1.37418593*x*x+2.09137015*x-0.16748867 : 3.0817580*x**3-5.87338670*x*x+3.75112997*x-0.37001483;
  return [x,y]; }
const mul=(A,B)=>A.map((r,i)=>B[0].map((_,j)=>r.reduce((s,_,k)=>s+A[i][k]*B[k][j],0)));
const mv=(A,v)=>A.map(r=>r[0]*v[0]+r[1]*v[1]+r[2]*v[2]);
function inv3(m){ const [a,b,c]=m[0],[d,e,f]=m[1],[g,h,i]=m[2]; const A=e*i-f*h,B=-(d*i-f*g),C=d*h-e*g; const det=a*A+b*B+c*C;
  return [[A,-(b*i-c*h),b*f-c*e],[B,a*i-c*g,-(a*f-c*d)],[C,-(a*h-b*g),a*e-b*d]].map(r=>r.map(x=>x/det)); }
function wbMatrix(kelvin, gains){
  let M=[[1,0,0],[0,1,0],[0,0,1]];
  if(kelvin){ const RGB2XYZ=[[0.4124,0.3576,0.1805],[0.2126,0.7152,0.0722],[0.0193,0.1192,0.9505]], XYZ2RGB=inv3(RGB2XYZ);
    const BR=[[0.8951,0.2664,-0.1614],[-0.7502,1.7135,0.0367],[0.0389,-0.0685,1.0296]], BRi=inv3(BR);
    const [x,y]=planckXY(kelvin); const src=[x/y,1,(1-x-y)/y], dst=[0.95047,1,1.08883];
    const s=mv(BR,src), d=mv(BR,dst); const D=[[d[0]/s[0],0,0],[0,d[1]/s[1],0],[0,0,d[2]/s[2]]];
    M=mul(XYZ2RGB,mul(BRi,mul(D,mul(BR,RGB2XYZ)))); }
  const g=gains||[1,1,1]; M=M.map(r=>r.map((x,j)=>x*g[j]));
  return [M[0][0],M[1][0],M[2][0], M[0][1],M[1][1],M[2][1], M[0][2],M[1][2],M[2][2]]; // column-major
}
const PRESETS={ iphone:{vignette:0.35, bloom:0.02, bloomRadius:0.012}, none:{} };
// physical camera: exposure (stops) and/or EV100, white balance (Kelvin and/or gains), vignette, bloom.
// Per photo camera: a camera entry, or scene.photoLook[cameraName], may carry exposure (stops, added), wb (gains,
// replace), kelvin (replaces), ev100 (replaces).
function cameraSettings(scene, cam){
  const pl=((scene.photoLook||{})[cam&&cam.name])||{}; const cc=cam||{};
  const c=Object.assign({}, PRESETS[(scene.camera||{}).preset]||{}, scene.camera||{});
  for(const k of ['kelvin','ev100']){ if(pl[k]!==undefined) c[k]=pl[k]; if(cc[k]!==undefined) c[k]=cc[k]; }
  let mult=Math.pow(2, (scene.exposure??0)+(pl.exposure??0)+(cc.exposure??0));
  if(c.ev100!==undefined) mult*=683/(1.2*Math.pow(2,c.ev100)) * Math.pow(2, c.exposureComp??0);
  return {mult, wbm:wbMatrix(c.kelvin, cc.wb||pl.wb||scene.wb), vignette:c.vignette??0, bloom:c.bloom??0, bloomRadius:c.bloomRadius??0.012};
}
function camFrom(cam, W, H){ // cam: {pos, R_cv2world (3x3 rows), f_px_long, long_px}
  const f=cam.f_px_long*Math.max(W,H)/cam.long_px;
  const R=cam.R_cv2world; // row-major 3x3, world = R*cv
  const m=[R[0][0],R[1][0],R[2][0], R[0][1],R[1][1],R[2][1], R[0][2],R[1][2],R[2][2]];
  return {pos:cam.pos, mat:m, f};
}
function floatTex(gl, W, H, data){ const t=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,t); gl.texStorage2D(gl.TEXTURE_2D,1,gl.RGBA32F,W,H);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  if(data) gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,W,H,gl.RGBA,gl.FLOAT,data); return t; }

const SDF={
  init(canvas, fragSrc, scene){
    const gl=canvas.getContext('webgl2',{antialias:false,preserveDrawingBuffer:true}); if(!gl) throw new Error('no webgl2');
    if(!gl.getExtension('EXT_color_buffer_float')) throw new Error('no float RT');
    this.gl=gl; this.canvas=canvas; this.scene=scene;
    this.frag=fragSrc; this.progs={}; this.disp=program(gl,VS,DISPLAY);
    const vb=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,vb); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
    this.lights=packLights(scene.lights);
    const profs=scene._profiles||[]; const pd=new Float32Array(128*16*Math.max(1,profs.length)*4);
    profs.forEach((p,k)=>p.data.forEach((v,i)=>{ pd[(k*128*16+i)*4]=v; }));
    this.profTex=floatTex(gl,128,16*Math.max(1,profs.length),pd);
    this.dfgTex=floatTex(gl,32,32,dfgTable());
    this.cs=cameraSettings(scene);
    this.exposure=0; this.look=scene.look??0; this.sampleBase=0;
    this.env=scene.env||[0,0,0]; this.maxBounce=scene.maxBounce??5; this.mode=0; this.spp=1;
    this.omega=scene.omega??1.0; this.shadowIds=(scene.shadowTransparent||[]).slice(0,16); this.shadowT=scene.shadowT??0.9; this.emissiveGI=scene.emissiveGI?1:0; this.clampIndirect=scene.clampIndirect??8;
    this.resize(canvas.width,canvas.height);
    return this;
  },
  resize(W,H){ const gl=this.gl; this.W=W; this.H=H; this.canvas.width=W; this.canvas.height=H;
    this.tex=[0,1].map(()=>{ const ts=[0,1,2].map(()=>floatTex(gl,W,H));
      const fb=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
      ts.forEach((t,i)=>gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0+i,gl.TEXTURE_2D,t,0));
      gl.drawBuffers([gl.COLOR_ATTACHMENT0,gl.COLOR_ATTACHMENT1,gl.COLOR_ATTACHMENT2]); return {t:ts[0],ts,fb}; });
    this.reset(); },
  setCamera(cam){ this.cam=camFrom(cam,this.W,this.H); this.cs=cameraSettings(this.scene,cam); this.reset(); },
  reset(){ const gl=this.gl; for(const x of this.tex||[]){ gl.bindFramebuffer(gl.FRAMEBUFFER,x.fb); gl.clearColor(0,0,0,0); gl.clear(gl.COLOR_BUFFER_BIT); } this.frame=0; this.cur=0; this.samples=0; },
  // one pass over the image (optionally in tiles so each draw stays short)
  // the path tracer and the preview modes are two programs (compiled on first use): smaller shaders compile and run faster
  program(){ const k=this.mode===0?'pt':'pv'; if(!this.progs[k]){ let f=this.frag; const isPV=/#define SDF_PREVIEW/.test(f);
      if(k==='pv'&&!isPV) f=f.replace('precision highp int;\n','precision highp int;\n#define SDF_PREVIEW\n');
      if(k==='pt'&&isPV) f=f.replace(/#define SDF_PREVIEW\n/,'');
      this.progs[k]=program(this.gl,VS,f); } this.pt=this.progs[k]; return this.progs[k]; },
  setProgram(fragSrc){ this.frag=fragSrc; this.progs={}; this.reset(); }, // compat (integrator 22:15)
  // uniforms shared by the one-shader tracer and the split (wavefront) passes
  _uniforms(p, src){ const gl=this.gl; const u=n=>gl.getUniformLocation(p,n);
    ['uAccum','uAux1','uAux2'].forEach((n,i)=>{ gl.activeTexture(gl.TEXTURE0+i); gl.bindTexture(gl.TEXTURE_2D,src.ts[i]); gl.uniform1i(u(n),i); });
    gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D,this.profTex); gl.uniform1i(u('uProf'),3);
    gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D,this.dfgTex); gl.uniform1i(u('uDFG'),4);
    gl.uniform3fv(u('uCamPos'),this.cam.pos); gl.uniformMatrix3fv(u('uCamR'),false,this.cam.mat);
    gl.uniform1f(u('uFpx'),this.cam.f); gl.uniform2f(u('uRes'),this.W,this.H); gl.uniform1i(u('uFrame'),this.frame);
    gl.uniform1i(u('uSampleBase'),this.sampleBase+this.samples);
    gl.uniform1i(u('uSpp'),this.spp); gl.uniform1i(u('uMaxBounce'),this.maxBounce); gl.uniform1i(u('uMode'),this.mode);
    gl.uniform1f(u('uClampInd'),this.clampIndirect/(this.cs.mult*Math.pow(2,this.exposure)));
    gl.uniform1f(u('uOmega'),this.omega); gl.uniform1i(u('uNumShadowIds'),this.shadowIds.length); if(this.shadowIds.length) gl.uniform1iv(u('uShadowIds[0]'),this.shadowIds); gl.uniform1f(u('uShadowT'),this.shadowT); gl.uniform1i(u('uEmisGI'),this.emissiveGI);
    gl.uniform3fv(u('uEnv'),this.env); gl.uniform1i(u('uNumLights'),this.lights.count); gl.uniform4fv(u('uL[0]'),this.lights.data);
    return u; },
  pass(tile=0){ if(this.mode===0 && this.isWave()) return this.wavePass();
    const gl=this.gl, p=this.program(); const src=this.tex[this.cur], dst=this.tex[1-this.cur];
    gl.useProgram(p); gl.bindFramebuffer(gl.FRAMEBUFFER,dst.fb); gl.viewport(0,0,this.W,this.H);
    this._uniforms(p, src);
    if(tile>0 && tile<1e8){ gl.enable(gl.SCISSOR_TEST);
      for(let y=0;y<this.H;y+=tile) for(let x=0;x<this.W;x+=tile){ gl.scissor(x,y,tile,tile); gl.drawArrays(gl.TRIANGLES,0,3); gl.finish(); }
      gl.disable(gl.SCISSOR_TEST);
    } else gl.drawArrays(gl.TRIANGLES,0,3);
    this.cur=1-this.cur; this.frame++; this.samples+=this.spp; },
  // ---- split ("wavefront") path tracer, core/pt_wave.glsl (S15): assemble emits "#define SDF_WAVE 1" for it ----
  // init -> (march, shade) x up to 64 -> accumulate, per sample.  Four programs, each compiled on first use.
  isWave(){ return /#define SDF_WAVE\b/.test(this.frag); },
  waveProg(k){ const key='wave'+k; if(!this.progs[key]){ let f=this.frag.replace(/#define SDF_PREVIEW\n/,'');
      f=f.replace('precision highp int;\n','precision highp int;\n#define SDF_WAVE_PASS '+k+'\n'); this.progs[key]=program(this.gl,VS,f); }
    return this.progs[key]; },
  waveTargets(){ const gl=this.gl; if(this.wv && this.wv.W===this.W && this.wv.H===this.H) return this.wv;
    const mk=(fmt)=>{ const t=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,t); gl.texStorage2D(gl.TEXTURE_2D,1,fmt,this.W,this.H);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST); return t; };
    const fbo=(ts)=>{ const fb=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
      ts.forEach((t,i)=>gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0+i,gl.TEXTURE_2D,t,0));
      gl.drawBuffers(ts.map((_,i)=>gl.COLOR_ATTACHMENT0+i)); return fb; };
    const st=[0,1].map(()=>{ const ts=[...Array(8)].map(()=>mk(gl.RGBA32UI)); return {ts, fb:fbo(ts)}; });
    const hts=[0,1].map(()=>mk(gl.RGBA32F));
    this.wv={W:this.W,H:this.H,st,hit:{ts:hts,fb:fbo(hts)},buf:new Uint32Array(this.W*this.H*4)}; return this.wv; },
  wavePass(){ const gl=this.gl, wv=this.waveTargets(); const P=[1,2,3,4].map(k=>this.waveProg(k));
    const bindState=(p,u,S)=>{ S.ts.forEach((t,i)=>{ gl.activeTexture(gl.TEXTURE5+i); gl.bindTexture(gl.TEXTURE_2D,t); gl.uniform1i(u('uS'+i),5+i); });
      wv.hit.ts.forEach((t,i)=>{ gl.activeTexture(gl.TEXTURE13+i); gl.bindTexture(gl.TEXTURE_2D,t); gl.uniform1i(u('uH'+i),13+i); }); };
    const use=(k,fb,S)=>{ const p=P[k-1]; gl.useProgram(p); gl.bindFramebuffer(gl.FRAMEBUFFER,fb); gl.viewport(0,0,this.W,this.H);
      const u=this._uniforms(p,this.tex[this.cur]); if(S) bindState(p,u,S); return u; };
    const maxIt=this.waveMaxIt??64;
    for(let s=0;s<this.spp;s++){
      let cs=0;
      // the state textures are never sampled while they are the render target: unbind them first
      const unbind=()=>{ for(let i=5;i<15;i++){ gl.activeTexture(gl.TEXTURE0+i); gl.bindTexture(gl.TEXTURE_2D,null); } };
      unbind(); let u=use(1,wv.st[0].fb,null); gl.uniform1i(u('uWaveSample'),s); gl.drawArrays(gl.TRIANGLES,0,3);
      for(let it=0;it<maxIt;it++){
        unbind(); u=use(2,wv.hit.fb,wv.st[cs]); gl.uniform1i(u('uWaveSample'),s);
        for(let i=13;i<15;i++){ gl.activeTexture(gl.TEXTURE0+i); gl.bindTexture(gl.TEXTURE_2D,null); }   // hit textures are this pass's targets
        gl.drawArrays(gl.TRIANGLES,0,3);
        unbind(); u=use(3,wv.st[1-cs].fb,wv.st[cs]); gl.uniform1i(u('uWaveSample'),s); gl.drawArrays(gl.TRIANGLES,0,3);
        cs=1-cs;
        if(it>=5 && (it&3)===1){ // all paths finished?  (flag bit 20 of the packed ints, state word S4.w)
          gl.bindFramebuffer(gl.FRAMEBUFFER,wv.st[cs].fb); gl.readBuffer(gl.COLOR_ATTACHMENT4);
          gl.readPixels(0,0,this.W,this.H,gl.RGBA_INTEGER,gl.UNSIGNED_INT,wv.buf); gl.readBuffer(gl.COLOR_ATTACHMENT0);
          const sc=gl.isEnabled(gl.SCISSOR_TEST)?gl.getParameter(gl.SCISSOR_BOX):[0,0,this.W,this.H];
          let all=true; for(let y=sc[1];y<sc[1]+sc[3]&&all;y++) for(let x=sc[0];x<sc[0]+sc[2];x++){ if(!(wv.buf[(y*this.W+x)*4+3]&(1<<20))){ all=false; break; } }
          if(all) break; }
      }
      unbind(); u=use(4,this.tex[1-this.cur].fb,wv.st[cs]); gl.drawArrays(gl.TRIANGLES,0,3);
      this.cur=1-this.cur;
    }
    this.frame++; this.samples+=this.spp; },
  warmup(){ const gl=this.gl; gl.enable(gl.SCISSOR_TEST); gl.scissor(0,0,1,1); const s=this.spp; this.spp=1; this.pass(1e9); gl.disable(gl.SCISSOR_TEST);
    gl.readPixels(0,0,1,1,gl.RGBA,gl.FLOAT,new Float32Array(4)); this.spp=s; this.reset(); }, // forces the (slow) shader compile
  display(){ const gl=this.gl, p=this.disp; gl.useProgram(p); gl.bindFramebuffer(gl.FRAMEBUFFER,null); gl.viewport(0,0,this.W,this.H);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D,this.tex[this.cur].t);
    // preview/debug modes are lit by a neutral unitless key light: no physical-camera exposure, white balance or vignette
    // (those calibrate the path-traced lighting rig); only the interactive exposure knob applies.
    const pv=this.mode!==0, I3=[1,0,0,0,1,0,0,0,1];
    const u=n=>gl.getUniformLocation(p,n); gl.uniform1i(u('uAccum'),0); gl.uniform1f(u('uExposure'),(pv?1:this.cs.mult)*Math.pow(2,this.exposure));
    gl.uniformMatrix3fv(u('uWBM'),false,pv?I3:this.cs.wbm); gl.uniform1i(u('uLook'),this.look); gl.uniform2f(u('uRes'),this.W,this.H);
    gl.uniform1f(u('uFpx'),this.cam?this.cam.f:1); gl.uniform1f(u('uVig'),pv?0:this.cs.vignette);
    gl.drawArrays(gl.TRIANGLES,0,3); },
  readTex(i){ const gl=this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER,this.tex[this.cur].fb); gl.readBuffer(gl.COLOR_ATTACHMENT0+i);
    const a=new Float32Array(this.W*this.H*4); gl.readPixels(0,0,this.W,this.H,gl.RGBA,gl.FLOAT,a); gl.readBuffer(gl.COLOR_ATTACHMENT0); return a; },
  readHDR(){ return this.readTex(0); },          // rgb sum, sample count (bottom-up rows)
  readAux(){ return [this.readTex(1), this.readTex(2)]; }, // [albedo sum + lum^2 sum, normal sum + depth sum]
  loadHDR(data){ const gl=this.gl; gl.bindTexture(gl.TEXTURE_2D,this.tex[this.cur].t); gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,this.W,this.H,gl.RGBA,gl.FLOAT,data); },
};
SDF.util={packLights,dfgTable,wbMatrix,cameraSettings};
window.SDF=SDF;
})();
