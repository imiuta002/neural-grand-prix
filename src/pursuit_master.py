"""Grade both native 60 fps versions from the same 2,880 RGB exposures."""
from pathlib import Path
import json,os,argparse,subprocess as sp,math
from finish import FF,FP,probe,BUILD,OUT,CURVE,feed
from race import CARS,PASS
from negative_run import validate,digest
from pursuit_run import TOTAL,DIR,path,SAMPLES
FPS=60
NAME='AI大奖赛·48秒一镜到底4K60.mp4'
PAGE='穿越机·计时台.html'
D=BUILD/'pursuit-print'
TRACK=BUILD/'pursuit-audio/mix.wav'
RUSH=D/'timing.mp4'
CHAPTERS=[(1,'发车格 · 63 号'),(121,'五灯熄灭')]+[
 (round((PASS[i]-8)*FPS)+1,('争夺第一' if not i else '并排')+' · '+CARS[i]['name']) for i in reversed(range(12))
]+[(2821,'率先冲线')]
assert len(CHAPTERS)==15 and CHAPTERS[-2][0]==2581
def meta():
    txt=';FFMETADATA1\ntitle=AI 大奖赛 · 48 秒一镜到底\nartist=Neural Grand Prix\ncomposer=破风 · Late Apex\n'
    txt+='comment=13 台无人方程式赛车。连续 48 秒的等速虚拟穿越机摄影，60 帧/秒。赞助、赛果和能力设定均为影片创作。\n'
    for (f,title),(b,_) in zip(CHAPTERS,CHAPTERS[1:]+[(TOTAL+1,'')]):
        txt+=f'[CHAPTER]\nTIMEBASE=1/60000\nSTART={(f-1)*1000}\nEND={(b-1)*1000}\ntitle={title}\n'
    fn=D/'chapters.ffmeta'
    fn.write_text(txt)
    return str(fn)
def inspect(movie,hd):
    r=probe(str(movie))
    v=next(t for t in r['streams'] if t['codec_type']=='video')
    a=next(t for t in r['streams'] if t['codec_type']=='audio')
    assert v['nb_frames']==str(TOTAL) and v['avg_frame_rate']==v['r_frame_rate']=='60/1',v
    assert (v['width'],v['height'])==((1920,864) if hd else (3840,1728))
    assert v['codec_tag_string']==('avc1'if hd else 'hvc1') and v['pix_fmt']==('yuv420p'if hd else'yuv420p10le')
    assert v['color_space']==v['color_primaries']==v['color_transfer']=='bt709' and v['color_range']=='tv'
    assert v['duration']==a['duration']=='48.000000' and a['time_base']=='1/48000' and a['duration_ts']==2304000
    assert a['codec_name']=='aac' and int(a['sample_rate'])==48000 and a['channels']==2
    assert a['start_time']==v['start_time']=='0.000000'
    assert len(r['chapters'])==len(CHAPTERS)
    for c,(frame,title)in zip(r['chapters'],CHAPTERS):
        assert abs(float(c['start_time'])-(frame-1)/60)<.0006,(c,frame)
        assert c['tags']['title']==title
    assert r['chapters'][-1]['end_time']=='48.000000'
    return r
def graph():
    return CURVE+',format=rgb24'
def grade(w=3840):
    return f'scale={w}:{round(w*.45)}:in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,format='+('yuv420p10le' if w==3840 else 'yuv420p')
