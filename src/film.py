"""Release edit. The rate ramps into and out of thirteen tracking portraits.
Frames here are zero-based. The base camera negative remains unchanged.
"""
from dataclasses import dataclass
from math import pi,cos,sin,ceil
from race import corner_exposures
import cut
from cut import HOME,CARS,PASS,H,FPS,PROFILES,BPM,frame_name
from bisect import bisect_right
# The second unit covers three shots of the same overtake. Keep both ends
# of the cut and the exact moment the front wings align on the downbeat.
# Express the edit in zero-based presentation frames. The physical clock
# is one quadratic across all three shots, no hold or step near the pass.
CHASE,LEVEL,CLEAR=2709,2857,2905
PULL,EVEN,AWAY=1122.,1224.,1254.
ACCEL=((AWAY-EVEN)/(CLEAR-LEVEL)-(EVEN-PULL)/(LEVEL-CHASE))/(CLEAR-CHASE)
def race_clock(k):
    return EVEN+(k-LEVEL)*((EVEN-PULL)/(LEVEL-CHASE)+ACCEL*(k-CHASE))
def race_frame(src):
    if src==EVEN:return float(LEVEL)
    v=(EVEN-PULL)/(LEVEL-CHASE)+ACCEL*(LEVEL-CHASE)
    return LEVEL+2.*(src-EVEN)/(v+(v*v+4.*ACCEL*(src-EVEN))**.5)
def is_chase(n):
    """Return True for a one-based frame from the new two-car camera unit."""
    return CHASE<n<=CLEAR
# Editorial pickups are indexed in one-based show frames like the final PNGs.
# Source negatives and the original edition remain independent of this pass.
PICKUP_RANGES=((215,217),(422,487),(704,731),(1182,1196),
               (1520,1579),(1832,1891),(2276,2293))
PICKUPS=frozenset(i for a,b in PICKUP_RANGES for i in range(a,b+1))
def is_pickup(i):
    return i in RETAKES
@dataclass(frozen=True)
class Portrait:
    car:int
    base:int
    first:int
    length:int
    @property
    def start(self):return self.first/FPS
    @property
    def end(self):return (self.first+self.length)/FPS
    @property
    def name(self):return CARS[self.car]['name']
    @property
    def start_original(self):return cut.FRAMES[self.base].t
    @property
    def end_original(self):return self.start_original+.25
    def offset(self,j):
        # Exact integration of a raised-cosine shutter-speed ramp for 6 event frames.
        # Up to 1/36 real-time. No duplicated pose. Physical time never reverses.
        from math import sin
        L=self.length;wing=10.;rate=1/36
        fast=(6.-L*rate)/wing
        def travel(x):
            if x<0:return (rate+fast)*x
            if x>wing:return x*rate+fast*wing/2
            return rate*x+.5*fast*(x+wing/pi*sin(pi*x/wing))
        return travel(j) if j<=L*.5 else 6.-travel(L-j)
    def inverse(self,k):
        lo=0.;hi=float(self.length)
        for j in range(36):
            mid=(lo+hi)*.5
            if self.offset(mid)<k:lo=mid
            else:hi=mid
        return (lo+hi)*.5
@dataclass(frozen=True)
class Frame:
    src:float             # initial 60 s physical time in frames
    base:float            # 80 s base timeline in frames
    portrait:object=None
    @property
    def t(self):return self.src/FPS
    @property
    def normal(self):return self.portrait is None
    @property
    def car(self):return None if self.normal else self.portrait.car
    @property
    def kind(self):
        if self.portrait:return 'portrait'
        kind=cut.FRAMES[int(self.base)].kind
        return '' if kind=='duel' else kind
    @property
    def exposure(self):
        """Position of this exposure in the 80 s negative, before adding portraits."""
        if self.normal and 0<=self.base<cut.N and self.src!=cut.FRAMES[int(self.base)].src:
            return cut.to_out(self.src)
        return self.base
