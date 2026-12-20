// Builds the full fragment shader for a scene JSON.  node-side and importable.
import fs from 'node:fs'; import path from 'node:path';
export const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
export function loadScene(scenePath){
  const scene = JSON.parse(fs.readFileSync(scenePath,'utf8'));
  const base = path.dirname(path.resolve(scenePath));
  // includes: other JSON files whose lights/modules get merged (e.g. a lighting rig)
  for(const inc of scene.include||[]){ const s=loadScene(path.resolve(base,inc));
    scene.modules=[...(s.modules||[]),...(scene.modules||[])]; scene.lights=[...(s.lights||[]),...(scene.lights||[])];
    for(const k of ['env','exposure','wb','look','maxBounce','unitsEV','camera','emissiveGI','clampIndirect','omega','shadowT']) if(scene[k]===undefined && s[k]!==undefined) scene[k]=s[k];
    scene.cameras={...(scene.cameras||{}),...(s.cameras||{})}; // later includes win (integrator, 22:15) scene.photoLook={...(s.photoLook||{}),...(scene.photoLook||{})};
    scene.defines=[...new Set([...(s.defines||[]),...(scene.defines||[])])];
    scene.shadowTransparent=[...new Set([...(s.shadowTransparent||[]),...(scene.shadowTransparent||[])])]; }
  scene.modules=(scene.modules||[]).map(m=>path.isAbsolute(m)?m:(fs.existsSync(path.resolve(base,m))?path.resolve(base,m):path.resolve(ROOT,m)));
  scene.modules=[...new Set(scene.modules)];
  resolveProfiles(scene, base);
  return scene;
}
// ---- light profiles (IES LM-63) -> 128 (theta 0..180) x 16 (phi 0..360) table, peak = 1 ----
export function parseIES(text){
  const after=text.split(/TILT\s*=\s*\w+/)[1]; const n=after.trim().split(/[\s,]+/).map(Number);
  let k=0; const nl=n[k++], lm=n[k++], mult=n[k++], nV=n[k++], nH=n[k++]; k+=5; k+=3;
  const V=n.slice(k,k+nV); k+=nV; const H=n.slice(k,k+nH); k+=nH;
  const C=[]; for(let h=0;h<nH;h++){ C.push(n.slice(k,k+nV)); k+=nV; }
  const vAt=(row,th)=>{ if(th<=V[0]) return row[0]; if(th>=V[nV-1]) return row[nV-1];
    let i=0; while(i<nV-2&&V[i+1]<th) i++; const f=(th-V[i])/(V[i+1]-V[i]); return row[i]*(1-f)+row[i+1]*f; };
  const hMax=H[nH-1];
  const hMap=ph=>{ // fold phi into the measured range using the usual IES symmetries
    if(nH===1) return 0; if(hMax<=90){ ph=ph%180; if(ph>90) ph=180-ph; } else if(hMax<=180){ if(ph>180) ph=360-ph; } return ph; };
  const at=(th,ph)=>{ if(nH===1) return vAt(C[0],th); ph=hMap(ph); let j=0; while(j<nH-2&&H[j+1]<ph) j++;
    const f=Math.min(1,Math.max(0,(ph-H[j])/((H[j+1]-H[j])||1))); return vAt(C[j],th)*(1-f)+vAt(C[j+1],th)*f; };
  const out=new Array(128*16).fill(0); let mx=0;
  for(let j=0;j<16;j++) for(let i=0;i<128;i++){ const v=at(i/127*180, j/16*360); out[j*128+i]=v; mx=Math.max(mx,v); }
  return {data:out.map(v=>v/(mx||1)), peakCd:mx*mult, lumens:nl*lm};
}
function resolveProfiles(scene, base){
  const profs=[], idx={};
  for(const l of scene.lights||[]){ if(!l.profile) continue;
    const name=l.profile;
    if(!(name in idx)){
      const cands=[path.resolve(base,name), path.join(ROOT,'core/ies',name), path.join(ROOT,'core/ies',name+'.ies'), path.join(ROOT,'core/ies',name+'_1000lm.ies')];
      const f=cands.find(c=>fs.existsSync(c)&&fs.statSync(c).isFile()); if(!f) throw new Error('light profile not found: '+name+' (looked in core/ies/)');
      idx[name]=profs.length; profs.push({name, ...parseIES(fs.readFileSync(f,'utf8'))}); }
    l._profile=idx[name]; }
  scene._profiles=profs.map(p=>({name:p.name,data:p.data}));
}
export function buildShader(scene, opts={}){
  const rd=f=>fs.readFileSync(path.join(ROOT,'core',f),'utf8');
  let src = `#version 300 es\nprecision highp float;\nprecision highp int;\n`;
  // PT_MIS: the tracer handles emissive SDF surfaces consistently with their analytic lights (emitters at physical
  // radiance count for camera / glass paths; the light carries them after rough bounces).  SDF_PT 1 = core v1.
  src += `#define PT_MIS\n#define SDF_PT 1\n`;
  src += rd('lib.glsl') + '\n' + rd('materials.glsl') + '\n' + rd('ids.glsl') + '\n';
  const maps=[], mats=[];
  // #defines: scene "defines" + "// @replaces NAME" lines in any module (turns off that blockout part)
  const defs=new Set(scene.defines||[]);
  if(opts.preview) defs.add('SDF_PREVIEW');   // preview-only build (engine.js also derives it on demand)
  for(const f of scene.modules){ for(const m of fs.readFileSync(f,'utf8').matchAll(/^\s*\/\/\s*@replaces\s+([A-Z0-9_ ]+)$/gm)) m[1].trim().split(/\s+/).forEach(d=>defs.add(d)); }
  src += [...defs].map(d=>`#define ${d}\n`).join('');
  for(const f of scene.modules){
    const name=path.basename(f,'.glsl').replace(/[^A-Za-z0-9_]/g,'_');
    const code=fs.readFileSync(f,'utf8');
    if(!new RegExp(`void\\s+map_${name}\\s*\\(`).test(code)) throw new Error(`${f}: must define void map_${name}(vec3 p, inout vec2 res)`);
    src += `\n// ===== module ${name} (${path.relative(ROOT,f)}) =====\n` + code + '\n';
    maps.push(`  map_${name}(p,res);`);
    if(new RegExp(`bool\\s+mat_${name}\\s*\\(`).test(code)) mats.push(`  if(mat_${name}(id,p,m)) return;`);
  }
  src += `\nvec2 map(vec3 p){\n  vec2 res=vec2(1e9,0.0);\n${maps.join('\n')}\n  return res;\n}\n`;
  src += `void getMaterial(int id, vec3 p, inout Mat m){\n  if(mat_core(id,p,m)) return;\n${mats.join('\n')}\n  m.albedo=vec3(1.0,0.0,1.0); // unknown id: magenta\n}\n`;
  // modules may reference map() (e.g. AO inside materials) only via forward declaration
  src = src.replace('struct Mat {', 'vec2 map(vec3 p);\nstruct Mat {');
  src += rd('pt.glsl');
  return src;
}
