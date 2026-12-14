"""Pole 63, original score and sound mix. Python 3.12 + NumPy/SciPy/SoundFile.
Run 'python src/sound.py' with FFmpeg on PATH. See assets/sound/README.md.
"""
import json
import subprocess
import hashlib
import argparse
import numpy as np
import soundfile as sf
from sound_dsp import (CACHE, FF, OUT, SR, blank, db, ease, env, filt, follow, hp, idx,
                       limit, lin, lp, measure, peak_eq, read, rms, save, shape, summarize, time)
import sound_foley
import sound_score

DUR=60
T=time(DUR)
GRID=[0,2.5,4.5,6,8.5,9.5,10,12.75,16.5,19,21.25,23.5,25.25,27.5,30.25,
      33,36,39,42,44.5,46.5,48.5,50,51,52.25,54,55,55.25,58,60]


def lane(points):
    return shape(T,points)[:,None]


def dip(start,end,depth,attack,release):
    return 1.-depth*ease(start-attack,start,T)*ease(end+release,end,T)


def stem(name):
    x=read(CACHE/(name+'.wav'))
    assert x.shape==(idx(DUR),2)
    return x


def with_width(x,w):
    c=np.mean(x,axis=1,keepdims=True)
    return c+(x-c)*w


def mix_music():
    m=blank(DUR)
    gains={'kick':.984,'perc':1.309,'bass':.751,'pulse':.591,
           'brass':.369,'strings':.402,'synth':.595,'accents':.72}
    widths={'kick':1.,'perc':1.298,'bass':1.,'pulse':1.29,
            'brass':1.323,'strings':1.256,'synth':1.093,'accents':1.116}
    for name,v in gains.items():
        s=stem(name)
        s=with_width(s,widths[name])
        if name in ('brass','strings','synth'):
            # A little extra headroom for the close microphones in the car.
            s*=lane([(0,.69),(1.8,.73),(2.5,.828),(5.8,.813),(6.1,1.),
                     (9.437,.855),(9.99,1.),(22.9,1.),(23.12,1.113),(27.22,1.07),
                     (27.52,.97),(30.01,1.),(46.94,1.),(47.854,.92),
                     (51.,1.086),(55.,1.052),(56.08,1.),(59.89,.968)])
        m+=v*s
    m=hp(m,27.)
    m=peak_eq(m,254,-1.16,1.)
    m=peak_eq(m,3520,-1.06,1.3)
    # Keep quiet chambers before launch and the final pass. After the line,
    # release the drums and let the chord drift to the end card.
    m*=lane([(0,.557),(.53,.661),(1.823,.65),(2.481,.696),(4.459,.754),
         (6.,.841),(7.47,.867),(8.83,.88),(9.377,.896),(9.495,.018),
         (9.951,.018),(9.997,1.),(10.311,.883),(11.3,.94),(12.98,1.),
         (16.17,.967),(16.496,.772),(17.283,.592),(18.204,.551),(18.97,1.),
         (22.517,1.),(23.,1.105),(26.97,1.06),(27.458,1.),(28.867,.932),
         (29.641,.986),(29.914,.22),(29.965,.227),(30.,1.058),(30.716,1.),
         (35.72,1.),(36.16,.854),(38.656,.858),(39.22,.703),(40.164,.54),
         (40.978,.563),(41.978,1.),(45.842,1.),(46.6,.972),(47.666,.93),
         (47.983,.382),(48.105,.569),(48.78,.649),(50.55,1.),(50.748,.029),
         (50.956,.019),(51.,1.119),(51.41,1.057),(53.,1.027),
         (54.709,1.089),(54.923,.284),(54.978,.274),(55.,1.087),(55.71,.984),
         (56.86,.872),(57.472,.797),(57.921,.534),(58.,.94),(58.82,.881),(59.41,.72),(59.979,0.)])
    return m


