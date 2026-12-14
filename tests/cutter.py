"""Compare downloaded H.264 files to the original four-camera tiles."""
from pathlib import Path
import json,sys,subprocess as sp,hashlib,os
from fractions import Fraction
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from local_cut import FIRST,LAST,verify,MOVIE,OUT
d=ROOT/'build/director/cutter'
src=OUT/MOVIE
FF=os.environ.get('FFMPEG','ffmpeg');FP=os.environ.get('FFPROBE','ffprobe')
spec=json.loads((d/'cuts.json').read_text())
cuts=verify(spec,src)
alternate=json.loads((ROOT/'assets/compatible-edits.json').read_text())
if spec['source']==alternate['current']:
    for h in alternate['previous']:assert verify({**spec,'source':h},src)==cuts
    try:verify({**spec,'source':'0'*64},src)
    except ValueError:pass
    else:raise AssertionError('An unrelated film must not be accepted')
order=[next(k-1 for n,k in reversed(cuts) if n<=i) for i in range(FIRST,LAST+1)]
assert set(order)=={0,1,2,3} and order[147:151]==[3,1,2,3]
def tracks(movie):
    info=json.loads(sp.check_output([FP,'-v','error','-of','json','-show_streams','-show_packets','-show_data_hash','sha256',
        '-show_entries','stream=codec_name,codec_type,nb_frames,width,height,time_base,duration_ts,avg_frame_rate,pix_fmt,color_space,color_transfer:packet=stream_index,pts,duration,data_hash,size',str(movie)]))
    v,s=info['streams']
    assert v['codec_name']=='h264' and v['pix_fmt']=='yuv420p' and v['avg_frame_rate']=='24/1'
    assert v['color_space']=='bt709' and v['color_transfer']=='bt709'
    assert [v['width'],v['height']]==([3840,1728]if movie==src else[1920,864])
    assert s['codec_name']=='aac' and s['time_base']=='1/48000' and int(s['duration_ts'])==548000
    vp=[a for a in info['packets']if a['stream_index']==0]
    ap=[a for a in info['packets']if a['stream_index']==1]
    assert sorted(Fraction(v['time_base'])*int(x['pts'])*24 for x in vp)==list(range(274))
    assert len(ap)==537 and len(ap[-1]['data_hash'])>60
    return ap
W,H=320,144
def samples(file,big):
    w,h=(W*2,H*2) if big else (W,H)
    data=sp.check_output([FF,'-nostdin','-v','error','-xerror','-filter_threads','3','-threads','5','-i',str(file),'-an',
        '-vf',f'scale={w}:{h}:flags=area:in_range=tv:out_range=tv,format=yuv444p','-f','rawvideo','-'])
    return np.frombuffer(data,dtype=np.uint8).reshape(274,3,h,w)
packets=tracks(src)
image=samples(src,True)
tiles=image.reshape(274,3,2,H,2,W).transpose(0,2,4,1,3,5).reshape(274,4,3,H,W).astype(np.int16)
trials=[]
for film in (d/'test.mp4',d/'native.mp4',d.parent/'cutter-soft/test.mp4',d/'webkit.mp4'):
    assert tracks(film)==packets,'AAC packet or timestamp changed'
    data=samples(film,False).astype(np.int16)
    mean=[];peak=[];other=[];shift=[]
    for i,k in enumerate(order):
        differences=np.abs(tiles[i]-data[i])
        e=differences.mean(axis=(1,2,3))
        assert np.argmin(e)==k,(film.name,i,k,e)
        mean.append(e[k]);peak.append(float(np.percentile(differences[k],99)))
        other.append(float(np.delete(e,k).min()-e[k]))
        for n in [i-1,i+1]:
            if 0<=n<274:
                shift.append(float(np.abs(tiles[n,k]-data[i]).mean()-e[k]))
    verdict=dict(file=str(film.relative_to(ROOT/'build/director')),frames=len(mean),matchingAudioPackets=len(packets),mae=round(float(np.mean(mean)),4),maxMAE=round(float(max(mean)),4),p99=round(max(peak),3),minGapOther=round(min(other),4),minGapTime=round(min(shift),4),sha256=hashlib.sha256(film.read_bytes()).hexdigest())
    print(verdict,flush=True)
    assert min(other)>0 and min(shift)>0 and max(mean)<1.25,verdict
    trials.append(verdict)
bad=[[False],[[2710,1],[3000,2]],[[2710,3],[2801,3]],[[2711,1]],[[2710,0]],[[2710,True]],[[2710,2],[2710,3]],[[2710,'2']],[['2740,null',2]],[]]
for lst in bad:
    try:verify(dict(spec,cuts=lst),src)
    except ValueError:pass
    else:raise AssertionError(lst)
try:verify(dict(spec,source='wrong'),src)
except ValueError:pass
else:raise AssertionError()
(d/'matches.json').write_text(json.dumps(dict(source=spec['source'],timeline=cuts,trials=trials,rejected=len(bad)+1),indent=2))
print('PASS all outputs')
