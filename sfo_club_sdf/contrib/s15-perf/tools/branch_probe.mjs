// one-off: does SwiftShader skip untaken branches?
import { createRequire } from 'node:module';
const require=createRequire(new URL('../../../package.json', import.meta.url)); const puppeteer=require('puppeteer-core');
const heavy=`for(int i=0;i<HN;i++){ s=sin(s*1.37+float(i))*cos(s*0.71)+sqrt(abs(s)+1.0); }`;
const mk=(cond)=>`#version 300 es
precision highp float; uniform int uZero; uniform float uT; out vec4 o;
void main(){ float s=gl_FragCoord.x*0.01+uT; for(int k=0;k<200+uZero;k++){ s+=0.001; if(${cond}){ ${heavy} } } o=vec4(s); }`;
const variants={none:mk('false').replace('if(false){ '+heavy+' }',''), never:mk('uZero==1'), always:mk('uZero==0'),
  quarter:mk('(int(gl_FragCoord.x)&3)==0'), halfblock:mk('(int(gl_FragCoord.x)&8)==0') };
const b=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:'new',protocolTimeout:0,args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const pg=await b.newPage(); await pg.goto('about:blank');
for(const [k,f0] of Object.entries(variants)){ const f=f0.replace(/HN/g,'40');
  const r=await pg.evaluate(fs=>{ const c=document.createElement('canvas'); c.width=512;c.height=512; const gl=c.getContext('webgl2');
    const sh=(ty,s)=>{ const x=gl.createShader(ty); gl.shaderSource(x,s); gl.compileShader(x); if(!gl.getShaderParameter(x,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; };
    const p=gl.createProgram(); gl.attachShader(p,sh(gl.VERTEX_SHADER,'#version 300 es\nin vec2 aPos; void main(){ gl_Position=vec4(aPos,0,1); }')); gl.attachShader(p,sh(gl.FRAGMENT_SHADER,fs)); gl.bindAttribLocation(p,0,'aPos'); gl.linkProgram(p); gl.useProgram(p);
    const vb=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,vb); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
    const px=new Uint8Array(4); gl.viewport(0,0,512,512); gl.drawArrays(gl.TRIANGLES,0,3); gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);
    const t0=performance.now(); for(let i=0;i<3;i++){ gl.drawArrays(gl.TRIANGLES,0,3); gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px); } return (performance.now()-t0)/3; }, f);
  console.log(k, r.toFixed(1),'ms'); }
await b.close();