def mix_track():
    cars=stem('engines')
    action=stem('foley')
    air=stem('ambience')
    cars=peak_eq(cars,1263,-.78,1.151)
    cars=peak_eq(cars,156.,2.05,1.04)
    cars=peak_eq(cars,505,-2.27,1.05)
    cars=peak_eq(cars,3631,-.97,1.37)
    cars=with_width(cars,1.22)
    cars*=1.069
    cars*=lane([(0,1.791),(1.5,1.832),(2.427,1.77),(2.626,1.471),(4.31,1.465),
        (4.571,1.643),(5.881,1.717),(6.085,1.674),(6.342,1.369),
        (8.39,1.291),(8.653,1.096),(9.321,1.193),(9.473,.11),(9.923,.129),
        (10.023,1.476),(12.366,1.36),(12.913,1.139),(15.991,1.247),
        (16.56,1.413),(17.154,1.71),(17.684,1.613),(18.529,1.716),(19.03,1.37),
        (22.928,1.436),(23.61,1.071),(25.136,1.125),(25.461,1.718),
        (27.397,1.651),(27.817,1.58),(29.941,1.369),(30.49,1.218),
        (32.881,1.301),(33.342,1.293),(35.476,1.316),(36.241,1.559),
        (37.72,1.57),(38.811,1.539),(39.447,1.724),(40.451,1.621),
        (41.73,1.676),(42.359,1.281),(45.911,1.334),(46.697,1.549),
        (47.939,1.489),(48.186,1.03),(49.233,1.267),(50.523,1.42),
        (50.776,.162),(50.946,.163),(50.999,1.211),(51.154,1.337),(51.718,1.293),
        (53.048,1.446),(54.806,1.378),(54.943,.657),(55.054,1.171),
        (55.783,1.318),(57.79,1.06),(58.733,0.)])
    for at in sound_foley.LAMPS:
        cars*=dip(at-.004,at+.046,.29,.047,.122)[:,None]
    action=with_width(action,1.147)
    action*=lane([(0,1.173),(.582,1.397),(4.691,1.43),(6.278,1.587),(9.411,1.635),
                  (9.544,1.214),(9.841,1.214),(10.,1.584),(14.578,1.647),
                  (21.46,1.583),(25.65,1.734),(28.68,1.737),(30.346,1.479),
                  (35.962,1.674),(39.12,1.566),(45.972,1.61),(49.786,1.563),
                  (50.693,.328),(50.95,.22),(51.002,1.638),(52.125,1.548),
                  (54.798,1.388),(55.212,1.343),(57.857,1.362),(58.712,.0)])
    air*=lane([(0,.884),(.9,.97),(9.363,.957),(9.498,.432),(9.96,.42),
               (10.077,1.14),(12.747,1.113),(16.448,.92),(19.,1.084),
               (23.541,.797),(25.494,.932),(27.64,1.177),(30.17,1.),
               (36.,1.03),(39.,.921),(42.,1.),(47.971,1.),(48.417,.713),
               (50.531,.946),(50.773,.224),(50.948,.219),(51.014,1.),
               (54.66,1.023),(55.551,1.42),(57.419,1.189),(57.982,.67),(59.066,0.)])
    return cars+action+air,cars


