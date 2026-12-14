"""Verify all timing states, lens margins and the per-frame IDs used to occlude the typography."""
from pathlib import Path
import sys,struct,json,hashlib,os
from PIL import Image
sys.path.insert(0,'src')
from film import *
from finish import precheck,conform_tree
B=HOME/'build';layout='--layout' in sys.argv;light='--light' in sys.argv
if '--board' in sys.argv:
    precheck(B/'feature-proof',48)
    for i,k in enumerate(json.loads((B/'feature-proof/takes.json').read_text())):
        assert (B/'feature-proof/negatives'/frame_name(i+1)).resolve()==(B/'feature'/frame_name(k['pick'])).resolve()
    print('All 48 print proofs OK.');sys.exit(0)
source=B/('layout.json' if layout else 'feature-plates.json')
data=json.loads(source.read_text())
assert data['scoring']==['66.0','片中综合分','即时名次']
poses=json.loads((B/'profile-poses.json').read_text())
states=data['checks'];n=len(states)
assert n==N and len(poses)==sum(p.length for p in PORTRAITS)
allseen={p.name:0 for p in PORTRAITS};sustain=allseen.copy();near=1.;worst='';hold=0
travel=[outtime(u) for u in PASS];discrepancies=[]
for i,(row,f) in enumerate(zip(states,FRAMES),1):
    assert row['frame']==i and abs(row['t']-(i-1)/24)<1e-6
    t=row['t']
    if row['tower']>.5:
        expected=on_track_position(f.t)
        announced=int(row['rank'][1:])
        assert announced==expected,(i,expected,announced)
        if expected!=announced:
            dt=min(abs(t-w) for w in travel)
            discrepancies.append((i,round(dt,5),expected,announced))
            assert dt<.16 and abs(expected-announced)==1,(i,t,dt,expected,announced)
    p=f.portrait
    if not p:
        assert not row['profile'] and not row['rects']
        continue
    assert row['profile']=='car'+str(p.car) and row['tower']==0
    info=poses[str(i)];assert p.name==info['name']
    allseen[p.name]+=1
    if .46<=t-p.start<p.end-p.start-.23:
        sustain[p.name]+=1
        assert row['opacity']>.999
        for k,rc in row['rects'].items():
            a,b,c,d=rc;assert a>=.015 and b>.04 and c<=.992 and d<.92,(i,k,rc)
            if k in ('marque','series','statement','model'):
                left,top,right,bot=info['box']
                # CSS box includes italic side-bearings, verify at least the letter area is clear.
                gap=left-c if info['side']==1 else a-right
                if gap<near:near=gap;worst=(i,p.name,k)
                assert gap>-.04,(i,p.name,k,gap)
assert all(allseen[p.name]==p.length and sustain[p.name]>=77 for p in PORTRAITS)
out=dict(frames=n,states=data['states'],scoring=data['scoring'],portraits=allseen,full_contrast=sustain,min_box_clearance=near,nearest=worst,rank_transitions=discrepancies)
print('LAYOUT',n,near,worst,allseen,len(discrepancies),flush=True)
if not (layout or light):
    precheck(conform_tree(),N)
    areas=[];edges=[];last=None
    for k,s in poses.items():
        i=int(k);file=B/'feature-mattes'/('plate_'+frame_name(i))
        with Image.open(file) as m:
            assert m.mode=='L' and m.size==(3840,1728)
            bounds=m.getbbox();assert bounds
            box=[x/d for x,d in zip(bounds,[3840,1728]*2)]
            delta=max(abs(a-b) for a,b in zip(box,s['box']));edges.append(delta)
            assert delta<.071,(i,box,s['box'])
            mass=1.-m.histogram()[0]/3840/1728;areas.append(mass)
            assert .048<mass<.42,(i,mass)
            if last and last[0]==s['name']:
                assert abs(last[1]-mass)<.018,(i,last[1],mass)
            last=(s['name'],mass)
            if i%75==0:print('mask',i,flush=True)
    out.update(matte_count=len(areas),max_matte_edge_error=max(edges),target_area=[min(areas),max(areas)])
    (B/'graphics-check.json').write_text(json.dumps(out,indent=2,ensure_ascii=False))
print('PASS')
