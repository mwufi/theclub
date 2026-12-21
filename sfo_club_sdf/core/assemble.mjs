// Builds the full fragment shader for a scene JSON.  node-side and importable.
// loadScene/IES: S1.  buildCore/buildShader, module dispatch, material dispatch: S15 (scene performance),
// see contrib/s15-perf/NOTES.md.
import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto';
export const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
export function loadScene(scenePath){
  const scene = JSON.parse(fs.readFileSync(scenePath,'utf8'));
  const base = path.dirname(path.resolve(scenePath));
  // includes: other JSON files whose lights/modules get merged (e.g. a lighting rig)
  for(const inc of scene.include||[]){ const s=loadScene(path.resolve(base,inc));
    scene.modules=[...(s.modules||[]),...(scene.modules||[])]; scene.lights=[...(s.lights||[]),...(scene.lights||[])];
    for(const k of ['env','exposure','wb','look','maxBounce','unitsEV','camera','emissiveGI','clampIndirect','omega','shadowT']) if(scene[k]===undefined && s[k]!==undefined) scene[k]=s[k];
    scene.cameras={...(scene.cameras||{}),...(s.cameras||{})}; // later includes win (integrator, 22:15)
    scene.photoLook={...(s.photoLook||{}),...(scene.photoLook||{})};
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
const modName=f=>path.basename(f,'.glsl').replace(/[^A-Za-z0-9_]/g,'_');
// ---- S15 (scene performance) ----------------------------------------------------------------------------------
// Per-module metadata from header comments:
//   // @bounds x0 y0 z0 x1 y1 z1      world AABB holding every surface the module adds (several lines = union of boxes)
//   // @replaces NAME ...              #defines that switch off blockout parts
// Modules without @bounds use the boxes tools/bounds.mjs measured (scenes/bounds.json), only while the module's code
// hash still matches the one measured (an edited module runs unguarded until bounds.mjs is run again).
export const codeHash=code=>crypto.createHash('sha1').update(code).digest('hex').slice(0,12);
function autoBounds(scene){ const f=scene.boundsFile?path.resolve(ROOT,scene.boundsFile):path.join(ROOT,'scenes','bounds.json');
  try{ return JSON.parse(fs.readFileSync(f,'utf8')); }catch(e){ return {}; } }
export function moduleInfo(scene){
  const auto=autoBounds(scene);
  return scene.modules.map(f=>{ const code=fs.readFileSync(f,'utf8'); const name=modName(f);
    let boxes=[...code.matchAll(/^\s*\/\/\s*@bounds\s+([-+0-9.eE\s]+)$/gm)].map(m=>m[1].trim().split(/\s+/).map(Number)).filter(b=>b.length===6&&b.every(Number.isFinite));
    let boundsFrom=boxes.length?'module':null;
    const a=auto[name]; if(!boxes.length && a && a.hash===codeHash(code) && Array.isArray(a.boxes) && a.boxes.length){ boxes=a.boxes; boundsFrom='bounds.json'; }
    return {file:f, name, code, bytes:code.length, bounds:boxes.length?boxes:null, boundsFrom, autoStale:!!(a&&a.hash!==codeHash(code)),
            replaces:[...code.matchAll(/^\s*\/\/\s*@replaces\s+([A-Z0-9_ ]+)$/gm)].flatMap(m=>m[1].trim().split(/\s+/)),
            hasMap:new RegExp(`void\\s+map_${name}\\s*\\(`).test(code), hasMat:new RegExp(`bool\\s+mat_${name}\\s*\\(`).test(code)}; });
}
const fx=v=>{ let s=(+v).toFixed(4).replace(/0+$/,''); if(s.endsWith('.')) s+='0'; return s.includes('.')?s:s+'.0'; };
// The call of one module inside map().  A module with @bounds runs only when p is within res.x of its boxes, and
// only when p is within S15_SKIN of them; farther out the box distance itself (a valid lower bound) is returned as a
// proxy, so rays take cheap steps toward the module and the module's code runs only near its surfaces.
function guarded(m, plain){
  const call=`map_${m.name}(p,res);`;
  if(plain||!m.bounds) return `  ${call}`;
  const bd=m.bounds.map(b=>{ const c=[0,1,2].map(i=>(b[i]+b[i+3])/2), h=[0,1,2].map(i=>Math.abs(b[i+3]-b[i])/2);
    return `s15_box(p, vec3(${c.map(fx)}), vec3(${h.map(fx)}))`; });
  const expr=bd.reduce((a,b)=>`min(${a}, ${b})`);
  return `  { float b=${expr}; if(b<res.x){ if(b>S15_SKIN && !gS15Exact) res=vec2(b,S15_PROXY_ID); else ${call} } }`;
}
// Nested material calls.  A module that calls another module's material (arch's slats call mat_woods) inlines a
// second copy of that whole material into getMaterial(); on SwiftShader that made the full room path trace ~5x
// slower (9.9 -> 1.9 s/spp, contrib/s15-perf/NOTES.md).  getMaterial() is therefore a 2-pass loop: a module may
// hand a point over with  matUse(id, p); return true;  and the dispatch evaluates that id once, from the same copy.
// assemble rewrites the pattern  mat_<other>(ID, P, m); return true;  into that automatically (other patterns are
// left alone and reported by matCallsReport()).
function splitArgs(s, i){ // s[i]==='(' -> [args, indexAfterClose]
  let d=0, cur='', args=[]; for(let j=i;j<s.length;j++){ const c=s[j];
    if(c==='('){ if(d++>0) cur+=c; continue; } if(c===')'){ if(--d===0){ args.push(cur.trim()); return [args,j+1]; } cur+=c; continue; }
    if(c===','&&d===1){ args.push(cur.trim()); cur=''; continue; } cur+=c; }
  return [null,-1]; }
export function rewriteMatCalls(code, own, matNames, report){
  let out='', i=0; const re=/\bmat_([A-Za-z0-9_]+)\s*\(/g; let m;
  while((m=re.exec(code))){ const name=m[1]; const start=m.index;
    if(name===own || name==='core' || !matNames.includes(name)) continue;
    if(/\bbool\s+$/.test(code.slice(Math.max(0,start-12),start))) continue;       // a declaration
    const [args,end]=splitArgs(code, start+m[0].length-1); if(!args) continue;
    const semi=code.slice(end).match(/^\s*;/); if(!semi){ report&&report.push(`${own}: mat_${name}(...) used in an expression: left as is`); continue; }
    const after=end+semi[0].length;
    // what runs next: skip blanks, comments and an inactive '#else ... #endif' (we are in the #if branch)
    let rest=code.slice(after).replace(/^([ \t]*\/\/[^\n]*)?/,'').replace(/^\s*/,'');
    if(/^#\s*else\b/.test(rest)){ const e=rest.search(/^\s*#\s*endif\b.*$/m); rest=e<0?'':rest.slice(e).replace(/^\s*#\s*endif\b[^\n]*\n?/,''); }
    rest=rest.replace(/^(\s|\/\/[^\n]*\n)*/,'');
    if(args.length!==3 || !/^return\s+true\s*;/.test(rest)){ report&&report.push(`${own}: mat_${name}(...) not followed by 'return true;': left as is (nested copy of mat_${name})`); continue; }
    out+=code.slice(i,start)+`matUse(${args[0]}, ${args[1]});`; i=after; re.lastIndex=after;
    report&&report.push(`${own}: mat_${name}(${args[0]}, ...) -> matUse (shared dispatch)`); }
  return out+code.slice(i);
}
// Everything up to and including map() + getMaterial(), without the tracer.
// opts: preview (#define SDF_PREVIEW), plain (no S15 dispatch: the pre-S15 map()), exclude [names] / only [names]
//       (drop those map_<name>() calls; room_blockout is always kept; the code stays since modules share helpers),
//       matOnly name (getMaterial dispatches only that module; profiling)
export function buildCore(scene, opts={}){
  const rd=f=>fs.readFileSync(path.join(ROOT,'core',f),'utf8');
  const mods=moduleInfo(scene);
  const called=m=>!(opts.exclude&&opts.exclude.includes(m.name)) && !(opts.only&&m.name!=='room_blockout'&&!opts.only.includes(m.name));
  let src = `#version 300 es\nprecision highp float;\nprecision highp int;\n`;
  // PT_MIS: the tracer handles emissive SDF surfaces consistently with their analytic lights (emitters at physical
  // radiance count for camera / glass paths; the light carries them after rough bounces).  SDF_PT 1 = core v1.
  src += `#define PT_MIS\n#define SDF_PT 1\n`;
  src += rd('lib.glsl') + '\n' + rd('materials.glsl') + '\n' + rd('ids.glsl') + '\n';
  // #defines: scene "defines" + "// @replaces NAME" lines in any module (turns off that blockout part)
  const defs=new Set(scene.defines||[]);
  if(opts.preview) defs.add('SDF_PREVIEW');   // preview-only build (engine.js also derives it on demand)
  for(const m of mods) if(called(m)) m.replaces.forEach(d=>defs.add(d));
  src += [...defs].map(d=>`#define ${d}\n`).join('');
  src += `
// ---- S15 dispatch (core/assemble.mjs; contrib/s15-perf/NOTES.md) ----
#define S15_SKIN 0.05        // nearer than this to a module's @bounds box: run the module; farther: box distance proxy
#define S15_PROXY_ID 0.0     // id of a proxy distance (never a hit: a proxy is always > S15_SKIN)
bool gS15Exact=false;        // true: run every module in reach (tools that need exact distances, not just safe ones)
int gMatUseId=-1; vec3 gMatUseP=vec3(0);
// inside mat_<module>: hand this point to another material id (any module's) instead of calling its mat_ directly
void matUse(int id, vec3 p){ gMatUseId=id; gMatUseP=p; }
float s15_box(vec3 p, vec3 c, vec3 h){ vec3 q=abs(p-c)-h; return length(max(q,0.0))+min(max(q.x,max(q.y,q.z)),0.0); }
`;
  // forward declarations: module order is not load-bearing (e.g. arch calls mat_woods)
  src += mods.map(m=>`void map_${m.name}(vec3 p, inout vec2 res);\n`+(m.hasMat?`bool mat_${m.name}(int id, vec3 p, inout Mat m);\n`:'')).join('');
  const maps=[], mats=[]; const matNames=mods.filter(m=>m.hasMat).map(m=>m.name); const rep=opts.report||[];
  for(const m of mods){
    if(!opts.plain && !opts.nestedMats) m.code=rewriteMatCalls(m.code, m.name, matNames, rep);
    if(!m.hasMap) throw new Error(`${m.file}: must define void map_${m.name}(vec3 p, inout vec2 res)`);
    src += `\n// ===== module ${m.name} (${path.relative(ROOT,m.file)}) =====\n` + m.code + '\n';
    if(called(m)) maps.push(guarded(m, opts.plain || !(opts.dispatch ?? scene.dispatch ?? false)));
    if(m.hasMat && !(opts.matOnly && opts.matOnly!==m.name)) mats.push(m.name);
  }
  src += `\nvec2 map(vec3 p){\n  vec2 res=vec2(1e9,0.0);\n${maps.join('\n')}\n  return res;\n}\n`;
  if(opts.plain||opts.nestedMats)
    src += `void getMaterial(int id, vec3 p, inout Mat m){\n  if(mat_core(id,p,m)) return;\n${mats.map(n=>`  if(mat_${n}(id,p,m)) return;`).join('\n')}\n  m.albedo=vec3(1.0,0.0,1.0); // unknown id: magenta\n}\n`;
  else // one copy of every material; a matUse() hand-over runs the dispatch a second time (S15)
    src += `void getMaterial(int id0, vec3 p0, inout Mat m){\n  int id=id0; vec3 p=p0;\n  for(int k=ZERO;k<2;k++){\n    gMatUseId=-1;\n    if(mat_core(id,p,m)){}\n${mats.map(n=>`    else if(mat_${n}(id,p,m)){}`).join('\n')}\n    else m.albedo=vec3(1.0,0.0,1.0); // unknown id: magenta\n    if(gMatUseId<0) return;\n    id=gMatUseId; p=gMatUseP;\n  }\n}\n`;
  // modules may reference map() (e.g. AO inside materials) only via forward declaration
  src = src.replace('struct Mat {', 'vec2 map(vec3 p);\nstruct Mat {');
  return {src, modules:mods};
}
// Perf experiments without editing modules: SDF_SHADER_PATCH=patch.json (a list of [find, replace] string pairs,
// each must match) is applied to every shader built, e.g. to stub one material and time render.mjs.
function applyPatch(src){
  const f=process.env.SDF_SHADER_PATCH; if(!f) return src;
  for(const [a,b] of JSON.parse(fs.readFileSync(f,'utf8'))){ if(!src.includes(a)) throw new Error('SDF_SHADER_PATCH: not found: '+a.slice(0,80)); src=src.split(a).join(b); }
  return src;
}
// opts.wave / scene "wavefront": true / env SDF_WAVE=1|0 -> the split path tracer (core/pt_wave.glsl; engine.js runs its
// passes).  Default ON since 2026-12-20 23:59 (S1 + integrator sign-off); SDF_WAVE=0 / "wavefront": false /
// {wave:false} brings back the single-shader tracer (still used by the HTML viewer).
export function waveOn(scene, opts={}){ const e=process.env.SDF_WAVE; return opts.wave ?? (e==='1'?true:e==='0'?false:undefined) ?? (scene.wavefront ?? true); }
export function buildShader(scene, opts={}){
  const rd=f=>fs.readFileSync(path.join(ROOT,'core',f),'utf8');
  let src=buildCore(scene,opts).src + rd('pt.glsl');
  if(!opts.preview && waveOn(scene,opts)) src=src.replace('precision highp int;\n','precision highp int;\n#define SDF_WAVE 1\n') + '\n' + rd('pt_wave.glsl');
  return applyPatch(src);
}