def master():
    if not FF:
        raise RuntimeError('FFmpeg is required. Supply FFMPEG or put it on PATH.')
    m=mix_music()
    f,cars=mix_track()
    # The engine receives a little extra space in the score only when it is
    # actually there. The bass drum and upper accents keep their transients.
    share=ease(.078,.431,follow(filt(cars,[372,1733]),.145))
    carved=peak_eq(m,742,-2.874,1.)
    m+=(carved-m)*share[:,None]
    m=lp(m,17800)
    f=lp(f,17100)
    ending=env(T,.019,.449)[:,None]
    m*=ending
    f*=ending
    together=m+f
    # Stereo-linked glue and a light peak softening. Distribute exactly the
    # same gain to both stems so their sum nulls against the delivered file.
    body=follow(together,.279)
    glue=np.minimum(1.,np.power(np.maximum(body/.459,1.),-.316))
    z=together*glue[:,None]
    # A differentiable saturator with unity small-signal gain.
    shape_gain=(1.+(z/2.31)**4)**(-.25)
    m*=glue[:,None]*shape_gain
    f*=glue[:,None]*shape_gain
    combined=m+f
    scale=float(lin(-17.96)/rms(combined))
    target=-14.6
    def process(scale):
        mx,lg=limit(combined*scale,.772)
        save(CACHE/'measure.wav',mx)
        return lg,measure(CACHE/'measure.wav')
    for iteration in range(4):
        lg,reading=process(scale)
        print('Pass',iteration+1,reading,'gain',round(scale,4),flush=True)
        if abs(reading['i']-target)<.085:
            break
        scale*=lin(target-reading['i'])
    else:
        lg,reading=process(scale)
    result={}
    for name,x in [('music',m),('sfx',f),('mix',combined)]:
        y=x*scale*lg[:,None]
        tmp=OUT/(name+'-writing.wav')
        save(tmp,y,'PCM_24')
        path=OUT/(name+'.wav')
        tmp.replace(path)
        summarize(name,y)
        result[name]={'path':path.name,'sample_rate':SR,'frames':len(y),
            'channels':y.shape[1],'bits':24,'peak_sample_dbfs':round(float(db(np.max(abs(y)))),3),
            'integrated_lufs':None,'stereo_correlation':round(float(np.corrcoef(y.T)[0,1]),4)}
    result['ceiling']={'min_gain_db':round(float(db(lg.min())),3),
                      'time_over_1db_percent':round(float(np.mean(lg<lin(-1))*100),4),
                      'time_over_3db_percent':round(float(np.mean(lg<lin(-3))*100),4)}
    print('Limiter',result['ceiling'],flush=True)
    return result


