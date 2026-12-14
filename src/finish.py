"""Conform the native 4K frames and timing plates. Run from the project root."""
from pathlib import Path
import argparse,os,sys,subprocess as sp,struct,json,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from camera import TITLES as FIRST_TITLES
from math import ceil
from film import POSITION_CHANGES,N,TITLES as MAIN_TITLES,DURATION,outtime,PORTRAITS,CARS
from race import FPS,SECONDS
HERE=Path(__file__).resolve().parents[1]
BUILD=HERE/'build'
OUT=Path(os.getenv('OUTDIR',str(HERE.parent if HERE.name=='制作工程' else HERE.parent/'output'/'AI大奖赛·赛道特别版'))).resolve()
MOVIES={'hd':'AI大奖赛·高清.mp4','4k':'AI大奖赛·4K.mp4','clean':'AI大奖赛·4K无字幕.mp4'}
BASE_CHAPTERS=[(0,'历代赛车'),(6,'63 号 · 末位发车'),(10,'熄灯起跑'),(19,'穿过车群'),(27.5,'车载视角'),(36,'进攻前排'),(44.5,'追击 Claude'),(50,'争夺第一'),(54,'冲线')]
FEATURE=os.getenv('REEL','feature')!='initial'
F=N if FEATURE else FPS*SECONDS
TITLES=MAIN_TITLES if FEATURE else FIRST_TITLES
SOUND=BUILD/(os.getenv('SOUND_DIR','audiofinal') if FEATURE else 'audio')/'mix.wav'
ORIGINAL=BUILD/('feature' if FEATURE else 'negatives')
PLATES=BUILD/('graphicsfinal' if FEATURE else 'graphics')
CHAPTERS=BASE_CHAPTERS
if FEATURE:
    cross=next(st for st,name in MAIN_TITLES if name=='The cutback')
    CHAPTERS=sorted([(0,'开场 · 机械进化'),(281/FPS,'末排的 63 号'),(outtime(10),'五灯熄灭'),*[(p.start,p.name+' · '+CARS[p.car]['number']+' 号') for p in PORTRAITS],(cross,'63 号驶出尾流'),((POSITION_CHANGES[-1]-1)/FPS,'抢到第一'),(outtime(54),'冲线'),(outtime(58),'冠军')])
    CHAPTERS=sorted(CHAPTERS+[((n-1)/FPS,title) for n,title in [
        (224,'轮组 · 固定卡钳'),(326,'63 号 · 尾部特写'),(945,'直道 · 观众席'),
        (1348,'直升机 · 看台大弯'),(2240,'14 号 · 重刹'),(2324,'弯道 · 看台长焦'),
        (2530,'直升机 · 追击领跑车')]])
def conform_tree():
    if not FEATURE:return BUILD
    path=BUILD/'conform';path.mkdir(exist_ok=True,parents=True)
    for name,folder in [('negatives',ORIGINAL),('graphics',PLATES)]:
        dest=path/name
        if not dest.exists() and not dest.is_symlink():dest.symlink_to('../'+folder.name,target_is_directory=True)
        if dest.resolve()!=folder.resolve():raise ValueError('Unexpected conform path '+str(dest))
    return path
