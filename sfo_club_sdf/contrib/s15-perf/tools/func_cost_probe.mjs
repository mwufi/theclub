// S15 probe: ns per call of a few functions (woods_figure etc.) in isolation.  node contrib/s15-perf/tools/func_cost_probe.mjs
// one-off: ns per call of woods_figure and of its parts
import fs from 'node:fs'; import { createRequire } from 'node:module';
import { loadScene, buildCore } from '../../../core/assemble.mjs';
const require=createRequire(new URL('../../../package.json', import.meta.url)); const puppeteer=require('puppeteer-core');
const scene=loadScene(new URL('../../../scenes/room.json', import.meta.url).pathname);
const core=buildCore(scene,{plain:true,only:[]}).src;
const body={
 figSlatBig:`float h; float sd=7.0*float(int(gl_FragCoord.x)&31)+53.0; acc+=woods_figure(vec3(q.z*30.0, q.x*20.0, 0.0), woods_spec_oakSlat(), sd, h);`,
 figSlatSmall:`float h; float sd=7.0*float(int(gl_FragCoord.x)&31)+53.0; acc+=woods_figure(vec3(q.z, q.x, 0.0), woods_spec_oakSlat(), sd, h);`,
 figSlatBigFoot:`float h; gFoot=0.004; float sd=7.0*float(int(gl_FragCoord.x)&31)+53.0; acc+=woods_figure(vec3(q.z*30.0, q.x*20.0, 0.0), woods_spec_oakSlat(), sd, h);`,
 empty:`acc+=q.x;`,
 vnoise:`acc+=vnoise(q*37.0);`,
 fbm3:`acc+=fbm(q*37.0,3);`,
 figure:`float h; acc+=woods_figure(q, woods_spec_oakSlat(), 3.0, h);`,
 figureLVP:`float h; acc+=woods_figure(q, woods_spec_lvp(), 3.0, h);`,
 hash33:`acc+=hash33(q).x;`,
};
const mk=b=>core+`
uniform int uFrame; out vec4 o;
void main(){ vec3 q=vec3(gl_FragCoord.xy*0.0013, 0.3); gFoot=0.0008; float acc=0.0;
  for(int i=ZERO;i<20;i++){ q.z+=0.01; ${b} }
  o=vec4(acc); }`;
const br=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const pg=await br.newPage(); await pg.goto('about:blank');
for(const [k,b] of Object.entries(body)){
  const r=await pg.evaluate(fs=>{ const c=document.createElement('canvas'); c.width=256;c.height=256; const gl=c.getContext('webgl2');
    const sh=(ty,s)=>{ const x=gl.createShader(ty); gl.shaderSource(x,s); gl.compileShader(x); if(!gl.getShaderParameter(x,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; };
    const p=gl.createProgram(); gl.attachShader(p,sh(gl.VERTEX_SHADER,'#version 300 es\nin vec2 aPos; void main(){ gl_Position=vec4(aPos,0,1); }')); gl.attachShader(p,sh(gl.FRAGMENT_SHADER,fs)); gl.bindAttribLocation(p,0,'aPos'); gl.linkProgram(p); gl.useProgram(p);
    const vb=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,vb); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
    const px=new Uint8Array(4); gl.viewport(0,0,256,256); gl.drawArrays(gl.TRIANGLES,0,3); gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);
    const t0=performance.now(); for(let i=0;i<3;i++){ gl.drawArrays(gl.TRIANGLES,0,3); gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px); } return (performance.now()-t0)/3; }, mk(b));
  console.log(k.padEnd(10), (r*1e6/(256*256*20)).toFixed(0),'ns/call'); }
await br.close();