def verify(result=None,codec=True):
    if result is None:
        result={}
        existing=OUT/'mix-report.json'
        if existing.exists():
            old=json.loads(existing.read_text())
            digest=hashlib.sha256((OUT/'mix.wav').read_bytes()).hexdigest()
            if old.get('mix',{}).get('sha256')==digest and 'ceiling' in old:
                result['ceiling']=old['ceiling']
    for name in ('music','sfx','mix'):
        path=OUT/(name+'.wav')
        data=read(path)
        info=sf.info(path)
        assert info.subtype=='PCM_24' and data.shape==(SR*DUR,2)
        assert np.isfinite(data).all() and np.max(abs(data))<1.
        assert np.max(abs(data[[0,-1]]))<.00001
        values=measure(path)
        print(name,values,flush=True)
        if name=='mix':
            assert -15.2<values['i']<-14.1 and values['tp']<-1.55
            assert np.corrcoef(data.T)[0,1]>.25
        rec=result.setdefault(name,{})
        rec.update({'path':path.name,'sample_rate':SR,'frames':info.frames,'duration':info.duration,
            'channels':info.channels,'bits':24,'peak_sample_dbfs':round(float(db(np.max(abs(data)))),3),
            'integrated_lufs':values['i'],'true_peak_dbtp':values['tp'],'lra_lu':values['lra'],
            'stereo_correlation':round(float(np.corrcoef(data.T)[0,1]),4),
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    music=read(OUT/'music.wav')
    effects=read(OUT/'sfx.wav')
    mix=read(OUT/'mix.wav')
    error=float(np.max(np.abs(mix-music-effects)))
    result['max_stem_sum_error']=error
    assert error<3./2**23
    # Event windows are stored alongside per-shot energy for later conform.
    cues=[]
    for a,b in zip(GRID,GRID[1:]):
        i,j=idx(a),idx(b)
        levels=[round(float(db(rms(x[i:j]))),2) for x in (music,effects,mix)]
        cues.append({'from':a,'to':b,'music_rms_db':levels[0],'sfx_rms_db':levels[1],'mix_rms_db':levels[2]})
    result['shots']=cues
    short=rms(mix.reshape(-1,idx(.01)*2),1)
    assert np.min(short[20:-45])>1.e-6
    result['midfilm_quietest_10ms_db']=round(float(db(short[20:-45].min())),2)
    result['lights']=list(sound_foley.LAMPS)
    result['overtakes']={car:at for at,car,*etc in sound_foley.PASSES}
    result['trackside_passes']={str(at):'L to R' if d>0 else 'R to L' for at,d,_ in sound_foley.TRACKSIDE}
    # Measure the rendered channels. A direction change in a camera script
    # must also be audible in the two independently wet stereo returns.
    def balance(at):
        l,r=rms(mix[idx(at-.023):idx(at+.023)],axis=0)
        return float(db(r)-db(l))
    result['pass_pan_db']={}
    for at,sign,_ in sound_foley.TRACKSIDE:
        before=balance(at-.05)
        after=balance(at+.05)
        assert sign*before<-.25 and sign*after>.25
        result['pass_pan_db'][str(at)]={'right_minus_left_50ms_before':round(before,2),
            'right_minus_left_50ms_after':round(after,2)}
    result['impact_rises_db']={}
    for at in [*sound_foley.LAMPS,10.,51.,55.]:
        a=db(rms(mix[idx(at-.121):idx(at-.022)]))
        b=db(rms(mix[idx(at):idx(at+.054)]))
        assert b-a>.7 and (at<10. or b-a>6.)
        result['impact_rises_db'][str(at)]=round(float(b-a),2)
    if codec:
        aac=CACHE/'roundtrip.m4a'
        subprocess.run([FF,'-v','error','-y','-i',str(OUT/'mix.wav'),'-c:a','aac','-b:a','320k',
                        '-ar',str(SR),str(aac)],check=True)
        values=measure(aac)
        print('AAC 320k',values,flush=True)
        assert values['tp']<-.5
        result['aac_320k_check']={'integrated_lufs':values['i'],'true_peak_dbtp':values['tp'],'lra_lu':values['lra']}
    (OUT/'mix-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    return result


def check_assets():
    library=json.loads((sound_score.BANK/'sample-sources.json').read_text())
    for d in library['sources']:
        p=sound_score.BANK/d['sample']
        assert hashlib.sha256(p.read_bytes()).hexdigest()==d['sha256'],p
    print('Instrument bank verified',len(library['sources']),'notes and hits',flush=True)


def check_cues():
    import camera
    assert camera.SECONDS==DUR
    assert [x[0] for x in sound_foley.PASSES]==list(reversed(camera.PASS))
    assert [x[1] for x in sound_foley.PASSES]==[x['name'] for x in reversed(camera.CARS[:camera.H])]
    for at,name,kind,side,vol,rev in sound_foley.PASSES:
        p,q,mm,r,f=camera.shot(at)
        up=np.array([0.,0.,1.])
        front=q-p
        front/=np.linalg.norm(front)
        right=np.cross(front,up)
        right/=np.linalg.norm(right)
        up=np.cross(right,front)
        right=right*np.cos(np.deg2rad(r))+up*np.sin(np.deg2rad(r))
        i=camera.PASS.index(at)
        v=camera.target(i,at)-p
        screen_x=mm/18*v.dot(right)/max(.1,v.dot(front))
        print('Pass',at,name,'screen x',round(screen_x,3),'pan',side)
        assert np.sign(screen_x)==side,(at,name,screen_x)
    for at,side,_ in sound_foley.TRACKSIDE:
        p,q,*_=camera.shot(at)
        right=np.cross(q-p,np.array([0.,0.,1.]))
        right/=np.linalg.norm(right)
        vel=(camera.target(camera.H,at+.05)-camera.target(camera.H,at-.05))*10
        assert np.sign(vel.dot(right))==side
        print('Trackside',at,'lateral speed',round(vel.dot(right),3))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--remix',action='store_true',help='Reuse cached synth and sampler buses')
    cli.add_argument('--verify',action='store_true',help='Check the existing master and two stems')
    cli.add_argument('--cues',action='store_true',help='Compare the race clock and camera pan marks')
    args=cli.parse_args()
    if args.cues:
        check_cues()
    elif args.verify:
        verify()
    else:
        if not args.remix:
            check_assets()
            sound_foley.render()
            sound_score.render()
        verify(master())
