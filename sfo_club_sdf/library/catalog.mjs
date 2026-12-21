// The library catalogue: one entry per reusable function (assets) and per material board.
// Single source for library/README.md, library/index.html and the gallery renders (tools/gallery.mjs).
//
// Asset entry:  key, title, modules (library/lib/<m>.glsl needed), fn (signature), frame, params, ids,
//   map  : GLSL body run in the stage frame (q = p, metres, z up, floor z = 0, assets face -Y toward the
//          camera); call addObj(res, d, id).  It is wrapped in a bound box test (box below).
//   mat  : optional GLSL body of the gallery module's material function (for ids 1150..1199 that the map
//          re-labels so it can shade them through an adapter from library/lib_adapt.glsl).
//   box  : [cx,cy,cz, hx,hy,hz] bound of the asset (also frames the camera), view: {yaw, pitch, fov, dist}
//   flip : true for ceiling assets shown upside down (they hang "up" from a panel on the floor).
export const ASSETS = [
{ key:'chair', title:'Management chair', modules:['chair'], fn:'float chair_sdf(vec3 p, float seed, out float matId)\nfloat chair_sdf_pose(vec3 p, float seed, float swivel, float tiltRad, out float matId)\nbool  chair_shadeLocal(int id, vec3 pWorld, vec3 qUpper, inout Mat m)\nvec3  chair_upperFrame(vec3 pLocal, float swivel, float tiltRad)',
  frame:'origin on the floor under the column, faces -Y, seat top 0.46, back top 0.93', ids:'500-505 (leather, hide, polished alu, plastic, chrome, tread); 500 stitches need chair_shadeLocal off the SFO desks',
  params:'seed picks base rotation (and swivel/tilt for chair_sdf); swivel rad about Z; tiltRad back tilt about the mechanism pivot',
  map:`float m; float d=chair_sdf_pose(q,1.0,0.3,0.04,m); if(m==float(CHAIR_LEATHER)) m=1150.0; addObj(res,d,m);`,
  mat:`if(id==1150) return chair_shadeLocal(CHAIR_LEATHER,p,chair_upperFrame(p,0.3,0.04),m);`,
  box:[0,0,0.48, 0.36,0.38,0.5], view:{yaw:-35,pitch:14} },
{ key:'desk', title:'Desk (walnut top, legs, modesty panel, grommets)', modules:['furniture','woods'], fn:'float fur_desk(vec3 q, float w, float d, float h, out float id)',
  frame:'origin = centre of the footprint on the floor, +y = back (toward the wall)', ids:'404 walnut, 410 base, 600-612 metal/grommet',
  params:'w, d, h: width, depth, top height (room: 1.55, 0.66, 0.74)',
  map:`float id; float d=fur_desk(q,1.55,0.66,0.74,id); addObj(res,d,id);`, box:[0,0,0.38, 0.8,0.36,0.4], view:{yaw:-30,pitch:22} },
{ key:'credenza', title:'Credenza (quartz top, oak cabinet)', modules:['furniture','woods'], fn:'float fur_credenzaP(vec3 q, float len, float depth, float endSkew, out float id)\nfloat fur_credenza(vec3 q, out float id)   (the SFO one)',
  frame:'q.x along the run from the left (closed) end, q.y = 0 at the top\'s front edge, +y to the wall, z up', ids:'405 oak, 600 quartz, 601-612',
  params:'len at the wall, depth, endSkew rad (0 = square end; SFO ~25 deg); keep the front length >= 1.55 m; height 0.87',
  map:`float id; float d=fur_credenzaP(q+vec3(0.81,0.28,0.0),1.62,0.55,0.0,id); addObj(res,d,id);`, box:[0,0,0.45, 0.85,0.34,0.47], view:{yaw:-28,pitch:20} },
{ key:'shelf', title:'Floating shelf', modules:['furniture'], fn:'float fur_shelf(vec3 q, float len, float depth, float t)',
  frame:'q.x 0..len along the wall, q.y = 0 at the wall and -depth at the front, q.z 0..t', ids:'returns distance only (room uses 601 black metal)',
  params:'len, depth, thickness', map:`addObj(res, fur_shelf(q-vec3(-0.45,0.14,0.45),0.9,0.26,0.04), float(FUR_METAL_K));
  addObj(res, sdBox(q-vec3(0,0.16,0.45),vec3(0.55,0.02,0.45)), 1100.0);`, box:[0,0.04,0.45, 0.55,0.14,0.45], view:{yaw:-32,pitch:24} },
{ key:'wastecounter', title:'Waste counter', modules:['furniture','woods'], fn:'float fur_wasteCounter(vec3 q, out float id)',
  frame:'origin = centre of the footprint on the floor, x along the long side', ids:'405 oak, 607 solid surface, 605 steel, 410 kick',
  params:'none (0.60 x 0.48 x 0.92)', map:`float id; float d=fur_wasteCounter(vec3(-q.x,-q.y,q.z),id); addObj(res,d,id);`, box:[0,0,0.46, 0.32,0.26,0.47], view:{yaw:-38,pitch:24} },
{ key:'print', title:'Framed tree-ring print', modules:['fixtures'], fn:'float fixtures_print(vec3 q, out float id)\nvoid  fixtures_printShade(vec2 uv, int style, inout Mat m)\nvec2  fixtures_ring_ink(vec2 uv, int style, float fw)',
  frame:'x right, y up, z out of the wall; back of the frame at z = 0, art centre at q.xy = 0; 0.77 m square', ids:'650 frame, 651 mat, 652 print (off the SFO wall: relabel and call fixtures_printShade), 653 glazing',
  params:'style 0,1,2 = the three SFO prints, any other int = seeded variant; fw = filter width (pass gFoot)',
  map:`vec3 w=vec3(q.x, q.z-0.55, 0.06-q.y); float id; float d=fixtures_print(w,id); if(id==float(FX_PRINT)) id=1150.0; addObj(res,d,id);
  addObj(res, sdBox(q-vec3(0,0.08,0.55),vec3(0.6,0.02,0.55)), 1100.0);`,
  mat:`if(id==1150){ fixtures_printShade(vec2(p.x,p.z-0.55),0,m); return true; }`, box:[0,0.0,0.55, 0.45,0.1,0.45], view:{yaw:-12,pitch:6,fov:34} },
{ key:'print_styles', title:'Tree-ring stamp styles (fixtures_ring_ink)', modules:['fixtures'], fn:'vec2 fixtures_ring_ink(vec2 uv, int style, float fw)',
  frame:'uv metres from the art centre', ids:'shading helper', params:'styles shown: 0, 1, 2, 5, 9, 23',
  map:`vec3 w=q; w.x=q.x-0.42*clamp(round(q.x/0.42),-1.0,1.0); float row=q.z>0.55?1.0:0.0; w=vec3(w.x, q.z-(row>0.5?0.77:0.33), 0.06-q.y);
  float id; float d=fixtures_print(w/0.52,id)*0.52; if(id==float(FX_PRINT)) id=1150.0; addObj(res,d,id);
  addObj(res, sdBox(q-vec3(0,0.08,0.55),vec3(0.75,0.02,0.55)), 1100.0);`,
  mat:`if(id==1150){ float c=clamp(round(p.x/0.42),-1.0,1.0); float row=p.z>0.55?1.0:0.0; int st=int(row>0.5? (c<-0.5?0.0:c<0.5?1.0:2.0) : (c<-0.5?5.0:c<0.5?9.0:23.0));
    vec2 w=vec2(p.x-0.42*c, p.z-(row>0.5?0.77:0.33))/0.52; fixtures_printShade(w,st,m); return true; }`,
  box:[0,0.0,0.55, 0.62,0.1,0.45], view:{yaw:0,pitch:4,fov:34} },
{ key:'wallplates', title:'Wall devices: duplex, data plate, thermostat', modules:['fixtures'], fn:'float fixtures_duplex(vec3 q, out float id)\nfloat fixtures_dataplate(vec3 q, out float id)\nfloat fixtures_thermostat(vec3 q, out float id)',
  frame:'x right, y up, z out of the wall (wall surface z = 0), plate centre at q.xy = 0', ids:'654-659, 667-670',
  params:'none', map:`float id, d; vec3 w=vec3(q.x, q.z-0.2, 0.03-q.y);
  d=fixtures_duplex(w+vec3(0.09,0,0),id); addObj(res,d,id);
  d=fixtures_dataplate(w,id); addObj(res,d,id);
  d=fixtures_thermostat(w-vec3(0.10,0,0),id); addObj(res,d,id);
  addObj(res, sdBox(q-vec3(0,0.05,0.2),vec3(0.25,0.02,0.2)), 1100.0);`, box:[0,0,0.2, 0.17,0.05,0.09], view:{yaw:-18,pitch:8,fov:30} },
{ key:'sign', title:'"Stay Connected" table sign', modules:['fixtures'], fn:'float fixtures_sign(vec3 q, out float id)\nvoid  fixtures_signShade(vec3 q, inout Mat m)',
  frame:'origin = centre of the base footprint on the desk, x right, y toward the wall, z up', ids:'658 card (off the SFO desk: relabel and call fixtures_signShade), 659 base',
  params:'none', map:`float id; float d=fixtures_sign(q,id); if(id==float(FX_SIGN_CARD)) id=1150.0; addObj(res,d,id);`,
  mat:`if(id==1150){ fixtures_signShade(p, m); return true; }`, box:[0,0,0.07, 0.07,0.03,0.07], view:{yaw:-15,pitch:10,fov:30} },
{ key:'ceiling', title:'Ceiling kit: T-bar grid + devices (shown upside down)', modules:['arch','fixtures'], fn:'float arch_tbarGrid(vec2 xy, float z, float fieldZ, vec2 o, vec2 pitch)\nvoid  arch_tileShade(vec2 gridUV, vec2 pitch, inout Mat m)\nfloat fixtures_smoke/sensor/strobe/speaker/downlight/diffuser(vec3 c, out float id)\nfloat fixtures_grille(vec3 c, vec2 hs, out float id)',
  frame:'devices: origin at the device centre on the ceiling plane, c.z = height ABOVE the ceiling (negative hangs below)', ids:'102 tile (SFO grid; elsewhere arch_tileShade), 103 T-bar (arch), 660-666 (fixtures)',
  params:'grid origin o and pitch (SFO: 0.6096 x 1.2192); grille half size hs', flip:true,
  map:`vec3 c=vec3(q.xy,0.03-q.z); float id, d; float zc=3.12+c.z;
  addObj(res, sdBox(q-vec3(0,0,0.015),vec3(0.9,0.62,0.015)), 1150.0);
  addObj(res, max(arch_tbarGrid(q.xy, zc, 3.12, vec2(0.0), vec2(0.6,1.2)), sdBox(q-vec3(0,0,0.03),vec3(0.9,0.62,0.03))), float(ARCH_TBAR));
  d=fixtures_diffuser(c-vec3(-0.30,0.30,0),id); addObj(res,d,id);
  d=fixtures_downlight(c-vec3(0.30,0.30,0),id); addObj(res,d,id);
  d=fixtures_smoke(c-vec3(0.62,0.32,0),id); addObj(res,d,id);
  d=fixtures_speaker(c-vec3(0.30,-0.30,0),id); addObj(res,d,id);
  d=fixtures_strobe(c-vec3(-0.30,-0.30,0),id); addObj(res,d,id);
  d=fixtures_sensor(c-vec3(0.62,-0.32,0),id); addObj(res,d,id);
  d=fixtures_grille(c-vec3(-0.70,0.0,0),vec2(0.12,0.28),id); addObj(res,d,id);`,
  mat:`if(id==1150){ arch_tileShade(p.xy/vec2(0.6,1.2), vec2(0.6,1.2), m); return true; }`,
  box:[0,0,0.04, 0.9,0.62,0.06], view:{yaw:-20,pitch:55,fov:36} },
{ key:'stone', title:'Carved limestone wall (stone_wall)', modules:['stone'], fn:'float stone_wall(vec3 q, float seed, out vec4 info)\nvoid  stone_shade(int id, vec3 q, float seed, vec3 T, vec3 B, inout Mat m)\nfloat stone_design(vec2 qTile, int design, int orient)   (S14)',
  frame:'q.x along the wall, q.y up, q.z out of the face (room side > 0; carvings go below z = 0)', ids:'200 face, 201 grout (off the SFO walls: relabel and call stone_shade), 202 base',
  params:'seed: wall variant (room: 1 desk wall, 2 lattice wall); info = (carve depth, tile hash, groove, tone)',
  map:`vec3 w=vec3(q.x+0.55, q.z-0.10, 0.05-q.y); vec4 info; float d=stone_wall(w,1.0,info);
  d=max(d, sdBox(q-vec3(0,0.10,0.5),vec3(0.5,0.05,0.4)));
  addObj(res, d, (info.z>0.5 && w.z< -info.x-0.0016)?1151.0:1150.0);
  addObj(res, sdBox(q-vec3(0,0.05,0.05),vec3(0.5,0.006,0.05)), float(STONE_BASE));`,
  mat:`if(id==1150||id==1151){ vec3 w=vec3(p.x+0.55,p.z-0.10,0.05-p.y); stone_shade(id==1150?STONE_FACE:STONE_GROUT, w, 1.0, vec3(1,0,0), vec3(0,0,1), m); return true; }`,
  box:[0,0.08,0.45, 0.5,0.08,0.45], view:{yaw:-24,pitch:10,fov:34} },
{ key:'lattice_moss', title:'Triangle lattice + preserved moss', modules:['lattice','woods'], fn:'float lattice_tri(vec2 q, vec2 a, vec2 b, vec2 c, float w)\nfloat lattice_triCell(vec2 q, vec2 a, vec2 b, vec2 c, float w)\nfloat lattice_extrude(float d2, float x, float front, float back, float ease)\nvoid  lattice_shade(vec2 q2, vec2 dir, float depth, float seed, float seam, inout Mat m)\nfloat moss_panel(vec3 l, float seed)\nvoid  moss_shade(vec3 l, float seed, inout Mat m)\nvoid  lib_latticeStrip(...)   (library/lib_adapt.glsl)',
  frame:'lattice: any 2D plane + depth coordinate; moss: l.x = height above the moss mat, l.yz in the panel plane', ids:'wood: lattice_shade from your own id (or W_TEAK_LATTICE); moss: moss_shade (300/301 follow the SFO layout)',
  params:'w member width (room 0.075), front/back planes, ease radius; moss seed',
  map:`LIBGAL_LATTICE`, mat:`LIBGAL_LATTICE_MAT`, adapters:['lib_latticeStrip'], box:[0,0.0,0.52, 0.62,0.06,0.5], view:{yaw:-22,pitch:8,fov:34} },
{ key:'slats', title:'Oak slat cladding on felt (arch_slats)', modules:['arch','woods'], fn:'float arch_slats(float s, float w, float z, float s0, float s1, float z0, float z1, float jointZ, out float cell)',
  frame:'s along the face, w = distance out of the face (slat fronts at w = 0), z up', ids:'WOODS_SLAT_ID(int(cell)) for per-slat tone (ARCH_SLAT 100 is room-bound), 402 felt',
  params:'[s0,s1] x [z0,z1] extent, jointZ height of the staggered 2 mm joint; cell = slat index',
  map:`float cell; float d=arch_slats(q.x+0.6, 0.06-q.y, q.z, 0.0, 1.2, 0.0, 1.0, 0.62, cell); addObj(res,d,float(WOODS_SLAT_ID(int(cell))));
  addObj(res, sdBox(q-vec3(0,0.09,0.5),vec3(0.6,0.01,0.5)), float(W_FELT_BACK));`, box:[0,0.06,0.5, 0.6,0.05,0.5], view:{yaw:-30,pitch:8,fov:34} },
{ key:'bench', title:'Round-ended bench (arch_bench2)', modules:['arch','woods'], fn:'float arch_bench2(vec2 q, float depth, float u0, float u1)',
  frame:'plan: u along the wall, v out from it (0..depth); quarter-round end at u0', ids:'410 kick, 405 oak body, 409 black top', params:'depth, u0, u1',
  map:`vec2 b=vec2(q.x+0.7, 0.2-q.y); float b2=arch_bench2(b,0.45,0.0,1.4);
  addObj(res, opExtrude(b2+0.05, q.z-0.035, 0.035), float(W_BASE_BLACK));
  addObj(res, opExtrude(b2+0.015, q.z-0.245, 0.175), float(W_OAK_CABINET));
  addObj(res, opExtrude(b2+0.004, q.z-0.425, 0.011)-0.004, float(W_BENCH_TOP));`, box:[0,0,0.22, 0.75,0.28,0.23], view:{yaw:-32,pitch:26} },
{ key:'tubchair', title:'Lounge tub armchair', modules:['backdrop'], fn:'float backdrop_tubChair(vec3 q, out float mat)',
  frame:'origin on the floor, opens toward +y', ids:'810 sage fabric, 807 black base', params:'none',
  map:`float m; float d=backdrop_tubChair(vec3(-q.x,-q.y,q.z),m); addObj(res,d,m);`, box:[0,0,0.42, 0.45,0.45,0.44], view:{yaw:-30,pitch:16} },
{ key:'people', title:'Anonymous mannequins (standing / seated)', modules:['backdrop'], fn:'float backdrop_person(vec3 q, float pose, float sc, float hs, out float mat)',
  frame:'origin on the floor, faces +y', ids:'818 skin, 819/820 clothing (colour from position hash), 821 hair, 822 bag',
  params:'pose 0 standing .. 1 seated, sc scale, hs hash (hair / backpack)',
  map:`float m; float d=backdrop_person(vec3(-(q.x+0.35),-q.y,q.z),0.0,1.0,0.8,m); addObj(res,d,m);
  d=backdrop_person(vec3(-(q.x-0.40),-q.y,q.z),1.0,1.0,0.4,m); addObj(res,d,m);
  addObj(res, sdBox(q-vec3(0.40,0.05,0.25),vec3(0.24,0.24,0.25)), 1100.0);`, box:[0,0,0.85, 0.75,0.3,0.86], view:{yaw:-25,pitch:8} },
{ key:'suitcase', title:'Roller suitcase', modules:['backdrop'], fn:'float backdrop_suitcase(vec3 q, out float mat)',
  frame:'origin on the floor', ids:'822 bag, 807 handle', params:'none',
  map:`float m; float d=backdrop_suitcase(q,m); addObj(res,d,m);`, box:[0,0,0.45, 0.21,0.13,0.46], view:{yaw:-35,pitch:14} },
{ key:'chandelier', title:'Crystal chandelier', modules:['backdrop'], fn:'float backdrop_chandelier(vec3 q, float r, out float mat)',
  frame:'centre of the crystal ball; the rod runs up to +2 m', ids:'813 crystal (emissive), 807 rod', params:'r radius',
  map:`float m; float d=backdrop_chandelier(q-vec3(0,0,0.75),0.32,m); addObj(res,d,m);`, box:[0,0,0.75, 0.34,0.34,0.36], view:{yaw:-20,pitch:4} },
];

