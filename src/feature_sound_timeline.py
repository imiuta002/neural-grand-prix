"""Clock shared by the feature's sound design, score and verification.

Only picture follows film.FRAMES. The score has an independent 123 BPM
sample-accurate clock; all engine edits are conformed on the picture clock.
"""
from dataclasses import dataclass
from itertools import groupby
import hashlib
import json
import ast
import os

import numpy as np
import film
from sound_dsp import SR, ROOT, idx, db, rms, ease, rng, save, read

OUT=ROOT/'build'/os.environ.get('SOUND_DIR','audiofinal')
WORK=OUT/'cache'
WORK.mkdir(exist_ok=True,parents=True)
FPS=film.FPS
BPM=film.BPM
SPF=SR//FPS
N=film.N*SPF
D=N/SR
BEAT=60./BPM
BAR=4.*BEAT
BARS=66
PORTRAITS=film.PORTRAITS
outtime=film.outtime
assert SR%FPS==0 and SPF==2000 and N==6182000 and abs(D-film.DURATION)<1e-9
assert (BARS*BAR-D)**2<1./FPS**2
assert len(PORTRAITS)==len(film.CARS)==13
LAMPS=tuple(outtime(s) for s in [6.3,7.,7.7,8.4,9.1])
FLYBY=((outtime(17.7),1),(outtime(40.5),-1))
LAUNCH=outtime(10.)
LEAD=outtime(51.)
STRIPE=outtime(55.)
CARD=outtime(58.)
PASS={c['name']:outtime(c['pass_s']) for c in reversed(film.CARS) if c['pass_s'] is not None}
BEATS=np.arange(4*BARS)*BEAT
assert 0 < D-BEATS[-1] <= BEAT+1./FPS
CHASE,LEVEL,CLEAR=film.CHASE,film.LEVEL,film.CLEAR
assert (CHASE,LEVEL,CLEAR)==(2709,2857,2905)
assert LEVEL/FPS==LEAD and film.race_clock(LEVEL)==51.*FPS

@dataclass(frozen=True)
class Window:
    key:str
    first:int
    end:int
    car:int|None
    @property
    def a(self):return self.first/FPS
    @property
    def b(self):return self.end/FPS
    @property
    def d(self):return (self.end-self.first)/FPS
    @property
    def i(self):return self.first*SPF
    @property
    def j(self):return self.end*SPF
    @property
    def name(self):return film.CARS[self.car]['name'] if self.car is not None else self.key
    @property
    def original(self):return film.FRAMES[self.first].t
    @property
    def factor(self):return 1 if self.key in ('','chase') else film.cut.FRAMES[int(film.FRAMES[self.first].base)].rate
    def as_dict(self):
        return dict(kind=self.key or 'running',car=None if self.car is None else self.name,
                    first_frame=self.first,last_frame=self.end-1,from_sec=round(self.a,6),
                    to_sec=round(self.b,6),source_sec=round(self.original,6))

def windows(approved=False):
    def part(i):
        fr=film.FRAMES[i]
        if CHASE<=i<CLEAR:
            key=film.cut.FRAMES[int(fr.base)].kind if approved else 'chase'
            return key,fr.car
        return fr.kind,fr.car
    frame=0
    for (key,car),section in groupby(range(film.N),key=part):
        stop=frame+sum(1 for _ in section)
        yield Window(key,frame,stop,car)
        frame=stop
    assert frame==film.N

PARTS=tuple(windows())
MACRO={s.key:s for s in PARTS if s.key and s.key!='portrait' and s.factor==0}
SLOW={s.key:s for s in PARTS if s.key and s.key!='portrait' and s.factor>1}
CLOSE={s.name:s for s in PARTS if s.key=='portrait'}
assert len(CLOSE)==13 and len(MACRO)==4 and len(SLOW)==6
assert tuple((s.first,s.end) for s in PARTS if s.key=='chase')==((CHASE,CLEAR),)
assert all(abs(CLOSE[p.name].a-p.start)<1e-10 for p in PORTRAITS)
CUTS=tuple(zip(film.TITLES,film.TITLES[1:]+[(D,'')]))
PATH=np.asarray([x.src for x in film.FRAMES]+[60.*FPS],dtype=np.float64)*SPF
assert np.min(np.diff(PATH))>=0.

