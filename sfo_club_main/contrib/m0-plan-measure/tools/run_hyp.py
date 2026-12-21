import json, subprocess, sys, itertools
base=json.load(open('obs.json'))
base['CH']['obs']['4991']=[2190,935]; base['CH']['sig']=10
base['KD']={'x0':[-3,20,2.3],'obs':{'4989':[2083,1057],'4991':[490,890]},'zp':[2.3,0.25]}
hyps={'TV1':[960,1130],'TV2':[1590,1085]}
cols={'colA75':'4975','colB75':'4975'}
for tv,c75,c86 in itertools.product(['TV1','TV2'],['A','B'],['A','B']):
    o=json.loads(json.dumps(base))
    o['TVb']={'x0':[-8,22,2.4],'obs':{'4985':[618,1322],'4989':hyps[tv]}}
    o['COLA']={'z':0,'vline':True,'x0':[-6,10,0],'obs':{'4985':[840,1300]}}
    o['COLB']={'z':0,'vline':True,'x0':[-4,10,0],'obs':{'4985':[1130,1300]}}
    o['COL'+c75]['obs']['4975']=[178,900]
    o['COL'+c86]['obs']['4986']=[280,1150]
    json.dump(o,open('obs_h.json','w'))
    out=subprocess.run([sys.executable,'tools/bundle.py','obs_h.json'],capture_output=True,text=True).stdout
    errs=[l for l in out.splitlines() if 'err px' in l]
    import re
    tot=sum(sum(float(x)**2 for x in re.findall(r'-?\d+\.\d+',l.split('err px')[1])) for l in errs)
    print(tv,c75,c86,'sum sq err %.0f'%tot)
    if '-v' in sys.argv: print(out)