def spec(hd):
    args=['-map','[small]'if hd else'[big]','-map','1:a:0','-map_metadata','2','-map_chapters','2',
          '-force_key_frames',','.join(f'{(n-1)/60:.7f}'for n,title in CHAPTERS)]
    if hd:
        args+=['-c:v','libx264','-preset','slow','-crf','16.25','-threads','6','-g','48','-keyint_min','1',
               '-profile:v','high','-level:v','4.2','-maxrate','42M','-bufsize','72M','-pix_fmt','yuv420p']
    else:
        args+=['-c:v','libx265','-preset','slow','-crf','14.75','-tag:v','hvc1','-pix_fmt','yuv420p10le',
               '-x265-params','pools=8:frame-threads=3:keyint=90:min-keyint=1:open-gop=0:aq-mode=3:aq-strength=0.88:colorprim=bt709:transfer=bt709:colormatrix=bt709:vbv-maxrate=140000:vbv-bufsize=160000:level-idc=5.1:high-tier=1:log-level=error']
    return args+['-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
                 '-c:a','aac','-b:a','320k','-ar','48000','-movie_timescale','60000','-video_track_timescale','60000',
                 '-movflags','+faststart','-t','48']
def audio():
    info=probe(TRACK)['streams'][0]
    assert info['duration_ts']==2304000 and info['channels']==2 and info['sample_rate']=='48000'
def encode(stream,proof=False):
    D.mkdir(exist_ok=True,parents=True);audio()
    big=D/'take.working.mp4';small=D/'timing.working.mp4'
    cmd=[FF,'-nostdin','-hide_banner','-nostats','-loglevel','error','-xerror','-y','-filter_complex_threads','4',
         '-progress',str(D/'progress.txt')]
    source=D/'negatives'
    if not proof:
        if not source.exists() and not source.is_symlink():source.symlink_to('../pursuit-uhd',target_is_directory=True)
        assert source.resolve()==DIR.resolve()
        if not stream:assert all(validate(path(n),2) for n in range(1,TOTAL+1))
        if stream:cmd+=['-threads','5','-f','image2pipe','-framerate','60','-vcodec','png','-i','@negatives']
        else:cmd+=['-threads','5','-framerate','60','-start_number','1','-i',str(source/'%04d.png')]
    else:
        fn=D/'physical-test.ffconcat'
        ref=BUILD/'pursuit-real';picks=sorted(SAMPLES)
        txt='ffconcat version 1.0\n'
        for n,m in zip(picks,picks[1:]+[TOTAL+1]):
            txt+=f"file '../pursuit-real/{n:04d}.png'\noption framerate 60\nduration {(m-n)/60:.9f}\n"
        txt+=f"file '../pursuit-real/{picks[-1]:04d}.png'\noption framerate 60\n"
        fn.write_text(txt)
        cmd+=['-f','concat','-safe','0','-i',str(fn)]
    cmd+=['-i',str(TRACK),'-f','ffmetadata','-i',meta()]
    if proof:
        g='[0:v]fps=60,'+graph()+',scale=960:432:out_range=tv:out_color_matrix=bt709,setsar=1,format=yuv420p[small]'
        cfg=spec(True)
        cfg[cfg.index('slow')]='veryfast'
        preview=D/'timing-preview.mp4'
        sp.run(cmd+['-filter_complex',g]+cfg+[str(preview)],check=True)
        assert probe(preview)['streams'][0]['nb_frames']==str(TOTAL)
        print('PROOF',preview);return
    g='[0:v]'+graph()+',split=2[b][s];[b]'+grade()+'[big];[s]'+grade(1920)+'[small]'
    cmd+=['-filter_complex',g]+spec(False)+[str(big)]+spec(True)+[str(small)]
    if stream:feed(cmd,D,TOTAL,['negatives'])
    else:sp.run(cmd,check=True)
    for film,hd,out in [(big,False,OUT/NAME),(small,True,RUSH)]:
        info=inspect(film,hd)
        info['format']['filename']=out.name
        info['sha256']=digest(film)
        (D/('probe-hd.json'if hd else'probe-4k.json')).write_text(json.dumps(info,indent=1,ensure_ascii=False))
        print('TAKE',out.name,info['format']['size'],info['sha256'])
    OUT.mkdir(parents=True,exist_ok=True)
    big.replace(OUT/NAME);small.replace(RUSH)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--stream',action='store_true');parser.add_argument('--proof',action='store_true')
    opts=parser.parse_args()
    encode(opts.stream,opts.proof)
