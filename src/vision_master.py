"""22-second alternate edit. All shots use the same film frame and the
published ranking overlay. Film and 4K ISO renders never overwrite each other."""
from pathlib import Path
import hashlib, json, os, argparse, subprocess as sp
import numpy as np
from scipy.signal import correlate
import soundfile as sf
from film import N,CUTS as MASTER_CUTS,frame_name
from finish import FF,BUILD,HERE,OUT,PLATES,check,CURVE
from negative_run import validate,digest
from vision import CUTS,ANGLED,montage
FIRST,LAST=2566,3091
COUNT=LAST-FIRST+1
ONE=list(range(FIRST,LAST+1))
D=BUILD/'vision';D.mkdir(parents=True,exist_ok=True)
NAME='AI大奖赛·22秒导播剪辑4K.mp4'
TRACK=BUILD/'vision-audio/mix.wav'
ALTS=[i for i in ONE if montage(i)!=1]
CUT_POINTS=sorted(set([FIRST,2978]+[i for i,_,_ in CUTS]+[k+1 for k,_ in MASTER_CUTS if k+1>FIRST and (k+1<2710 or k+1>=2978)]))
assert COUNT==526 and len(ALTS)==202 and N==LAST
def picture(n):
    key=montage(n)
    return BUILD/('feature' if key==1 else 'uhd-'+ANGLED[key-1])/frame_name(n)
def source_cameras(blender):
    for channel in (4,3,2):
        source=ANGLED[channel-1]
        camera=BUILD/(source.replace('iso-','replay-')+'.blend')
        folder=BUILD/('uhd-'+source);folder.mkdir(parents=True,exist_ok=True)
        stamp=folder/'source.txt'
        cause=digest(camera)
        if stamp.exists():assert stamp.read_text()==cause
        else:stamp.write_text(cause)
        seq=[n for n in ONE if montage(n)==channel]
        need=[n for n in seq if not validate(picture(n),2)]
        for n in need:
            p=picture(n)
            if p.exists():p.replace(D/(source+'-bad-'+p.name))
        print('CAMERA',source,len(seq),'remaining',len(need),flush=True)
        if need:
            expr="import sys;sys.path.insert(0,'src');import reprint;reprint.run("+str(need)+")"
            with (D/(source+'.log')).open('a') as log:
                sp.run([blender,'-b','-t','7','--factory-startup','--python-exit-code','1','--python-expr',expr],
                       env={**os.environ,'W':'3840','SS':'18','SCENE':str(camera),'DIR':folder.name},
                       stdout=log,stderr=sp.STDOUT,cwd=HERE,check=True)
        assert all(validate(picture(n),2) for n in seq)
        print('READY',source,len(seq),flush=True)

def prepare():
    directory=D/'rgb'
    directory.mkdir(exist_ok=True)
    manifest=[]
    for i in ONE:
        src=picture(i)
        assert validate(src,2),src
        assert validate(PLATES/frame_name(i),6),i
        link=directory/frame_name(i)
        if link.is_symlink():link.unlink()
        link.symlink_to(src)
        assert int(link.resolve().stem)==i
        manifest.append([i,i-FIRST+1,ANGLED[montage(i)-1]])
    assert sf.info(TRACK).frames==COUNT*2000 and sf.info(TRACK).samplerate==48000
    (D/'timing.json').write_text(json.dumps(manifest,indent=1))
def sources():
    args=[]
    for folder in (D/'rgb',PLATES):
        args+=['-threads','4','-framerate','24','-start_number',str(FIRST),'-i',str(folder/'%04d.png')]
    return args
def graph():
    return ('[0:v]'+CURVE+',format=rgb24[a];[a][1:v]overlay=format=rgb:alpha=straight:shortest=1,'
            'scale=3840:1728:in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,format=yuv420p10le')
