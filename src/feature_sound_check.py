"""Independent checks on the printed stereo master and lossless stem hierarchy.

Clock measurements use the delivered audio. No instrument caches, camera
renderer, network connection, preview player or sound card are required.
"""
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy import signal
import soundfile as sf
from sound_dsp import FF,ROOT,SR,idx,db,rms,hp,read,measure
from feature_sound_timeline import (OUT,WORK,FPS,SPF,D,N,PATH,BPM,BAR,BARS,BEATS,
        CLOCK_HASH,LAMPS,LAUNCH,LEAD,STRIPE,CARD,FLYBY,PASS,CUTS,SLOW,MACRO,
        PORTRAITS,CLOSE,PARTS,SIDES,file_hash)
from feature_sound_fx import PORTRAIT_NOTES,HOT,visible_grains

def rounded(v,d=3):
    return round(float(v),d)


def energy(x):
    return rounded(db(rms(x)))


def balance(x):
    l,r=rms(x,axis=0)
    return rounded(db(r)-db(l))


def side_to_center(x):
    l,r=x.T
    return rounded(db(rms(r-l))-db(rms(r+l)))


def intervals(x,duration):
    k=idx(duration)
    y=x[:(len(x)//k)*k]
    return rms(y.reshape(len(y)//k,-1),axis=1)


def measure_file(path):
    info=sf.info(path)
    assert info.samplerate==SR and info.frames==N and info.subtype=='PCM_24'
    assert info.channels==2 and info.format=='WAV'
    x=read(path)
    assert x.shape==(N,2) and np.isfinite(x).all() and np.max(abs(x))<1.
    assert np.max(abs(x[[0,-1]]))==0.
    values=measure(path)
    print(path.name,values,flush=True)
    assert values['tp']<-.5
    corr=np.corrcoef(x.T)[0,1]
    fold=energy(x.mean(axis=1))-energy(x)
    assert corr>.25 and fold>-2.5
    result=dict(path=path.name,sample_rate=SR,channels=2,bits=24,frames=info.frames,
            duration=info.duration,sha256=file_hash(path),peak_sample_dbfs=rounded(db(abs(x).max())),
            integrated_lufs=values['i'],true_peak_dbtp=values['tp'],lra_lu=values['lra'],
            stereo_correlation=rounded(corr,5),mono_fold_delta_db=rounded(fold),
            mean_dc=[rounded(v,8) for v in x.mean(axis=0,dtype='float64')])
    if path.stem=='mix':
        assert abs(values['i']+14.6)<.15 and values['tp']<-1.5
        assert abs(balance(x))<1.
        edges=np.array([s.i for s in PARTS[1:]])
        highest=np.max(abs(x[edges]-x[edges-1]))
        assert highest<.21
        result.update(max_boundary_step=rounded(highest,5),
                      midfilm_quietest_10ms_db=rounded(db(intervals(x,.01)[20:-45].min())))
        assert result['midfilm_quietest_10ms_db']>-55.
    return result


def null_test(root):
    """Subtract integer PCM, avoiding independent scale, dither and float rounding."""
    def pcm(tag):
        return sf.read(root/(tag+'.wav'),dtype='int32')[0]>>8
    s=pcm('sfx')
    delta_s=int(abs(s-pcm('engine')-pcm('foley')).max())
    delta_m=int(abs(pcm('mix')-s-pcm('music')).max())
    print('Integer residual',delta_s,delta_m,flush=True)
    assert delta_s==delta_m==0
    return dict(engine_plus_foley_minus_sfx_lsb=delta_s,
                sfx_plus_music_minus_mix_lsb=delta_m)


def clock(x):
    """Estimate the tempo directly from transient energy, independent of scheduling."""
    sample_count=240  # 5 ms windows
    z=hp(x.mean(axis=1),1780.)
    e=intervals(z,.005)
    onset=np.maximum(np.diff(np.log(.062+e)),0.)
    size=2**20
    a=np.abs(np.fft.rfft(onset,n=size))
    f=np.fft.rfftfreq(size,d=sample_count/SR)*60.
    band=(f>=70.)&(f<=172.)
    tempo=f[band][a[band].argmax()]
    prominence=a[band].max()/np.median(a[band])
    assert abs(tempo-BPM)<.2 and prominence>4.
    beats=np.rint(BEATS*SR).astype('int64')
    assert len(beats)==264 and np.max(abs(beats-BEATS*SR))<=.5
    levels=[energy(x[n:n+idx(.05)]) for n in beats]
    attack=[energy(z[n:n+idx(.014)])-energy(z[n-idx(.021):n-idx(.007)]) for n in beats[1:]]
    assert min(levels)>-35.
    return dict(estimated_bpm=rounded(tempo,4),spectral_prominence_over_median=rounded(prominence),
            evaluated_quarters=len(levels),quietest_first_50ms_db=min(levels),
            median_high_attack_rise_db=rounded(np.median(attack)),
            quietest_full_100ms_db=rounded(db(intervals(x,.1).min())))


def tone(x,f=1046.5):
    m=x.mean(axis=1)
    wave=np.exp(-2j*np.pi*f*np.arange(len(m))/SR)
    return rounded(db(abs(m@wave)/len(m)))


def events(mix,fx,foley):
    lamps=[]
    for t in LAMPS:
        row=dict(seconds=rounded(t,6),sample=idx(t))
        for k,x in [('foley',foley),('mix',mix)]:
            before=tone(x[idx(t-.10):idx(t-.02)])
            after=tone(x[idx(t):idx(t+.08)])
            assert after-before>10. and after>-35.
            row[k+'_1046hz_rise_db']=rounded(after-before)
        lamps.append(row)
    passes=[]
    for t,direction in FLYBY:
        row=dict(seconds=rounded(t,6),direction='L to R' if direction>0 else 'R to L')
        for k,x in [('sfx',fx),('mix',mix)]:
            before=balance(x[idx(t-.072):idx(t-.028)])
            after=balance(x[idx(t+.028):idx(t+.072)])
            assert direction*before<-.3 and direction*after>.3
            row[k+'_right_minus_left_db_50ms_before_after']=[before,after]
        passes.append(row)
    impacts={}
    for k,t in [('launch',LAUNCH),('lead',LEAD),('finish',STRIPE),('card',CARD)]:
        a=energy(mix[idx(t-.133):idx(t-.033)])
        b=energy(mix[idx(t):idx(t+.079)])
        assert b-a>1. and (k not in ('launch','lead') or b-a>6.)
        impacts[k]=dict(sec=rounded(t,6),sample=idx(t),rise_db=rounded(b-a))
    print('Flybys',passes,'impacts',impacts,flush=True)
    return dict(signal_lamps=lamps,trackside_passes=passes,impacts=impacts,
                overtakes={k:rounded(t,6) for k,t in PASS.items()})


def portraits(music,fx,mix):
    poses_path=ROOT/'build'/'profile-poses.json'
    poses=json.loads(poses_path.read_text()) if poses_path.is_file() else None
    result=[]
    for p in PORTRAITS:
        part=CLOSE[p.name]
        # Leave half-second handles out of stereo measurements.
        sl=slice(part.i+SR//2,part.j-SR//2)
        pos=SIDES[p.name]
        if poses:
            for k in range(part.first+1,part.end+1):
                check=poses[str(k)]
                assert check['name']==p.name and pos==check['side']
                assert (check['cx']-.5)*pos>.05
        side=balance(fx[sl])
        width=side_to_center(fx[sl])
        whole=balance(mix[sl])
        assert pos*side>.7 and pos*whole>.08 and width<-12.
        floor=rounded(db(intervals(music[part.i:part.j],.1).min()))
        beats=np.count_nonzero((BEATS>=p.start)&(BEATS<p.end))
        assert floor>-36. and beats>=8
        glints=len(visible_grains(p,True)) if p.name in HOT else 0
        row=part.as_dict()
        row.update(description=PORTRAIT_NOTES[p.name],quarter_notes=int(beats),
                   music_quietest_100ms_db=floor,mix_right_minus_left_db=whole,
                   car_side='R' if pos>0 else 'L',sfx_right_minus_left_db=side,
                   sfx_side_to_center_db=width,water_ticks=len(visible_grains(p,False)),
                   titanium_ticks=glints)
        result.append(row)
    assert len(result)==13
    return dict(portraits=result,camera_poses_checked=bool(poses))


def frame_sync(music,fx,mix):
    # Six physical picture frames become about four presentation seconds
    # in each tracking portrait. Audio timing always uses presentation frames.
    errors=[]
    for p in PORTRAITS:
        for j in range(p.length):
            real=p.start_original+p.offset(j)/FPS
            errors.append(abs(PATH[p.first+j]-real*SR))
    assert max(errors)<1e-6
    sections=[]
    for (a,title),(b,_) in CUTS:
        sl=slice(idx(a),idx(b))
        levels=[energy(x[sl]) for x in (music,fx,mix)]
        sections.append(dict(title=title,from_sec=rounded(a,6),to_sec=rounded(b,6),
            music_rms_db=levels[0],sfx_rms_db=levels[1],mix_rms_db=levels[2]))
    delta=(LEAD-61*BAR)*1000.
    assert 0<delta<500./FPS
    return dict(fps=FPS,picture_frames=N//SPF,pcm_frames=N,samples_per_picture_frame=SPF,
                bpm=BPM,bars=BARS,quarter_notes=4*BARS,score_duration_sec=rounded(BARS*BAR,8),
                post_bar_66_release_ms=rounded(1000.*(D-BARS*BAR)),
                bar_62_to_lead_ms=rounded(delta),picture_clock_sha256=CLOCK_HASH,
                macro_shots=len(MACRO),other_slow_motion_shots=len(SLOW),shots=sections)


def aac_test(root,mix):
    """An AAC encode/decode at the delivery rate, with sample-lag checks."""
    with TemporaryDirectory(dir=WORK,prefix='aac_') as name:
        dest=Path(name)/'check.m4a'
        ff=[FF,'-v','error','-y','-threads','1','-filter_threads','1','-i']
        subprocess.run(ff+[str(root/'mix.wav'),'-c:a','aac','-b:a','320k',
                    '-threads','1','-ar',str(SR),'-movie_timescale',str(SR),
                    '-movflags','+faststart','-t',f'{D:.6f}',str(dest)],check=True)
        # MP4 defaults can round the audio track to milliseconds. At a movie
        # timescale of 48000 the edit list can represent every PCM sample.
        sibling=Path(FF).with_name('ffprobe')
        probe=str(sibling) if sibling.is_file() else shutil.which('ffprobe')
        duration_samples=None
        if probe:
            probe_result=subprocess.run([probe,'-v','error','-select_streams','a:0',
                '-show_entries','stream=duration_ts,start_pts,time_base','-of','json',str(dest)],
                check=True,capture_output=True,text=True)
            stream=json.loads(probe_result.stdout)['streams'][0]
            duration_samples=stream['duration_ts']
            assert stream['time_base']==f'1/{SR}' and stream['start_pts']==0
            assert duration_samples==N
        result=measure(dest)
        raw=subprocess.run(ff+[str(dest),'-f','f32le','-c:a','pcm_f32le',
                           '-ar',str(SR),'-ac','2','-'],check=True,stdout=subprocess.PIPE)
        pcm=np.frombuffer(raw.stdout,dtype='<f4').reshape(-1,2)
        assert np.isfinite(pcm).all() and abs(len(pcm)-N)<=1024
        assert result['tp']<-.5 and abs(result['i']+14.6)<.4
        shifts=[]
        for t in (1.9,LAUNCH,64.,LEAD,STRIPE,D-1.7):
            guard=2048
            k=idx(t)
            ref=mix[k:k+SR].mean(axis=1)
            decoded=pcm[k-guard:k+SR+guard].mean(axis=1)
            lag=int(np.argmax(signal.correlate(decoded,ref,mode='valid',method='fft')))-guard
            assert lag==0,(t,lag)
            shifts.append(dict(sec=rounded(t,6),lag_samples=lag))
        print('AAC 320k',result,'pad',len(pcm)-N,'lags',shifts,flush=True)
        return dict(movie_timescale=SR,track_duration_samples=duration_samples,
                    integrated_lufs=result['i'],true_peak_dbtp=result['tp'],
                    lra_lu=result['lra'],decoded_tail_padding_samples=len(pcm)-N,
                    alignment=shifts)


def verify(root=OUT):
    root=Path(root)
    result={'score':'破风','stem_sum':'engine + foley = sfx, music + sfx = mix'}
    for name in ('engine','foley','sfx','music','mix'):
        result[name]=measure_file(root/(name+'.wav'))
    result['integer_null_test']=null_test(root)
    music,fx,mix,foley=(read(root/(k+'.wav')) for k in ('music','sfx','mix','foley'))
    for name,x in [('music',music),('mix',mix)]:
        result[name]['tempo_check']=clock(x)
        print(name,'clock',result[name]['tempo_check'],flush=True)
    result.update(events(mix,fx,foley))
    result.update(portraits(music,fx,mix))
    result.update(frame_sync(music,fx,mix))
    result['aac_320k_check']=aac_test(root,mix)
    report=root/'mix-report.json'
    for previous in (WORK/'master.json',report):
        if not previous.is_file():continue
        data=json.loads(previous.read_text())
        info=data.get('mastering',data)
        if info.get('mix_sha256')==result['mix']['sha256'] and info.get('clock_sha256')==CLOCK_HASH:
            result['mastering']=info
            break
    temp=report.with_suffix('.writing')
    temp.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    temp.replace(report)
    print('Verified',report,flush=True)
    return result


if __name__=='__main__':
    verify()