// Material boards: one render per module, a row of swatches (panel + ball), or flat tiles for floor ids.
export const MATERIALS = [
 { key:'mat_core', title:'Core palette (core/materials.glsl)', modules:[], ids:[[1,'drywall'],[2,'metal black'],[3,'chrome'],[4,'glass'],[5,'frosted glass'],[8,'stone flat'],[9,'oak'],[10,'walnut'],[11,'teak'],[12,'felt black'],[13,'quartz'],[14,'ceramic'],[15,'plastic white'],[16,'plastic black'],[17,'leather black'],[18,'moss'],[19,'leaf'],[20,'acoustic'],[22,'paper'],[23,'rubber black']] },
 { key:'mat_woods', title:'Woods, floors, textiles (woods)', modules:['woods'], ids:[[401,'W_OAK_SLAT'],[422,'WOODS_SLAT_ID(2)'],[431,'WOODS_SLAT_ID(11)'],[402,'W_FELT_BACK'],[403,'W_TEAK_LATTICE'],[464,'WOODS_TEAK_ID(4)'],[404,'W_WALNUT_DESK'],[405,'W_OAK_CABINET'],[408,'W_EDGE_STRIP'],[409,'W_BENCH_TOP'],[410,'W_BASE_BLACK'],[406,'W_LVP_FLOOR','flat'],[407,'W_CARPET_GREY','flat']] },
 { key:'mat_objects', title:'Chair, furniture, fixtures', modules:['chair','furniture','fixtures'], ids:[[501,'CHAIR_HIDE'],[502,'CHAIR_ALU'],[503,'CHAIR_PLASTIC'],[504,'CHAIR_CHROME'],[600,'FUR_QUARTZ'],[601,'FUR_METAL_K'],[605,'FUR_STEEL'],[607,'FUR_SOLID_W'],[650,'FX_FRAME'],[651,'FX_MAT'],[654,'FX_PLATE'],[661,'FX_METAL_W'],[664,'FX_REFLECTOR']] },
 { key:'mat_arch_lounge', title:'Architecture + lounge (arch, backdrop)', modules:['arch','backdrop'], ids:[[101,'ARCH_DRYWALL'],[104,'ARCH_ALU_BLACK'],[105,'ARCH_GLASS'],[807,'BD_BLACK'],[808,'BD_OAK'],[809,'BD_WALNUT'],[810,'BD_SAGE'],[817,'BD_QUARTZ'],[813,'BD_CRYSTAL'],[102,'ARCH_TILE','flat'],[800,'BD_FLOOR','flat']] },
];