# The car being introduced is still ahead of the white #63 when its camera cuts in.
SLOTS=[(11,487),(10,517),(9,551),(12,577),(8,637),(7,745),(6,858),(5,948),(4,1014),(3,1080),(2,1224),(1,1404),(0,1532)]
FRAMES=[]
PORTRAITS=[]
cursor=0
for i,k in SLOTS:
    while cursor<k:
        FRAMES.append(Frame(cut.FRAMES[cursor].src,cursor));cursor+=1
    p=Portrait(i,k,len(FRAMES),97 if i==H else 96)
    assert all(cut.FRAMES[k+n].src==cut.FRAMES[k].src+n and cut.FRAMES[k+n].rate==1 for n in range(6))
    PORTRAITS.append(p)
    for j in range(p.length):
        off=p.offset(j)
        FRAMES.append(Frame(cut.FRAMES[k].src+off,k+off,p))
    cursor+=6
for k in range(cursor,cut.N):FRAMES.append(Frame(cut.FRAMES[k].src,k))
for i,src in ((CHASE,PULL),(LEVEL,EVEN),(CLEAR,AWAY)):
    assert FRAMES[i].src==src and abs(race_clock(i)-src)<1e-9
for i in range(CHASE,CLEAR):
    assert FRAMES[i].normal
    FRAMES[i]=Frame(race_clock(i),FRAMES[i].base)
N=len(FRAMES);DURATION=N/FPS
# Ease the shutter-rate changes that take place in the middle of a shot.
# Integrating a raised cosine preserves the position and velocity at BOTH
# endpoints. No cut, scoreboard change, accent or side-by-side frame moves.
@dataclass(frozen=True)
class RateChange:
    pivot:int
    width:int
    before:float
    after:float
    src:float
    @property
    def a(self):return self.pivot-self.width
    @property
    def b(self):return self.pivot+self.width
    def exposure(self,n):
        # n is a zero-based presentation frame.
        d=n-self.a;u=d/(2*self.width)
        area=self.width*(u-sin(pi*u)/pi)
        return self.src+self.before*(d-self.width)+(self.after-self.before)*area
    def inverse(self,s):
        a,b=self.a,self.b
        for _ in range(46):
            m=.5*(a+b)
            if self.exposure(m)<s:a=m
            else:b=m
        return .5*(a+b)
RAMPS=[]
for n,w in [(1101,5),(1182,9),(1305,9),(1351,9),(1541,3),(2014,10),(2110,11),
            (2294,6),(2502,8),(2542,10)]:
    k=n-1
    x=FRAMES[k].src
    arc=RateChange(k,w,x-FRAMES[k-1].src,FRAMES[k+1].src-x,x)
    assert abs(arc.exposure(arc.a)-FRAMES[arc.a].src)<1.e-8
    assert abs(arc.exposure(arc.b)-FRAMES[arc.b].src)<1.e-8
    assert all(not FRAMES[arc.a].src<p*FPS<FRAMES[arc.b].src for p in PASS)
    RAMPS.append(arc)
    for j in range(arc.a+1,arc.b):
        assert FRAMES[j].normal
        FRAMES[j]=Frame(arc.exposure(j),FRAMES[j].base)
# The GLM head averages lens marks over seven frames in each direction.
RAMP_FRAMES=frozenset(i+1 for r in RAMPS for i in range(r.a,r.b+1)) | frozenset(range(1531,1552))
def steering_update():
    take=set()
    lenses={0:((2710,2751),(2752,2787),(2788,2905)),4:((1832,1891),),6:((1520,1579),)}
    for i,marks in corner_exposures().items():
        changed={n for n,f in enumerate(FRAMES,1) if int(f.src) in marks or ceil(f.src) in marks}
        take.update(changed)
        for lo,hi in lenses.get(i,()):
            for n in changed:
                if lo<=n<=hi:take.update(range(max(lo,n-8),min(hi,n+8)+1))
    return frozenset(j+d for j in take for d in (-1,0,1))
