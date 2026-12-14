"""80 s / 41 bars at 123 BPM. All indices in this mapping are zero based.
The same timeline drives the additional native close-ups, in-film notes, sync,
scoring, player and elapsed time. Source frames stay untouched.
"""
from dataclasses import dataclass
from bisect import bisect_right
from pathlib import Path
from math import floor
import json
from race import CARS,PASS,FPS,H,rank
from camera import TITLES
HOME=Path(__file__).resolve().parents[1]
PROFILES=json.loads((HOME/'assets/profiles.json').read_text())
assert set(PROFILES)=={c['name'] for c in CARS}
BPM=123
N=1920
DURATION=N/FPS
# Insert detail shots at the grid, then dilate seven short sections by capturing
# the same physical motion with a higher effective shutter rate (48/72/96 fps).
INSERT=[(60,34,'trumpets'),(108,45,'cockpit'),(144,58,'gold'),(144,44,'sill')]
SLOW=[(468,495,3,'inside'),(528,551,2,'switch'),(606,621,3,'lime'),(824,848,4,'sparks'),(888,906,3,'pink'),(1024,1044,2,'blue'),(1201,1233,3,'duel')]
DETAILS={'trumpets','cockpit','gold','sill','lime','pink'}
LABEL={'trumpets':'八个进气喇叭口','cockpit':'空座舱','gold':'金色前轮','sill':'薄荷绿侧箱','lime':'贴地跟拍','pink':'红色侧箱','inside':'内线突围','switch':'连续变向','sparks':'底板火花','blue':'并肩出弯','duel':'轮对轮'}
def to_out(x):
    return x+sum(n for a,n,key in INSERT if a<=x)+sum((m-1)*min(max(x-a,0.),b-a) for a,b,m,key in SLOW)
def outtime(t):return to_out(t*FPS)/FPS
# A freeze here affects only the stationary chassis at rest. The macro camera
# continues to travel and pull focus independently with the 24 fps shutter.
@dataclass(frozen=True)
class Exposure:
    src:float
    kind:str
    u:float
    rate:int
    @property
    def t(self):return self.src/FPS
    @property
    def base(self):return round(self.src)+1 if self.kind=='' else 0
FRAMES=[]
for k in range(1440):
    for at,count,key in INSERT:
        if k==at:
            for j in range(count):FRAMES.append(Exposure(k if key=='sill' else k-1.,key,j/max(1,count-1),0))
    assert len(FRAMES)==to_out(k)
    spec=next(((a,b,m,kind) for a,b,m,kind in SLOW if a<=k<b),None)
    if spec:
        a,b,m,kind=spec
        for j in range(m):FRAMES.append(Exposure(k+j/m,kind,((k-a)*m+j)/((b-a)*m-1),m))
    else:FRAMES.append(Exposure(k,'',0.,1))
assert len(FRAMES)==N and abs(DURATION*BPM/60-164)<1e-6
CUTS=[(round(outtime(t)*24),title) for t,title in TITLES]
for k,fr in enumerate(FRAMES):
    if fr.kind in DETAILS and fr.u==0.:
        if all(a!=k for a,_ in CUTS):CUTS.append((k,LABEL[fr.kind]))
        else:CUTS=[(a,LABEL[fr.kind] if a==k else n) for a,n in CUTS]
    if k and FRAMES[k-1].kind in DETAILS and not fr.kind and all(a!=k for a,_ in CUTS):
        name=TITLES[bisect_right([t for t,title in TITLES],fr.t)-1][1]
        CUTS.append((k,name))
CUTS.sort()
# Coverage windows, including the actual overtake for each of the nine active rivals.
CUES=[(11,.35,3.77),(10,3.98,7.65),(9,7.89,11.55),(12,11.82,15.79)]
for i,a,b in [(8,19,21.20),(7,21.29,23.47),(6,25.21,27.43),(5,27.54,30.19),(4,30.30,32.96),(3,33.23,35.25),(2,36.13,38.94),(1,41.97,44.43),(0,44.65,48.42)]:
    CUES.append((i,outtime(a),outtime(b)))
assert sorted(i for i,*_ in CUES)==list(range(13))
assert all(a+2.6<b<=80 and (j==0 or CUES[j-1][2]<=a) for j,(i,a,b) in enumerate(CUES))
def source_time(t):
    return FRAMES[max(0,min(N-1,int(t*FPS+.0001)))].t
def frame_name(n):return f'{n:04d}.png'
def add_links(root,src):
    root=Path(root);root.mkdir(exist_ok=True,parents=True)
    for k,f in enumerate(FRAMES,1):
        if not f.base:continue
        a=(Path(src)/frame_name(f.base)).resolve()
        b=root/frame_name(k)
        if not b.exists() and not b.is_symlink():b.symlink_to(a)
        elif b.resolve()!=a:raise RuntimeError('Unexpected file '+str(b))
if __name__=='__main__':
    for i,a,b in CUES:
        print(CARS[i]['name'],round(a,2),round(b,2),'duration',round(b-a,2))
    print('starts',outtime(10),'P1',outtime(51),'finish',outtime(55),'new',sum(not f.base for f in FRAMES),'shots',len(CUTS))
    print(CUTS)
    for new,old in [('directors','negatives'),('roughcut','workprint')]:add_links(HOME/'build'/new,HOME/'build'/old)
