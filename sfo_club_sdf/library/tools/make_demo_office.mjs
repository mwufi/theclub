import fs from 'node:fs';
import { lookAt } from './render_many.mjs';
const warm=[1,0.82,0.64], spot=(pos,dir,angle,power,name)=>({type:'spot',name,pos,dir,angle,blend:0.5,radius:0.03,color:warm,power});
const scene={
 title:'Library demo: focus room in an airport lounge (built only from library functions)',
 note:'S18 demo. Uses the room modules directly: SDF_NO_ROOM switches off their SFO placement, so only the functions remain. woods must precede arch.',
 defines:['SDF_NO_ROOM'],
 modules:['modules/woods.glsl','modules/arch.glsl','modules/stone.glsl','modules/lattice.glsl','modules/chair.glsl',
   'modules/furniture.glsl','modules/fixtures.glsl','modules/backdrop.glsl','library/lib_adapt.glsl','modules/demo_office.glsl'],
 env:[0.03,0.03,0.035], exposure:-0.2, look:0, maxBounce:4,
 lights:[
  spot([1.5,3.0,2.78],[0,0,-1],90,700,'downlight'), spot([2.7,3.0,2.78],[0,0,-1],90,700,'downlight'), spot([3.3,1.2,2.78],[0,0,-1],90,700,'downlight'),
  spot([0.7,3.32,2.74],[0,0.32,-1],50,260,'stone grazer'), spot([2.1,3.32,2.74],[0,0.32,-1],50,260,'stone grazer'), spot([3.5,3.32,2.74],[0,0.32,-1],50,260,'stone grazer'),
  spot([3.85,1.75,2.74],[0.35,0,-1],60,260,'lattice grazer'),
  {type:'rect',name:'lounge glow through the door',pos:[2.1,0.02,1.4],size:[2.0,1.6],u:[1,0,0],v:[0,0,1],color:[0.9,0.95,1.0],power:60}
 ],
 cameras:{
  demo_wide: lookAt([3.75,0.45,1.6],[1.4,3.1,0.95],80,4/3),
  demo_desk: lookAt([2.6,1.45,1.4],[1.6,3.6,1.0],55,4/3),
  demo_lattice: lookAt([1.1,2.7,1.45],[4.2,1.4,1.25],60,4/3),
  demo_stone_macro: lookAt([2.45,3.05,1.2],[2.25,3.6,1.12],40,4/3)
 }
};
// rect emits along cross(u,v) = (1,0,0)x(0,0,1) = (0,-1,0): toward -y, wrong way; flip v
scene.lights[7].v=[0,0,-1];
fs.writeFileSync(new URL('../../scenes/demo_office.json', import.meta.url), JSON.stringify(scene,null,1));