def encode():
    prepare()
    tmp=D/'mixing.mp4'
    cmd=[FF,'-nostdin','-hide_banner','-v','error','-xerror','-y','-filter_complex_threads','5']+sources()
    cmd+=['-i',str(TRACK),'-filter_complex',graph()+'[v]','-map','[v]','-map','2:a:0','-map_metadata','-1',
          '-force_key_frames',','.join(str((k-FIRST)/24) for k in CUT_POINTS),
          '-c:v','libx265','-preset','slow','-crf','14.5','-tag:v','hvc1','-pix_fmt','yuv420p10le',
          '-x265-params','pools=9:frame-threads=3:keyint=48:min-keyint=1:open-gop=0:aq-mode=3:aq-strength=0.88:colorprim=bt709:transfer=bt709:colormatrix=bt709:log-level=error',
          '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
          '-c:a','aac','-b:a','320k','-ar','48000','-movie_timescale','48000',
          '-metadata','title=AI 大奖赛 · 22 秒导播剪辑','-metadata','composer=破风 · Late Apex',
          '-metadata','comment=4K 多机位剪辑。第 2858 帧两车并排。第 2859 帧 63 号领跑。66.0 和赛果为剧情设定。合成音效随机位变化。',
          '-movflags','+faststart','-t',str(COUNT/24),str(tmp)]
    print('EDIT',len(ALTS),'new angles',CUT_POINTS,flush=True)
    sp.run(cmd,check=True)
    examine(tmp)
    tmp.replace(OUT/NAME)

def examine(file):
    check(file,'4k',COUNT)
    def read_signature(src,fil):
        cmd=[FF,'-nostdin','-v','error','-xerror','-filter_complex_threads','6']+src+['-an','-filter_complex',
          fil+'scale=240:108:flags=area,format=gray[y]','-map','[y]','-frames:v',str(COUNT),'-f','rawvideo','-']
        return np.frombuffer(sp.check_output(cmd),np.uint8).reshape(COUNT,108,240).astype(np.int16)
    data=read_signature(['-threads','7','-i',str(file)],'[0:v]')
    truth=read_signature(sources(),graph()+',')
    mae=np.abs(data-truth).mean((1,2))
    costs=np.stack([np.abs(data-np.roll(truth,s,axis=0)).mean((1,2)) for s in [-2,-1,0,1,2]])
    wrong=np.where(np.argmin(costs,axis=0)!=2)[0]
    print('MATCH',len(mae),float(mae.max()),wrong+FIRST,flush=True)
    assert mae.max()<3 and not len(wrong)
    ref=sf.read(TRACK,dtype='float32')[0]
    raw=sp.check_output([FF,'-v','error','-xerror','-i',str(file),'-vn','-ar','48000','-ac','2','-f','f32le','-'])
    pcm=np.frombuffer(raw,np.float32).reshape((-1,2))[:len(ref)]
    sync=[]
    for k in sorted(set(CUT_POINTS+[2830,2858,2859,2972])):
        pos=(k-FIRST)*2000
        a=ref[pos:pos+26000].mean(axis=1); b=pcm[pos:pos+26000].mean(axis=1)
        c=correlate(a,b,method='fft')
        peak=int(c.argmax()-len(b)+1)
        confidence=float(c.max()/np.linalg.norm(a)/np.linalg.norm(b))
        assert abs(peak)<=1 and confidence>.965,(k,peak,confidence)
        sync.append([k,peak,round(confidence,6)])
    rep=dict(file=NAME,frames=COUNT,source_4k=COUNT,new_views=len(ALTS),cuts=CUT_POINTS,
             compared_plates=COUNT,off_time=len(wrong),max_luma_mae=float(mae.max()),audio=sync,sha256=digest(file))
    (D/'master-check.json').write_text(json.dumps(rep,ensure_ascii=False,indent=2))
    print('PASS',len(sync),'sync points',NAME,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--blender',default=os.getenv('BLENDER',str(BUILD/'Blender.app/Contents/MacOS/Blender')))
    p.add_argument('--render',action='store_true')
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    if args.render:source_cameras(args.blender)
    elif args.check:prepare();examine(OUT/NAME)
    else:encode()