# The music was approved after stereo-linked mastering. Its side-chain input
# must remain identical to reproduce that PCM from the offline source bank.
# Generate this reference internally. The final racing audio is performed
# independently on the revised shot clock by feature_sound_chase.
REFERENCE_PARTS=tuple(windows(approved=True))
REFERENCE_SLOW={s.key:s for s in REFERENCE_PARTS if s.factor>1}
REFERENCE_PATH=PATH.copy()
REFERENCE_PATH[CHASE:CLEAR]=[film.cut.FRAMES[int(fr.base)].src*SPF
                            for fr in film.FRAMES[CHASE:CLEAR]]
for n in film.RAMP_FRAMES:
    REFERENCE_PATH[n-1]=film.cut.FRAMES[int(film.FRAMES[n-1].base)].src*SPF
def reference_time(sec):
    return film.project(film.cut.to_out(sec*FPS))/FPS
# Read the shot-side and azimuth constants without importing Blender.
def read_rigs():
    source=ROOT/'src'/'portraits.py'
    tree=ast.parse(source.read_text())
    for item in tree.body:
        if isinstance(item,ast.Assign) and isinstance(item.targets[0],ast.Name) and item.targets[0].id=='RIGS':
            rigs=ast.literal_eval(item.value)
            assert set(rigs)==set(CLOSE)
            return rigs
    raise ValueError('No portrait rigs defined')

RIGS=read_rigs()
SIDES={k:(1 if v[0]>0 else -1) for k,v in RIGS.items()}

# Prevent a stale stem cache from accidentally being used with a revised edit.
CLOCK_HASH=hashlib.sha256(PATH.tobytes()+str((BPM,SR,SPF,PARTS,
                sorted(RIGS.items()),sorted(PASS.items()))).encode()).hexdigest()


def reset(seed):
    rng.bit_generator.state=np.random.default_rng(seed).bit_generator.state


def plane():
    return np.zeros((N,2),dtype=np.float32)


def curve(points):
    """Cubic gain law in wall time; constant extension at both ends."""
    x=np.empty(N,np.float32)
    i=0
    first=None
    for sec,value in points:
        k=idx(sec)
        if first is None:
            x[:max(k,0)]=value
        else:
            assert k>i,(sec,i)
            a=max(0,i)
            b=min(k,N)
            if b>a:
                x[a:b]=prev+(value-prev)*ease(i,k,np.arange(a,b))
        prev=value
        i=k
        first=False
    x[max(i,0):]=prev
    return x


def win(a,b,head=.065,tail=.125,extend=.5):
    """A raised-cosine crossfade, with equal ramps on each side of picture cuts."""
    i=max(0,idx(a-extend*head))
    j=min(N,idx(b+extend*tail))
    t=np.arange(i,j)/SR
    p=ease(a-extend*head,a+(1.-extend)*head,t)*ease(b+extend*tail,b-(1.-extend)*tail,t)
    return slice(i,j),p.astype('float32')


def patch(x,a,b,mul,head=.065,tail=.125,extend=.5):
    s,g=win(a,b,head,tail,extend)
    x[s]*=1.+(mul-1.)*g


def gain(x,g):
    x*=np.asarray(g)[:,None]
    return x


def width(x,w):
    center=x.mean(axis=1)
    diff=(x[:,0]-x[:,1])*(.5*w)
    x[:,0]=center+diff
    x[:,1]=center-diff
    return x


def stats(tag,x):
    print(tag, 'rms',round(float(db(rms(x))),2),'peak',round(float(db(abs(x).max())),2),
        'L/R',round(float(np.mean(x[:,0]*x[:,1])/(rms(x[:,0])*rms(x[:,1])+1e-14)),3),flush=True)


def file_hash(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def cache_write(label,x):
    assert x.shape==(N,2)
    p=WORK/(label+'.wav')
    q=WORK/(label+'.tmp.wav')
    save(q,x)
    q.replace(p)
    (WORK/(label+'.clock')).write_text(CLOCK_HASH+'\n')
    stats(label,x)


def cache_read(label):
    assert (WORK/(label+'.clock')).read_text().strip()==CLOCK_HASH,'Edit changed. Regenerate from scratch.'
    x=read(WORK/(label+'.wav'))
    assert x.shape==(N,2)
    return x


def bank_check():
    root=ROOT/'assets'/'sound'
    data=json.loads((root/'sample-sources.json').read_text())
    for row in data['sources']:
        p=root/row['sample']
        assert file_hash(p)==row['sha256'],p
    print('Verified',len(data['sources']),'local single notes and hits',flush=True)
