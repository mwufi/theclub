// Shader variants for S12, built from the same scene assembly as the path tracer (core/assemble.mjs):
//   base  = core libs + modules + map()/getMaterial()   (everything buildShader emits before core/pt.glsl)
//   pt    = core/pt.glsl with main() renamed: S12 reuses its march/calcNormal, BSDF lobes, light sampling (incl.
//           IES profiles) and, for the bake, radiance() itself
//   bake  = base + pt + bake/bake_probe.glsl  (GI pass, or visibility pass with BK_DEPTH)
//   rt    = base + pt + bake/rt.glsl          (realtime shading)
import fs from 'node:fs'; import path from 'node:path';
import { buildShader, ROOT } from '../core/assemble.mjs';
const HERE=path.dirname(new URL(import.meta.url).pathname);
function ptLib(pt, probe){
  if(!/void\s+main\s*\(\s*\)\s*\{/.test(pt)) throw new Error('S12: core/pt.glsl has no main() to rename');
  for(const f of [/vec3\s+radiance\s*\(\s*vec3\s+\w+\s*,\s*vec3\s+\w+\s*\)/, /Lobes\s+buildLobes\s*\(/, /vec3\s+evalLobes\s*\(/, /vec3\s+sampleLight\s*\(/, /bool\s+shadowPass\s*\(/, /vec2\s+dfg\s*\(/])
    if(!f.test(pt)) throw new Error('S12: core/pt.glsl no longer has '+f.source+' (bake/rt.glsl uses it)');
  pt=pt.replace(/void\s+main\s*\(\s*\)\s*\{/,'void pt_main_unused(){');
  if(probe){ // probe rays: no emission at the first hit (the viewer adds the matching analytic lights live)
    const re=/if\(\s*deltaPrev\s*\|\|\s*uEmisGI\s*==\s*1\s*\)\s*\{/;
    if(re.test(pt)) pt=pt.replace(re,'if((deltaPrev && !(BK_PROBE_FIRST && b==0)) || uEmisGI==1){');
    else console.warn('S12 warning: could not find the first-hit emission line in pt.glsl; probes will also count emitters seen directly');
    pt='bool BK_PROBE_FIRST=true;\n'+pt;
  }
  return pt;
}
export function shaderParts(scene){
  const full=buildShader(scene,{wave:false}); // classic tracer: this file splices core/pt.glsl (S15 split tracer is the render default)
  const pt=fs.readFileSync(path.join(ROOT,'core','pt.glsl'),'utf8');
  const at=full.lastIndexOf(pt); if(at<0) throw new Error('S12: core/pt.glsl not found at the end of buildShader() output');
  return { base: full.slice(0,at), pt, rt: fs.readFileSync(path.join(HERE,'rt.glsl'),'utf8'),
           bakeMain: fs.readFileSync(path.join(HERE,'bake_probe.glsl'),'utf8') };
}
export function bakeShader(parts, depth=false){
  return parts.base+ptLib(parts.pt,true)+'\n'+(depth?'#define BK_DEPTH\n':'')+parts.bakeMain.replace('bool BK_PROBE_FIRST=true;','');
}
export function rtLib(parts){ return ptLib(parts.pt,false); }
export function rtShader(parts){ return parts.base+rtLib(parts)+'\n'+parts.rt; }
// grid: scene.bake = {min:[..], max:[..], spacing} (defaults cover the room incl. the storefront zone)
export function gridOf(scene, opt={}){
  const b=Object.assign({min:[-0.25,-0.25,0.05], max:[6.45,6.9,3.1], spacing:0.25}, scene.bake||{});
  if(opt.spacing) b.spacing=+opt.spacing;
  const n=b.min.map((m,i)=>Math.max(2,Math.round((b.max[i]-m)/b.spacing)+1));
  return {min:b.min, spacing:b.spacing, n};
}
