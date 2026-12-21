// S12 realtime runtime (browser).  Runs next to core/engine.js and shares its GL context, light packing,
// camera and tone mapping:  SDFRT.init(SDF, rtFragSrc); await SDFRT.loadProbes(bakeJSON); SDFRT.frame(); SDFRT.display();
(function(){
const VS='#version 300 es\nin vec2 aPos; void main(){ gl_Position=vec4(aPos,0,1); }';
function compile(gl,type,src){ const s=gl.createShader(type); gl.shaderSource(s,src); gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw new Error('rt shader compile: '+gl.getShaderInfoLog(s)); return s; }
function halton(i,b){ let f=1,r=0; while(i>0){ f/=b; r+=f*(i%b); i=Math.floor(i/b); } return r; }
async function gunzipB64(b64){
  const bin=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));
  const ds=new Blob([bin]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(ds).arrayBuffer()); }
const RT={
  maxHistMoving:12, maxHistStill:4096, shadowAll:6, picks:1, ao:1.0, gi:1.0, view:0, reflect:1, steps:256,
  init(SDF, frag){
    const gl=SDF.gl; this.SDF=SDF; this.gl=gl;
    const p=gl.createProgram(); gl.attachShader(p,compile(gl,gl.VERTEX_SHADER,VS)); gl.attachShader(p,compile(gl,gl.FRAGMENT_SHADER,frag));
    gl.bindAttribLocation(p,0,'aPos'); gl.linkProgram(p); if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw new Error('rt link: '+gl.getProgramInfoLog(p));
    this.prog=p; this.loc={}; this.frameNo=0; this.hasProbes=0;
    this.probeTex=gl.createTexture(); gl.bindTexture(gl.TEXTURE_3D,this.probeTex);
    gl.texImage3D(gl.TEXTURE_3D,0,gl.RGBA16F,6,1,1,0,gl.RGBA,gl.HALF_FLOAT,new Uint16Array(24));
    for(const k of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_3D,k,gl.NEAREST);
    this.grid={min:[0,0,0],n:[1,1,1],spacing:1};
    this.resize(SDF.W,SDF.H); return this; },
  async loadProbes(bake){ const gl=this.gl; const raw=await gunzipB64(bake.data); const h=new Uint16Array(raw.buffer);
    const [nx,ny,nz]=bake.grid.n; gl.bindTexture(gl.TEXTURE_3D,this.probeTex);
    if((bake.texelsPerProbe||4)!==6) throw new Error('bake format v'+bake.version+' is too old: re-run bake/bake.mjs');
    gl.texImage3D(gl.TEXTURE_3D,0,gl.RGBA16F,nx*6,ny,nz,0,gl.RGBA,gl.HALF_FLOAT,h);
    this.grid=bake.grid; this.hasProbes=1; this.reset(); },
  resize(W,H){ const gl=this.gl; this.W=W; this.H=H;
    for(const s of this.sets||[]){ gl.deleteTexture(s.c); gl.deleteTexture(s.d); gl.deleteFramebuffer(s.fb); }
    this.sets=[0,1].map(()=>{ const fb=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
      const mk=(fmt,att)=>{ const t=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,t); gl.texStorage2D(gl.TEXTURE_2D,1,fmt,W,H);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
        gl.framebufferTexture2D(gl.FRAMEBUFFER,att,gl.TEXTURE_2D,t,0); return t; };
      const s={fb, c:mk(gl.RGBA32F,gl.COLOR_ATTACHMENT0), d:mk(gl.RGBA32F,gl.COLOR_ATTACHMENT1)};
      gl.drawBuffers([gl.COLOR_ATTACHMENT0,gl.COLOR_ATTACHMENT1]); return s; });
    this.reset(); },
  reset(){ const gl=this.gl; for(const s of this.sets){ gl.bindFramebuffer(gl.FRAMEBUFFER,s.fb);
      gl.clearBufferfv(gl.COLOR,0,[0,0,0,1]); gl.clearBufferfv(gl.COLOR,1,[-1,0,0,0]); } this.cur=0; this.prevCam=null; this.still=0; },
  frame(tile=0){ const gl=this.gl, S=this.SDF, p=this.prog; const cam=S.cam; if(!cam) return;
    if(S.W!==this.W||S.H!==this.H) this.resize(S.W,S.H);
    const key=JSON.stringify([cam.pos,cam.mat,cam.f]); const isStatic=this.prevCam&&this.prevKey===key;
    this.still=isStatic?this.still+1:0;
    const prev=this.prevCam||cam;
    const src=this.sets[this.cur], dst=this.sets[1-this.cur];
    gl.useProgram(p); gl.bindFramebuffer(gl.FRAMEBUFFER,dst.fb); gl.viewport(0,0,this.W,this.H);
    const u=n=>(n in this.loc)?this.loc[n]:(this.loc[n]=gl.getUniformLocation(p,n));
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D,src.c); gl.uniform1i(u('uHistC'),0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D,src.d); gl.uniform1i(u('uHistD'),1);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_3D,this.probeTex); gl.uniform1i(u('uProbes'),2);
    const i=this.frameNo; const j=[halton((i%1024)+1,2),halton((i%1024)+1,3)];
    gl.uniform3fv(u('uCamPos'),cam.pos); gl.uniformMatrix3fv(u('uCamR'),false,cam.mat); gl.uniform1f(u('uFpx'),cam.f);
    gl.uniform3fv(u('uPrevCamPos'),prev.pos); gl.uniformMatrix3fv(u('uPrevCamR'),false,prev.mat); gl.uniform1f(u('uPrevFpx'),prev.f);
    gl.uniform2f(u('uRes'),this.W,this.H); gl.uniform1i(u('uFrame'),i); gl.uniform2fv(u('uJitter'),j);
    gl.uniform1i(u('uStatic'),isStatic?1:0); gl.uniform1f(u('uMaxHist'),this.still>2?this.maxHistStill:this.maxHistMoving);
    // the path tracer's own uniforms/tables (rt.glsl calls its BSDF, light sampling and glass rules)
    gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D,S.profTex); gl.uniform1i(u('uProf'),3);
    gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D,S.dfgTex); gl.uniform1i(u('uDFG'),4);
    gl.uniform1f(u('uOmega'),1.0); gl.uniform1i(u('uNumShadowIds'),S.shadowIds.length); if(S.shadowIds.length) gl.uniform1iv(u('uShadowIds[0]'),S.shadowIds);
    gl.uniform1f(u('uShadowT'),S.shadowT); gl.uniform1i(u('uEmisGI'),S.emissiveGI);
    gl.uniform1f(u('uClampInd'),S.clampIndirect/(S.cs.mult*Math.pow(2,S.exposure)));
    gl.uniform3fv(u('uEnv'),S.env); gl.uniform1i(u('uNumLights'),S.lights.count); gl.uniform4fv(u('uL[0]'),S.lights.data);
    gl.uniform3fv(u('uGridMin'),this.grid.min); gl.uniform3iv(u('uGridN'),this.grid.n); gl.uniform1f(u('uSpacing'),this.grid.spacing);
    gl.uniform1i(u('uHasProbes'),this.hasProbes); gl.uniform1i(u('uShadowAll'),this.shadowAll); gl.uniform1f(u('uAO'),this.ao);
    gl.uniform1f(u('uGI'),this.gi); gl.uniform1i(u('uView'),this.view); gl.uniform1i(u('uReflect'),this.reflect); gl.uniform1i(u('uSteps'),this.steps); gl.uniform1i(u('uPicks'),this.picks);
    if(tile>0){ gl.enable(gl.SCISSOR_TEST); // headless/CPU: keep each draw short so the GPU process is not reset
      for(let y=0;y<this.H;y+=tile) for(let x=0;x<this.W;x+=tile){ gl.scissor(x,y,tile,tile); gl.drawArrays(gl.TRIANGLES,0,3); gl.finish(); }
      gl.disable(gl.SCISSOR_TEST); } else gl.drawArrays(gl.TRIANGLES,0,3);
    this.cur=1-this.cur; this.frameNo++; this.prevCam={pos:[...cam.pos],mat:[...cam.mat],f:cam.f}; this.prevKey=key; },
  // tone map through core/engine.js's display pass (same exposure / WB / look as the path tracer)
  display(){ const S=this.SDF; const slot=S.tex[S.cur]; const keep=slot.t; slot.t=this.sets[this.cur].c; try{ S.display(); } finally{ slot.t=keep; } },
};
window.SDFRT=RT;
})();
