"""Pair the two films by race time. All frame numbers in the data are one-based.

The 24p edit contains speed ramps, so conversion of display time by a fixed
factor cannot locate the same physical pose. Keep both lookup directions:
at 1/36 speed many 24p exposures map to a single real-time flight image.
"""
from bisect import bisect_left, bisect_right
from film import FRAMES,CUTS,PASS,on_track_position,POSITION_CHANGES

HZ=60
COUNT=2880
ORIGIN=8.
END=56.
FPV=range(1,COUNT+1)
def flight_time(n):
    return ORIGIN+(n-1)/HZ
def master_time(n):
    return FRAMES[n-1].t

TIMES=[fr.t for fr in FRAMES]
FIRST=bisect_left(TIMES,ORIGIN)+1
LAST=bisect_left(TIMES,END)
MAIN=range(FIRST,LAST+1)
assert FIRST==374 and LAST==2995
# Fourth and fifth lights, lights out, launch, finish. Each event belongs
# to its new state. For an overtake, abreast belongs to the earlier position.
GATES=[8+25/HZ,8+65/HZ,10,10.25,55]

# Ten passes have an exact side-by-side exposure on both grids. Keep
# it distinct from the two adjacent moments. The other two have no exact
# 24 Hz sample, so use the closest exposure still on the P13 / P12 side.
LEVELS=frozenset(p for p in PASS if p in TIMES)
assert len(LEVELS)==10

def state(t):
    return bisect_right(GATES,t),on_track_position(t),t in LEVELS

def index(frames,get):
    bins={}
    for n in frames:
        t=get(n)
        bins.setdefault(state(t),[]).append((t,n))
    for g in bins.values():
        assert all(a[0]<b[0] for a,b in zip(g,g[1:]))
    return bins

def nearest(bins,t):
    xs=bins[state(t)]
    j=bisect_left(xs,(t,0))
    return min(xs[max(0,j-1):j+1],key=lambda v:(round(abs(v[0]-t),11),v[1]))[1]

def maps():
    from feature_program import shotlist
    m=index(MAIN,master_time)
    p=index(FPV,flight_time)
    assert set(m)==set(p)
    a=[nearest(m,flight_time(n)) for n in FPV]
    b=[nearest(p,master_time(n)) for n in MAIN]
    assert all(x<=y for series in (a,b) for x,y in zip(series,series[1:]))
    for fm,ff in [(374,1),(384,26),(400,66),(422,121),(428,136),(2858,2581),(2972,2821)]:
        assert a[ff-1]==fm and b[fm-FIRST]==ff
    for target,change in zip(reversed(PASS),POSITION_CHANGES):
        f=1+round((target-ORIGIN)*HZ)
        assert a[f-1]<change<=a[f]
        assert b[change-FIRST-1]<=f<b[change-FIRST]
    diffA=[abs(master_time(a[n-1])-flight_time(n)) for n in FPV]
    diffB=[abs(flight_time(b[n-FIRST])-master_time(n)) for n in MAIN]
    assert max(diffA)<1/24 and max(diffB)<1/60
    return dict(first=FIRST,last=LAST,main=a,flight=b,
        stamp=[round((master_time(n)-ORIGIN)*1e6) for n in MAIN],
        scenes=[[k+1,name] for (k,_),name in zip(CUTS,shotlist())],
        max_ms=[round(max(d)*1000,4) for d in (diffA,diffB)])
if __name__=='__main__':
    data=maps()
    print('RACE CLOCK',len(data['main']),len(data['flight']),data['max_ms'])
    for k in [1,26,66,120,121,136,*[round((p-8)*60)+1 for p in reversed(PASS)],2582,2821,2880]:
        n=data['main'][k-1]
        print(k,n,round((master_time(n)-flight_time(k))*1000,3),on_track_position(master_time(n)))
