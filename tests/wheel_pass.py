"""Verify the filmed wheel, the score graphic and the physical pass at once.
The two delivered camera edits share this continuous 59-frame shot.
The tracker uses only the first image point and the preceding exposure.
"""
from pathlib import Path
import json,sys,subprocess as sp,os,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from finish import BUILD,OUT,FF
from vision import montage
from vision_master import NAME
import numpy as np
from scipy.signal import fftconvolve
from scipy.ndimage import gaussian_filter
START=2834
END=2892
NUM=END-START+1
NOM=2858
WIDTH,HEIGHT=1920,864
SCALE=WIDTH/720
def pictures(name):
    cut=''
    if name=='native':
        source=['-framerate','24','-start_number',str(START),'-i',str(BUILD/'uhd-iso-cam/%04d.png')]
        cut='scale=1920:864:out_range=full:flags=area,'
    elif name=='director':
        source=['-ss',str((START-2710)/24),'-i',str(OUT/'AI大奖赛·决胜弯四机位.mp4')]
        cut='crop=1920:864:1920:864,scale=1920:864:out_range=full:in_color_matrix=bt709,'
    else:
        source=['-ss',str((START-2566)/24),'-i',str(OUT/NAME)]
        cut='scale=1920:864:out_range=full:in_color_matrix=bt709:flags=area,'
    cmd=[FF,'-v','error','-nostdin','-xerror','-threads','4','-filter_threads','3']+source+[
        '-an','-sn','-dn','-vf',cut+'format=rgb24','-frames:v',str(NUM),'-fps_mode','passthrough','-f','rawvideo','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as proc:
        for i in range(NUM):
            raw=proc.stdout.read(WIDTH*HEIGHT*3)
            yield np.frombuffer(raw,np.uint8).reshape(HEIGHT,WIDTH,3)
        assert not proc.stdout.read(1)
        assert proc.wait()==0
def follow(prev,after,centre):
    # Match fine structure about the centre lock. The area contains none
    # of the wall, track, score graphic or the spinning tyre of the camera car.
    r=50;drift=33
    x,y=map(round,centre)
    def window(a,d):
        p=a[y-d:y+d+1,x-d:x+d+1].astype('float64')
        v=.52*p[:,:,1]+.26*p[:,:,2]-.16*p[:,:,0]
        return gaussian_filter(v,.75)-gaussian_filter(v,6.)
    tpl=window(prev,r)
    tpl-=tpl.mean()
    scan=window(after,r+drift)
    def xcorr(p,k):
        return fftconvolve(p,k[::-1,::-1],mode='valid')
    mask=np.ones_like(tpl)
    energy=xcorr(scan**2,mask)-xcorr(scan,mask)**2/mask.size
    m=xcorr(scan,tpl)/np.sqrt(np.maximum(energy,1.e-10)*(tpl**2).sum())
    yp,xp=np.unravel_index(m.argmax(),m.shape)
    assert 0<yp<drift*2 and 0<xp<drift*2
    def refine(a,b,c):
        return .5*(a-c)/(a-2*b+c)
    fx=refine(*m[yp,xp-1:xp+2])
    fy=refine(*m[yp-1:yp+2,xp])
    diff=np.array([xp-drift+fx,yp-drift+fy])
    return centre+diff,float(m[yp,xp])
def track(which):
    lab=BUILD/'nose-replay'
    model=json.loads((lab/'report.json').read_text())
    data=json.loads((lab/'frames.json').read_text())
    geo={s['frame']:s for s in data}
    timeline={a['frame']:a for a in json.loads((BUILD/'photo-finish.json').read_text())['measurements']}
    assert model['rendered_size_reference']==[720,324]
    assert all(montage(k)==4 for k in range(START,END+1))
    assert model['axle_alignment']==NOM and model['first_ahead']==NOM+1
    prev=None
    result=[]
    for k,frame in enumerate(pictures(which),START):
        pos=geo[k]
        far=np.array(pos['far_hub'])*SCALE
        near=np.array(pos['near_hub'])*SCALE
        if prev is None:
            xy=far.copy();corr=1.
        else:
            xy,corr=follow(prev,frame,xy)
        prev=frame
        result.append(dict(f=k,centre=xy.round(4).tolist(),match=round(corr,5),
             distance_from_pivot_px=float(np.linalg.norm(xy-far)),far_hub=far.tolist(),near_hub=near.tolist(),
             screen_gap=round(float(far[0]-near[0]),4),station_gap=round(float(timeline[k]['delta_m']),5)))
    step=-np.diff([q['centre'][0] for q in result])
    acc=np.diff(step)
    corr=min(q['match']for q in result[1:])
    err=max(q['distance_from_pivot_px']for q in result)
    px=np.array([q['screen_gap']for q in result])
    metres=np.array([q['station_gap'] for q in result])
    # Positive screen gap means behind, since the cars travel left on screen.
    assert min(-np.diff(px))>1 and np.all(np.diff(metres)>0)
    a=NOM-START
    assert abs(px[a])<.012 and abs(metres[a])<.001 and px[a-1]>0>px[a+1] and metres[a-1]<0<metres[a+1]
    steps=np.diff([timeline[k]['travel_m'] for k in range(2826,2836)])
    assert abs(timeline[2830]['preview_s']-11)<1.e-7
    assert abs(np.diff(steps)).max()<.013 and min(steps)>1.9
    print(which,'motion range',round(float(step.min()),2),round(float(step.max()),2),
          'max step change',round(float(abs(acc).max()),2),'NCC',corr,'max radius',round(err,3))
    print('trace',result[0]['centre'],result[a]['centre'],result[-1]['centre'])
    report=dict(camera=which,frames=NUM,checked_width=WIDTH,checked_height=HEIGHT,
        time_11s_frame=2830,time_11s_distances_m=steps.tolist(),alignment_frame=NOM,
        delta_px=[float(step.min()),float(step.max())],max_change_in_step=float(abs(acc).max()),
        min_correlation=corr,max_radius_px=err,centres=result)
    (BUILD/'quality'/('wheel-pass-'+which+'.json')).write_text(json.dumps(report,indent=1))
    assert min(step)>0 and max(step)<30 and abs(acc).max()<5 and corr>.55 and err<65,(which,step,corr,err)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('modes',nargs='*')
    a=p.parse_args()
    reports=[track(k) for k in a.modes or ['native','director','vision']]
    for r in reports[1:]:
        ref=np.array([t['centre'] for t in reports[0]['centres']])
        obs=np.array([t['centre']for t in r['centres']])
        difference=np.linalg.norm(obs-ref,axis=1)
        print(r['camera'],'largest difference from first track',round(float(difference.max()),3))
        assert difference.max()<4.
    print('PASS continuous front wheel movement in',len(reports),'shots')
