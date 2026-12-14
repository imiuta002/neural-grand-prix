"""Short trackside reel. One uninterrupted 13-bar passage of the original
score, with new stereo effects re-cut from the final 48 kHz effects stem."""
import argparse,subprocess as sp,os,json,struct,sys
from pathlib import Path
from math import pi
import soundfile as sf
import numpy as np
from scipy.ndimage import maximum_filter1d,uniform_filter1d
from scipy.signal import correlate
from film import FPS,N,frame_name
from finish import FF,FP,BUILD,OUT,CURVE,check,probe
TAKES=[(61,94),(224,281),(326,385),(405,427),(428,450),(945,998),
    (1348,1399),(2240,2275),(2324,2395),(2530,2613),(2834,2880),(2954,2977),(3050,3091)]
FR=[n for a,b in TAKES for n in range(a,b+1)]
L=len(FR);assert L==609
D=BUILD/'trailer';D.mkdir(exist_ok=True,parents=True)
NAME='AI大奖赛·新机位25秒'
def stem_stats(p):
    x=sp.run([FF,'-v','info','-nostdin','-i',str(p),'-af','loudnorm=I=-14:TP=-1.5:LRA=12:print_format=json','-vn','-f','null','-'],stderr=sp.PIPE,check=True).stderr.decode()
    obj=json.loads(x[x.rfind('{'):x.rfind('}')+1])
    return {k:float(obj['input_'+k]) for k in ('i','tp','lra')}
