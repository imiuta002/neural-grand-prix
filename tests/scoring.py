"""Keep film scores and published data distinct. Verify the visible 66.0 in each master and its HTML."""
from pathlib import Path
import argparse,sys,csv,json,subprocess as sp
from PIL import Image
import numpy as np
sys.path.insert(0,'src')
from finish import OUT,BUILD,HERE,PLATES,FF,MOVIES
from race import CARS,H
from film import POSITION_CHANGES,FRAMES,N,PORTRAITS,frame_name
from feature_board import PICKS
parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=OUT)
parser.add_argument('--complete',action='store_true');parser.add_argument('--movies',action='store_true')
args=parser.parse_args()
dest=args.out
rows=list(csv.reader((dest/'能力数据.csv').open(encoding='utf-8-sig')))
assert len(rows)==14 and all(len(row)==24 for row in rows)
assert rows[0][5]=='片中综合分' and '原值' in rows[0][22]
assert rows[1][1]=='GPT-6.3 Astra' and rows[1][5]=='66.0' and rows[1][7:9]==['13','1']
assert rows[1][21:]==['剧情设定','64.0','2']
assert rows[2][1]=='Claude Fable 5.2' and rows[2][5]=='64.8' and rows[2][-1]=='1'
assert CARS==json.loads((HERE/'assets/grid.json').read_text())
board=json.loads((HERE/'assets/board-check.json').read_text())
assert len(board['rows'])==10 and board['recorded']=='2026-12-12'
assert [r['aa'] for r in board['rows']]==sorted((c['aa_score']for c in CARS if c['aa_score'] is not None),reverse=True)
for data in board['rows']:
    car=next(c for c in CARS if c['number']==data['car'])
    entry=next(r for r in rows[1:]if r[4]=='#'+data['car'])
    assert car['aa_score']==float(entry[22])==data['aa']
    assert entry[6]==board['recorded'] and entry[11:13]==[board['source'],board['decimals']]
assert [(c['name'],c['aa_score'],c['score']) for c in CARS if c['score']!=c['aa_score']]==[('GPT-6.3',64.,66.)]
assert sorted(int(x[7]) for x in rows[1:])==list(range(1,14))
assert sorted(int(x[8]) for x in rows[1:])==list(range(1,14))
for j,row in enumerate(rows[1:],1):
    c=CARS[int(row[7])-1]
    assert c['model']==row[1] and row[5]==str(c['score'] or '') and row[22]==str(c['aa_score'] or '')
    if c['name']=='GPT-6.3':assert not row[9]
    else:
        stamp=float(row[9])
        assert int(stamp*24)+1==POSITION_CHANGES[13-int(row[7])-1]
    if j<=10:assert int(row[0])==j
    else:assert row[0]==row[5]==row[22]==row[23]==''
    assert row[17].startswith('https://')
    p=next(p for p in PORTRAITS if p.car==int(row[7])-1)
    assert abs(float(row[19])-p.start)<.0006 and abs(float(row[20])-p.end)<.0006
tmpl=(HERE/'broadcastfinal/index.html').read_text()
assert '<span class="rating">66.0</span>' in tmpl and '片中综合分' in tmpl
assert '<span class="rating">64.0</span>' not in tmpl
for fn in ['有声分镜.html']+(['分站回看.html'] if args.movies else []):
    s=(dest/fn).read_text()
    assert '片中综合分' in s and '66.0' in s and '"score":66.0,"aa_score":64.0' in s
report={'number':63,'story_score':66.0,'story_rank':1,'aa_original':64.0,'aa_selected_rank':2,'grid':13,'finish':1,'rows':13}
def rating(path):
    with Image.open(path) as im:return np.asarray(im.crop((626,142,770,232)).convert('RGB'),dtype=np.float32)
if (BUILD/'stills48/0455.png').exists():
    baseline=rating(BUILD/'stills48/0455.png')
else:baseline=rating(PLATES/'0455.png')
def error(p):return round(float(np.mean(abs(rating(p)-baseline))),4)
proofs=[i for i in PICKS if 421<i<2948 and FRAMES[i-1].normal]
if (BUILD/'stills48/0455.png').exists():
    delta={k:error(BUILD/'stills48'/frame_name(k)) for k in proofs}
    assert max(delta.values())<2.0,delta
    report['stills']=delta
print('Story table and source OK.',len(proofs),'tower positions')
if args.complete or args.movies:
    states=json.loads((BUILD/'feature-plates.json').read_text())
    assert len(states['checks'])==N and states['scoring'][0]=='66.0'
    done={};count=0
    for row in states['checks']:
        if row['tower']<1:continue
        k=row['frame'];p=PLATES/frame_name(k);inode=p.stat().st_ino
        if inode not in done:done[inode]=error(p)
        assert done[inode]<2.,(k,done[inode])
        count+=1
    assert count>1000
    report.update(at_full_opacity=count,distinct_graphics=len(done),max_delta=max(done.values()))
    print('Verified',count,'fully visible ratings',len(done),'distinct states')
if args.movies:
    for mode in ['hd','4k']:
        w,h=(72,45) if mode=='hd' else (144,90)
        ref=np.asarray(Image.fromarray(baseline.astype('uint8')).resize((w,h)),dtype=np.float32)
        delta={}
        for k in proofs:
            opts='crop=%d:%d:%d:%d:exact=1,format=rgb24'%(w,h,626*w//144,142*h//90)
            a=sp.check_output([FF,'-nostdin','-v','error','-threads','4','-ss',f'{(k-1)/24:.7f}','-i',str(dest/MOVIES[mode]),'-an','-vf',opts,'-frames:v','1','-f','rawvideo','-'])
            frame=np.frombuffer(a,dtype=np.uint8).reshape((h,w,3))
            delta[k]=round(float(abs(frame-ref).mean()),3)
        assert max(delta.values())<17,delta
        print(mode,len(delta),'rating samples, maximum RGB difference',max(delta.values()))
        report[mode]=delta
    (BUILD/'quality/scoring.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
