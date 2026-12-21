# Feature tracks for the S13 joint refit. Image coords are in the 1200 px refs (photos) and 675x1200 video stills.
# coords: python expressions in the plan params (+ per-track unknowns, any name not in PARAMS becomes a free unknown).
PART='(pa + pb*(X-4) + pc*(X-4)**2)'   # partition room face y(x)
def part(xexpr): return PART.replace('X',f'({xexpr})')
F=[]
def T(name,x,y,z,**obs): F.append(dict(name=name,xyz=[str(x),str(y),str(z)],obs=obs))
# --- prints (outer frame corners; frame face 35 mm off the stone) ---
for P,views in {
 'PA':dict(IMG_4965=dict(TL=(655,367.5),TR=(790,361),BL=(657.5,493.5),BR=(789,492.5)),
           IMG_4969=dict(TR=(177.5,175),BR=(178.5,491))),
 'PB':dict(IMG_4964=dict(TL=(54,559),TR=(191.5,569),BL=(48,700),BR=(186.5,695)),
           IMG_4965=dict(TL=(939,353.5),TR=(1098.5,350),BL=(940.5,492.5),BR=(1098,491)),
           IMG_4969=dict(TL=(495,196),TR=(771,212.5),BL=(491,484),BR=(755,485))),
 'PC':dict(IMG_4964=dict(TL=(294,576.5),TR=(388,583.5),BL=(291,691),BR=(385,689)),
           IMG_4969=dict(TL=(1002.5,225),BL=(985,482.5))),
}.items():
    for c in ('TL','TR','BL','BR'):
        o={v:d[c] for v,d in views.items() if c in d}
        T(f'{P}_{c}', f'x{P}L'+('+pw' if c[1]=='R' else ''), 'yD-0.035', f'z{P}T'+('-ph' if c[0]=='B' else ''), **o)