def soundtrack(folder):
    sc,sr=sf.read(folder/'music.wav',dtype='float32',start=(N-L)*2000)
    fx,sr2=sf.read(folder/'sfx.wav',dtype='float32')
    assert sr==sr2==48000 and len(sc)==L*2000
    track=np.zeros_like(sc)
    log=[];t=0
    for i,(first,last) in enumerate(TAKES):
        a=(first-1)*2000;b=last*2000
        def length(i):
            if i==0 or i==len(TAKES):return 0
            if TAKES[i][0]==TAKES[i-1][-1]+1:return 0
            return 1488 if i in [1,2,3,7,8,10,11,12] else 2400
        before=length(i);after=length(i+1)
        block=fx[a-before:b+after].copy()
        if before:block[:2*before]*=np.sin(np.linspace(0,pi/2,2*before))[:,None]
        if after:block[-2*after:]*=np.cos(np.linspace(0,pi/2,2*after))[:,None]
        track[t-before:t+b-a+after]+=block
        log.append(dict(index=i+1,source=[first,last],offset=t//2000,clock_seconds=round(t/48000,5)))
        t+=b-a
    assert t==len(sc)
    mix=sc+track
    mix[:960]*=np.sin(np.linspace(0,pi/2,960))[:,None]**2
    def ceiling(x):
        env=maximum_filter1d(np.abs(x).max(axis=1),1981)
        gain=uniform_filter1d(np.minimum(1.,.783/np.maximum(env,1.e-6)),1321)
        return x*gain[:,None]
    file=D/'track.wav'
    sf.write(file,ceiling(mix),sr,subtype='PCM_24')
    target=-14.32
    gain=10**((target-stem_stats(file)['i'])/20.)
    sf.write(file,ceiling(mix*gain),sr,subtype='PCM_24')
    report=dict(frames=L,fps=FPS,takes=log,samples=t,score=[N-L+1,N],meter=stem_stats(file))
    print('SOUND',report['meter'],'samples',t,flush=True)
    (D/'music-edit.json').write_text(json.dumps(report,indent=2))
    return file
def stage(root):
    for d in ('rgb','art'):(D/d).mkdir(exist_ok=True)
    for i,k in enumerate(FR,1):
        for d,from_dir,src in [('rgb',root,k),('art','fg',k if k<=94 or k>=3050 else 100)]:
            path=BUILD/from_dir/frame_name(src)
            assert path.is_file(),path
            link=D/d/frame_name(i)
            if link.is_symlink():link.unlink()
            assert not link.exists()
            link.symlink_to(path)
def encode(root,master,track):
    stage(root)
    native=root=='feature'
    mode='4k' if master else 'hd'
    out=OUT/(NAME+('·4K' if master else '')+'.mp4')
    temp=D/(mode+'.tmp.mp4')
    base=[FF,'-nostdin','-hide_banner','-v','error','-xerror','-y','-filter_complex_threads','4']
    for d in ('rgb','art'):base+=['-threads','3','-framerate','24','-start_number','1','-i',str(D/d/'%04d.png')]
    width,height=(3840,1728) if master else (1920,864)
    fmt='yuv420p10le' if master else 'yuv420p'
    layers="[0:v]"+CURVE+",format=rgb24[base];"
    if native:layers+="[base][1:v]"
    else:layers+="[1:v]scale=1920:864:flags=lanczos,format=rgba[t];[base][t]"
    layers+='overlay=format=rgb:alpha=straight:shortest=1,scale='+str(width)+':'+str(height)+':in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,format='+fmt+'[v]'
    codec=['-c:v','libx265','-preset','medium','-crf','14.5','-tag:v','hvc1','-x265-params','pools=8:frame-threads=3:keyint=48:min-keyint=1:open-gop=0:aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709:log-level=error'] if master else ['-c:v','libx264','-threads','8','-preset','slow','-crf','15.0','-profile:v','high','-level:v','4.1','-g','48','-keyint_min','1','-maxrate','38M','-bufsize','76M']
    starts=np.cumsum([0]+[b-a+1 for a,b in TAKES[:-1]])
    cmd=base+['-i',str(track),'-filter_complex',layers,'-map','[v]','-map','2:a:0','-map_metadata','-1','-force_key_frames',','.join(str(x/FPS)for x in starts)]+codec+[
        '-pix_fmt',fmt,'-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-color_range','tv',
        '-c:a','aac','-b:a','320k','-ar','48000','-movie_timescale','48000','-metadata','title=AI 大奖赛 · 赛道特别版 | 25 秒新镜头',
        '-metadata','composer=破风 · Late Apex','-metadata','comment=虚构无人方程式比赛，赛车、赛果和赞助为剧情设定。',
        '-movflags','+faststart','-t',str(L/FPS),str(temp)]
    sp.run(cmd,check=True)
    validate(temp,mode,root,track,out,width,height,starts)
def validate(temp,mode,root,track,out,width,height,starts):
    check(temp,mode,L)
    # Decode every exposure. Verify the splice locations and audio sync.
    raw=sp.check_output([FF,'-v','error','-xerror','-threads','4','-i',str(temp),'-an','-vf','scale=240:108:flags=area,format=gray','-f','rawvideo','-'])
    y=np.frombuffer(raw,np.uint8).reshape((L,108,240))
    dif=np.abs(np.diff(y.astype(np.float32),axis=0)).mean(axis=(1,2))
    assert y[:-2].mean(axis=(1,2)).min()>9
    assert dif.min()>.005
    ref=sf.read(track,dtype='float32')[0]
    xx=sp.check_output([FF,'-v','error','-xerror','-i',str(temp),'-vn','-ar','48000','-ac','2','-f','f32le','-'])
    x=np.frombuffer(xx,np.float32).reshape((-1,2))[:len(ref)]
    sync=[]
    for start in starts:
        off=start*2000+18000
        a=ref[off:off+32768].mean(axis=1);b=x[off:off+32768].mean(axis=1)
        c=correlate(a,b,method='fft'); lag=int(np.argmax(c)-len(b)+1)
        corr=float(c.max()/np.linalg.norm(a)/np.linalg.norm(b))
        assert abs(lag)<=1 and corr>.976,(off,lag,corr)
        sync.append([int(off),lag,round(corr,6)])
    meter=stem_stats(temp);assert -15.5<meter['i']<-13 and meter['tp']<-.35,meter
    report=dict(file=out.name,seconds=L/24,source=root,width=width,height=height,decoded=L,
        smallest_step=round(float(dif.min()),5),cuts=[round(float(dif[t-1]),2)for t in starts[1:]],meter=meter,sync=sync)
    (D/(mode+'-check.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False))
    temp.replace(out)
    print('REEL',mode,out,L,meter,'sync',len(sync),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--rushes',action='store_true')
    p.add_argument('--4k',action='store_true',dest='uhd')
    p.add_argument('--sound',action='store_true')
    p.add_argument('--audio',default='audiofinal')
    args=p.parse_args()
    wav=soundtrack(BUILD/args.audio)
    if not args.sound:encode('sizzle-hd' if args.rushes else 'feature',args.uhd,wav)