FF=os.getenv('FFMPEG','ffmpeg')
FP=os.getenv('FFPROBE','ffprobe')
# The native render already has AgX, fog glow and mist. A mild display curve here
# opens the mid/high range for the silver livery and keeps shaded rubber visible.
CURVE="curves=master='0/0.005 0.125/0.115 0.40/0.407 0.68/0.718 0.90/0.924 1/1'"
def precheck(root,n,overlay=True,original=True):
    for d,mode in ([('negatives',2)] if original else [])+([('graphics',6)] if overlay else []):
        invalid=[]
        for i in range(1,n+1):
            p=root/d/f'{i:04d}.png'
            try:
                with p.open('rb') as f:
                    head=f.read(26);f.seek(-12,2);end=f.read()
                assert head[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB',head[16:26])==(3840,1728,8,mode)
                assert end[4:8]==b'IEND'
            except (AssertionError,OSError,struct.error):invalid.append(i)
        if invalid:raise ValueError(f'{d}: missing / damaged {len(invalid)} frames. Examples {invalid[:10]}')
def metadata(root,mode,proof):
    title='AI 大奖赛 · 赛道特别版  /  NEURAL GRAND PRIX'
    text=';FFMETADATA1\ntitle='+title+('\n' if mode!='clean' else ' | 无字幕版\n')
    text+='artist=Neural Grand Prix\ncomposer=破风 · Late Apex\ncomment=原创无人方程式短片。63 号综合分 66.0、赞助与比赛结果均为剧情设定。其余九款综合分沿用 2026-12-12 的公开指数。\n'
    if not proof:
        for (a,t),(b,_) in zip(CHAPTERS,CHAPTERS[1:]+[(F/FPS,'')]):
            text+=f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={ceil(1000*a-1e-6)}\nEND={ceil(1000*b-1e-6)}\ntitle={t}\n'
    path=root/('chapters-'+mode+'.ffmeta')
    path.write_text(text)
    return str(path)
def probe(file):
    return json.loads(sp.check_output([FP,'-v','error','-show_streams','-show_format','-show_chapters','-of','json',str(file)]))
def check(file,mode,n):
    info=probe(file)
    video=next(i for i in info['streams'] if i['codec_type']=='video')
    audio=next(i for i in info['streams'] if i['codec_type']=='audio')
    assert video['width']==(1920 if mode=='hd' else 3840) and video['height']==(864 if mode=='hd' else 1728)
    assert int(video['nb_frames'])==n and video['avg_frame_rate']=='24/1'
    assert abs(float(video['duration'])-n/24)<.002 and abs(float(audio['duration'])-n/24)<.025
    assert audio['channels']==2 and audio['sample_rate']=='48000' and audio['codec_name']=='aac'
    assert audio['time_base']=='1/48000' and int(audio['duration_ts'])==n*2000, audio
    assert video['color_space']==video['color_transfer']==video['color_primaries']=='bt709'
    assert video['codec_tag_string']==('avc1' if mode=='hd' else 'hvc1')
    assert video['pix_fmt']==('yuv420p' if mode=='hd' else 'yuv420p10le')
    if n==F:
        assert len(info['chapters'])==len(CHAPTERS)
        for marker,(at,label) in zip(info['chapters'],CHAPTERS):
            assert abs(float(marker['start_time'])-at)<.002 and marker['tags']['title']==label
            if FEATURE and label=='抢到第一':
                assert int(float(marker['start_time'])*FPS)+1==POSITION_CHANGES[-1]
        assert abs(float(info['chapters'][-1]['end_time'])-n/24)<.004
    return info
def feed(cmd,root,n,inputs):
    """Feed isolated RGB and RGBA pipes in order. Late render frames cannot truncate the movie."""
    ends={d:os.pipe() for d in inputs}
    cmd=[f'pipe:{ends[x[1:]][0]}' if x.startswith('@') else x for x in cmd]
    try:
        process=sp.Popen(cmd,pass_fds=tuple(p[0] for p in ends.values()),stdin=sp.DEVNULL)
    except BaseException:
        for r,w in ends.values():os.close(r);os.close(w)
        raise
    for r,w in ends.values():os.close(r)
    abort_after=int(os.getenv('INPUT_TIMEOUT','28800'))
    def write(d):
        with os.fdopen(ends[d][1],'wb') as sink:
            for frame in range(1,n+1):
                pic=root/d/f'{frame:04d}.png'
                t0=time.monotonic()
                while not pic.is_file():
                    if process.poll() is not None:raise RuntimeError('FFmpeg ended early')
                    if time.monotonic()-t0>abort_after:raise TimeoutError(f'Still waiting for {pic}')
                    time.sleep(2)
                data=pic.read_bytes()
                typ=2 if d=='negatives' else 6
                assert data[-8:-4]==b'IEND' and struct.unpack('>IIBB',data[16:26])==(3840,1728,8,typ),pic
                sink.write(data)
                if frame%48==0 or frame==n:print('Input',d,frame,'/',n,flush=True)
    with process,ThreadPoolExecutor(max_workers=len(ends)) as executor:
        pending=[executor.submit(write,d) for d in inputs]
        try:
            for job in as_completed(pending):job.result()
            if process.wait()!=0:raise RuntimeError('FFmpeg failed while streaming')
        except BaseException:
            if process.poll() is None:process.kill()
            raise
def encode(mode,root,out,n,proof=False,stream=False,picture=None):
    start=time.time();out.mkdir(exist_ok=True,parents=True)
    clean=mode=='clean';hd=mode=='hd'
    fn=out/MOVIES[mode];tmp=out/('.'+fn.stem+'.work.mp4')
    inp=['-thread_queue_size','16','-threads','4','-framerate','24','-start_number','1']
    cmd=[FF,'-nostdin','-hide_banner','-xerror','-loglevel','warning','-y','-filter_complex_threads','5','-stats_period','12','-progress',str(root/f'progress-{mode}.txt')]
    inputs=['negatives'] if clean else ['negatives','graphics']
    for d in inputs:
        if picture and d=='negatives':
            cmd+=['-threads','5','-i',str(picture)]
        elif stream:
            cmd+=['-thread_queue_size','12','-threads','4','-framerate','24','-f','image2pipe','-vcodec','png','-i','@'+d]
        else:cmd+=inp+['-i',str(root/d/'%04d.png')]
    au=1 if clean else 2
    cmd+=['-i',str(SOUND),'-f','ffmetadata','-i',metadata(root,mode,proof or n!=F)]
    # An exported clean master already has the picture finishing curve.
    pipeline="[0:v]"+("scale=in_color_matrix=bt709:in_range=tv:out_range=full:flags=lanczos+accurate_rnd+full_chroma_int" if picture else CURVE)+",format=rgb24"
    if not clean:pipeline+="[base];[base][1:v]overlay=format=rgb:alpha=straight:shortest=1"
    dims='1920:864' if hd else '3840:1728'
    pipeline+=f',scale={dims}:in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,format='
    pipeline+=('yuv420p' if hd else 'yuv420p10le')+'[v]'
    cmd+=['-filter_complex',pipeline,'-map','[v]','-map',str(au)+':a:0','-map_metadata',str(au+1),'-map_chapters',str(au+1)]
    if not proof:cmd+=['-force_key_frames',','.join(str(t) for t in sorted({t for t,_ in TITLES}|({2565/FPS} if FEATURE else set())))]
    if hd:
        cmd+=['-c:v','libx264','-threads','9','-preset','slow','-crf','15.5','-profile:v','high','-level:v','4.1','-pix_fmt','yuv420p','-maxrate','38M','-bufsize','76M','-g','48','-keyint_min','1']
    else:
        cmd+=['-c:v','libx265','-preset',os.getenv('PRESET','slow'),'-crf','15.5','-tag:v','hvc1','-pix_fmt','yuv420p10le',
              '-x265-params','pools=9:frame-threads=3:keyint=48:min-keyint=1:open-gop=0:repeat-headers=0:aq-mode=3:aq-strength=0.88:colorprim=bt709:transfer=bt709:colormatrix=bt709:log-level=error']
    cmd+=['-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-c:a','aac','-b:a','320k','-ar','48000','-movflags','+faststart','-movie_timescale','48000','-t',f'{n/24:.6f}',str(tmp)]
    print('Conforming',mode,n,'frames',flush=True)
    if stream:feed(cmd,root,n,inputs)
    else:sp.run(cmd,check=True)
    info=check(tmp,mode,n)
    tmp.replace(fn)
    info['format']['filename']=fn.name
    ((BUILD if not proof and n==F else root)/f'probe-{mode}.json').write_text(json.dumps(info,indent=2,ensure_ascii=False))
    print(fn,round(fn.stat().st_size/1e6,1),'MB',round(time.time()-start,2),'s',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--proof',action='store_true',help='Encode the one-frame-per-shot integration test only')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--clip',type=float,help='Encode the first N seconds in build/clip/')
    parser.add_argument('--stream',action='store_true',help='Accept frames as they become available')
    parser.add_argument('--picture',type=Path,help='Reapply graphics directly to the already graded 4K clean master')
    parser.add_argument('mode',nargs='*')
    a=parser.parse_args()
    modes=a.mode or (['hd','4k'] if a.picture else list(MOVIES))
    assert set(modes)<=set(MOVIES)
    root=BUILD/('feature-proof' if FEATURE else 'proof') if a.proof else conform_tree()
    out=a.out or (BUILD/'retitled' if a.picture else root/'encodes' if a.proof else BUILD/'clip' if a.clip else OUT)
    n=len(TITLES) if a.proof else F
    if a.clip:
        assert not a.proof and 0<a.clip<=F/FPS
        n=round(a.clip*24)
    if a.picture:
        assert FEATURE and not a.stream and 'clean' not in modes
        info=probe(a.picture)
        src=next(s for s in info['streams'] if s['codec_type']=='video')
        assert src['width']==3840 and src['height']==1728 and src['avg_frame_rate']=='24/1'
        assert int(src['nb_frames'])==(n if a.proof else F)
        assert all((out/MOVIES[m]).resolve()!=a.picture.resolve() for m in modes)
    if not a.stream:precheck(root,n,set(modes)!={'clean'},not a.picture)
    for m in modes:encode(m,root,out,n,a.proof,a.stream,a.picture)
