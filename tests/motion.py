"""Numerical tests of ten speed ramps, the uninterrupted last pass and steering."""
import sys,json,math
from pathlib import Path
import numpy as np
sys.path.insert(0,'src')
from film import *
from race import coords,clock,leader,road
def check_arc(r):
    ks=np.arange(r.a-1,r.b+2)
    cur=np.array([FRAMES[i].src for i in ks])
    old=np.array([cut.FRAMES[int(FRAMES[i].base)].src for i in ks])
    assert all(FRAMES[i].normal for i in ks)
    assert np.allclose(cur[[0,1,-2,-1]],old[[0,1,-2,-1]],atol=1e-8,rtol=0)
    assert min(np.diff(cur))>.2499 and max(np.diff(cur))<1.0001
    assert abs(np.diff(cur,2)).max()<abs(np.diff(old,2)).max()*.27
    direction=math.copysign(1.,r.after-r.before)
    assert min(np.diff(cur,2)*direction)>-1e-7
    assert abs(np.diff(cur).sum()-np.diff(old).sum())<1e-7
    for k in ks[1:-1]:
        assert abs(outtime(FRAMES[k].t)*FPS-k)<1.e-6
    return dict(first=r.a+1,center=r.pivot+1,last=r.b+1,
                in_rate=round(r.before,6),out_rate=round(r.after,6),
                largest_step_before=round(float(abs(np.diff(old,2)).max()),7),
                largest_step_now=round(float(abs(np.diff(cur,2)).max()),7),
                peak_shift_seconds=round(float(max(abs(cur-old)))/FPS,6))
def pacing():
    data=[check_arc(r) for r in RAMPS]
    assert len(data)==10
    anchors=[592,713,837,1138,1330,1545,1707,1869,2079,2301,2519,2859]
    assert POSITION_CHANGES==anchors
    for k in range(421,N-1):
        assert FRAMES[k+1].src>FRAMES[k].src
    # Include local 11.00 s of the short version, and every sample either side.
    v=np.array([FRAMES[k].src for k in range(CHASE,CLEAR+1)])
    stride=np.diff(v);step=np.diff(stride)
    assert .6<stride.min()<stride.max()<.8 and abs(step).max()<.001
    assert np.ptp(step)<1.e-8
    local=2565+11*FPS
    race_t=FRAMES[local].t
    gap=coords(0,race_t)[0]-coords(H,race_t)[0]
    assert abs(gap-2.204)<.002
    assert FRAMES[LEVEL].src==1224.
    print('RAMPS',len(data),'max step',max(p['largest_step_now'] for p in data),
          'last pass',stride.min(),stride.max(),'gap at 11s',gap,flush=True)
    return dict(ramps=data,uninterrupted_chase=dict(first=CHASE+1,last=CLEAR,
                 minimum_rate=float(stride.min()),maximum_rate=float(stride.max()),
                 max_step=float(abs(step).max()),gap_at_local_11s=float(gap)),
                 position_changes=anchors)
def turning():
    # The vehicle clock is independent of the film-speed clock. Use a 5 ms
    # interval on each physical path from clutch take-up through the line.
    ts=np.arange(10.,55.25,.005)
    stats=[]
    for i,c in enumerate(CARS):
        pts=np.asarray([road(*coords(i,t))[:2] for t in ts])
        vel=np.gradient(pts,.005,axis=0)
        acc=np.gradient(vel,.005,axis=0)
        speed=np.linalg.norm(vel,axis=1)
        tangent=vel/np.maximum(.05,speed[:,None])
        cross=(tangent[:,1]*acc[:,0]-tangent[:,0]*acc[:,1])/9.80665
        accel=np.sum(tangent*acc,axis=1)/9.80665
        assert np.max(abs(cross))<7. and np.max(abs(accel))<3.
        assert np.all(np.diff(pts[:550,1])>=0.)
        stats.append(dict(car=c['name'],peak_kmh=round(float(speed.max()*3.6),3),
                         lateral_g=round(float(abs(cross).max()),5),
                         longitudinal_g=round(float(abs(accel).max()),5)))
    print('TRAJECTORIES',len(stats),'lateral max',max(v['lateral_g'] for v in stats),flush=True)
    return stats
if __name__=='__main__':
    output=pacing()
    output['trajectory_sampling_hz']=200
    output['cars']=turning()
    (HOME/'build/continuity.json').write_text(json.dumps(output,indent=2,ensure_ascii=False))
    print('PASS')