# --- outlet plates (on stone, y = yD) ---
T('OA_dup','xOAd','yD','zOA', IMG_4965=(730,537), IMG_4969=(37.5,587.5))
T('OA_dat','xOAt','yD','zOA', IMG_4965=(702,537))
T('OB_dat','xOBt','yD','zOB', IMG_4964=(115,738), IMG_4965=(1013,540), IMG_4969=(617.5,567.5))
T('OB_dup','xOBd','yD','zOB', IMG_4964=(145,738), IMG_4965=(1047,540), IMG_4969=(675,565))
T('OC_dat','xOCt','yD','zOC', IMG_4964=(333,725), IMG_4969=(1080,560))
T('OC_dup','xOCd','yD','zOC', IMG_4964=(355,722), IMG_4969=(1125,557.5))
# --- desks (top z 0.74 standard; front plane y = yD - dd) ---
T('D1_FL','xD1L','yD-dd',0.74, IMG_4965=(580,587.5)); T('D1_FLb','xD1L','yD-dd',0, IMG_4965=(580,725))
T('D12_F','xD12','yD-dd',0.74, IMG_4965=(886,598)); T('D12_Fb','xD12','yD-dd',0, IMG_4965=(887,751))
T('D12_B','xD12','yD-0.01',0.74, IMG_4969=(360,655))
T('D23_F','xD23','yD-dd',0.74, IMG_4964=(301,774)); T('D23_B','xD23','yD-0.01',0.74, IMG_4969=(900,631))
T('D3_FR','xD3R','yD-dd',0.74, IMG_4964=(489,757)); T('D3_FRb','xD3R','yD-dd',0, IMG_4964=(489,852))
# --- desk wall / lattice-wall stone corner ---
T('DL_top','xS','yD','zS', IMG_4965=(590,197))
T('DL_low','xS','yD','zDL', IMG_4965=(582,560))
# --- end wall (slat face x = xE) ---
T('DE_top','xE','yD','zS', IMG_4964=(571,470), v2p5=(195,393))
T('DE_a','xE','yD','zDEa', IMG_4973=(372,60))
T('EP_a',  'xE', part('xE'),'zEPa', IMG_4973=(882,60))
T('EP_top','xE', part('xE'),'zS', v2p5=(503,372))
T('OUT_E','xE','yOE','zOE', IMG_4964=(607.5,717.5), IMG_4973=(610,300), v3p0=(312.5,822.5), v2p5=(340,890))
# --- credenza top (z zCr), front x = xE - dC ---
T('CR_FL','xE-dC','yD','zCr', IMG_4964=(517.5,722.5), IMG_4973=(240,363), v2p5=(95,935), v3p0=(60,874))
T('CR_BL','xE','yD','zCr', IMG_4964=(571,720), IMG_4973=(397,321), v2p5=(180,894), v3p0=(150,832.5))
T('CR_BR','xE',part('xE'),'zCr', IMG_4973=(855,334), v2p5=(505,917.5), v3p0=(480,854))
T('CR_FR','xE-dC',part('xE-dC'),'zCr', IMG_4964=(675,734), IMG_4973=(1033,428), v2p5=(590,980), v3p0=(567.5,917.5))
# --- shelves (top front edge), depth dS from the end wall ---
T('S1_FL','xE-dS','yD','zS1', IMG_4964=(544,556), v2p5=(152,538), v3p0=(115,470))
T('S1_FR','xE-dS',part('xE-dS'),'zS1', IMG_4964=(676,551), v2p5=(496,535), v3p0=(475,465))
T('S2_FL','xE-dS','yD','zS2', IMG_4964=(543.5,616), v2p5=(148,670), v3p0=(113,605))
T('S2_FR','xE-dS',part('xE-dS'),'zS2', IMG_4964=(676,612.5), v2p5=(493,672), v3p0=(475,605))
# --- ceiling fixtures (z = zC) ---
T('DIFF','xDF','yDF','zC', IMG_4964=(155,322), IMG_4965=(1030,75))
T('SMK1','xSM1','ySM1','zC', IMG_4964=(207,295), IMG_4965=(1055,18))
T('SPKa','xSPa','ySPa','zC', IMG_4964=(494,417), v2p5=(148,100))
T('SMKb','xSMb','ySMb','zC', IMG_4964=(588,410), v2p5=(408,145), v3p0=(378,30))
T('DLb','xDLb','yDLb','zC', IMG_4964=(629,421), v2p5=(443,219), v3p0=(418,118))
# --- partition ---
T('PF_hi','xF',part('xF'),'zPFh', IMG_4974=(720,100), v6p0=(398,300))
T('PF_lo','xF',part('xF'),'zPFl', IMG_4974=(720,300), v6p0=(402,900))
T('PF_top','xF',part('xF'),'zS', v6p0=(398,110))
for i,(u,v) in enumerate([(668,935),(700,1100)]): T(f'PB64_{i}',f'xpb{i}',part(f'xpb{i}'),'zB', IMG_4964=(u,v))
for i,(u,v) in enumerate([(720,330),(600,410),(490,495),(330,627.5),(230,695),(130,775),(30,845)]): T(f'PB74_{i}',f'xpc{i}',part(f'xpc{i}'),'zB', IMG_4974=(u,v))
# --- lattice base / floor line x = 0 ---
for i,(u,v) in enumerate([(890,260),(1040,325),(1190,385)]): T(f'LB74_{i}',0,f'ylb{i}',0, IMG_4974=(u,v))
# --- storefront (y = 0) ---
T('SF_C_t','xSC',0,'zH', IMG_4963=(82,124), v7p0=(185,253)); T('SF_C_b','xSC',0,0, IMG_4963=(80,1053), v7p0=(178,915))
T('SF_M_t','xSM',0,'zH', IMG_4963=(390,116), v7p0=(410,249)); T('SF_M_b','xSM',0,0, IMG_4963=(372,1092), v7p0=(400,935))
T('SF_J_t','xSJ',0,'zH', IMG_4963=(705,108), v7p0=(635,247)); T('SF_J_b','xSJ',0,0, IMG_4963=(662,1122), v7p0=(610,957))
# --- added round 2 ---
T('EP_b','xE',part('xE'),'zEPb', v2p5=(505,700)); T('EP_c','xE',part('xE'),'zEPc', v3p0=(482,650))
T('EP_d','xE',part('xE'),'zEPd', IMG_4964=(677,500))
for i,(u,v) in enumerate([(950,800),(1017,850),(1085,900)]): T(f'PFt73_{i}',f'xpf{i}',part(f'xpf{i}'),0, IMG_4973=(u,v))
T('SF_C_t6','xSC',0,'zH', v6p0=(480,346)); T('SF_H6','xH6',0,'zH', v6p0=(600,337.5))
# --- round 3: close-ups ---
def addobs(name, view, uv):
    for t in F:
        if t['name']==name: t['obs'][view]=uv; return
    raise KeyError(name)
for n,uv in dict(PC_TL=(276,102),PC_TR=(940,68),PC_BL=(287,722),PC_BR=(920,767)).items(): addobs(n,'IMG_4971',uv)
for n,uv in dict(PC_BL=(285,98),PC_BR=(795,127),OC_dat=(535,263),OC_dup=(630,265),D23_B=(165,362)).items(): addobs(n,'IMG_4970',uv)
T('D3R_B','xD3R','yD-0.01',0.74, IMG_4970=(1010,386)); addobs('D3_FR','IMG_4970',(1195,598))
for n,uv in dict(S1_FL=(405,423),S1_FR=(877,400),S2_FL=(393,600),S2_FR=(888,602),DE_top=(478,262),EP_top=(870,185)).items(): addobs(n,'IMG_4972',uv)
for n,uv in dict(DL_top=(555,488),PA_TL=(690,770),PA_TR=(968,752)).items(): addobs(n,'IMG_4968',uv)
T('DL1','xDL1','yDL1','zC', IMG_4965=(737,57), IMG_4968=(785,128))