TURN_FRAMES=steering_update()
RETAKES=PICKUPS | RAMP_FRAMES | {n for n in TURN_FRAMES if FRAMES[n-1].normal} | frozenset(range(CHASE+1,CLEAR+1))
assert all(FRAMES[n-1].normal for n in RETAKES)
assert N==3091 and abs(DURATION-66*4*60/BPM)<1/FPS
assert sorted(p.car for p in PORTRAITS)==list(range(13))
assert all(a.src<=b.src for a,b in zip(FRAMES,FRAMES[1:]))
for p in PORTRAITS:
    assert all(abs(p.offset(k+1)-p.offset(k)-1/36)<1e-7 for k in range(10,p.length-10))
    assert p.car==H or p.end_original<PASS[p.car]
def project(k): # input is a possibly fractional frame index on the 80s timeline
    extra=0
    for p in PORTRAITS:
        if k<p.base:break
        if k<p.base+6:return p.first+p.inverse(k-p.base)
        extra+=p.length-6
    return k+extra
def outtime(t):
    if PULL<=t*FPS<=AWAY:return race_frame(t*FPS)/FPS
    for r in RAMPS:
        if FRAMES[r.a].src<t*FPS<FRAMES[r.b].src:
            return r.inverse(t*FPS)/FPS
    return project(cut.to_out(t*FPS))/FPS
def source_time(t):
    i=max(0,min(N-1,int(t*FPS+.00001)))
    return FRAMES[i].t
def on_track_position(t):
    # Side-by-side counts as the old place. Award the pass on the first
    # frame that actually puts the white car ahead of its rival.
    return 13-sum(t>p for p in PASS)
POSITION_CHANGES=[next(n for n,f in enumerate(FRAMES,1) if f.t>p)
                  for p in reversed(PASS)]
CUES=[(p.car,p.start,p.end) for p in PORTRAITS]
CUTS=[]
for k,fr in enumerate(FRAMES):
    if fr.portrait:
        if k==fr.portrait.first:CUTS.append((k,fr.portrait.name+' • 1/36'))
    elif int(fr.base) in dict(cut.CUTS) or (k and FRAMES[k-1].portrait):
        name=cut.CUTS[bisect_right([a for a,_ in cut.CUTS],fr.base)-1][1]
        CUTS.append((k,name))
# Hold on the dark gantry for six frames. Give the two sidepod inserts
# a clean exit into a two-car shot before either car can change position.
RETRIM={421:427,1540:1519,2293:2275,1363:1347,2565:2529}
CUTS=[(RETRIM.get(k,k),title) for k,title in CUTS]
# Trackside edition. Only the shooting positions and two edit points change.
NEW_CAMERAS={224:'Brake • Grid',326:'Diffuser • 63',945:'West terrace',1348:'Air • Switchback',
             2240:'Brake • Load',2324:'East terrace',2530:'Air • Pursuit'}
CUTS=[(k,NEW_CAMERAS.get(k+1,title)) for k,title in CUTS]
assert all(FRAMES[i-1].normal for i in PICKUPS)
assert all(a<b for (a,_),(b,_) in zip(CUTS,CUTS[1:]))
TITLES=[(k/FPS,title) for k,title in CUTS]
def link_main(root=HOME/'build'/'feature',base=HOME/'build'/'directors'):
    root.mkdir(exist_ok=True,parents=True)
    for i,fr in enumerate(FRAMES,1):
        if fr.normal:
            stock=base/frame_name(int(fr.base)+1)
            a=base.parent/'final-lap'/frame_name(i) if is_pickup(i) else stock
            b=root/frame_name(i)
            if is_pickup(i) and b.is_symlink() and b.resolve()==stock.resolve():
                tmp=b.with_suffix('.next')
                tmp.symlink_to(a)
                tmp.replace(b)
            if not b.is_symlink() and not b.exists():b.symlink_to(a)
            assert b.resolve()==a.resolve()
if __name__=='__main__':
    link_main()
    print(DURATION,N,len(CUTS))
    for p in PORTRAITS:print(p.name,p.first+1,round(p.start,3),round(p.end,3),'source',round(p.start_original,3),'pass',round(outtime(PASS[p.car]),3) if p.car!=H else '—')
    print('grid',outtime(6),'launch',outtime(10),'lead',outtime(51),'finish',outtime(55))
    print('shortest shot',min(b-a for (a,_),(b,_) in zip(CUTS,CUTS[1:])))
