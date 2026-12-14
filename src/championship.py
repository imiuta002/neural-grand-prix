"""Copy two edit-aligned sequences from the H.264 master. Re-encode only
the sound, starting at the exact 48 kHz sample of each opening shot.
"""
from pathlib import Path
import subprocess as sp
import json,hashlib,argparse,tempfile
import numpy as np
import soundfile as sf
from scipy.signal import correlate
from film import N,FPS,CUTS,CHASE,CLEAR,LEVEL
from finish import FF,BUILD,OUT,MOVIES,SOUND,probe
# The last aircraft now enters earlier. A forced intra frame preserves
# the original 526-frame short, including its 11-second reference mark.
IN=2565
LENGTH=N-IN
NAME='AI大奖赛·22秒夺冠.mp4'
assert IN==2565 and LENGTH==526
GRID=next(k for k,name in CUTS if name=='Diffuser • 63')
END=next(k for k,name in CUTS if name.startswith('GPT-4 • 1/36'))
START_NAME='AI大奖赛·熄灯发车.mp4'
assert GRID==325 and END==607
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def validate(path,master,first=IN,last=N,name=NAME):
    length=last-first
    meta=probe(path)
    video=meta['streams'][0];audio=meta['streams'][1]
    assert int(video['nb_frames'])==length and video['avg_frame_rate']=='24/1'
    assert video['codec_name']=='h264' and not meta['chapters']
    assert int(audio['duration_ts'])==length*2000 and audio['sample_rate']=='48000'
    assert audio['channels']==2 and video['width']==1920 and video['height']==864
    # Compare hashes of every decoded YUV frame, not just stream duration.
    dec=[FF,'-nostdin','-v','error','-xerror','-threads','5']
    def hashes(f,seek):
        raw=sp.check_output(dec+(['-ss',str(first/FPS)] if seek else [])+['-i',str(f),'-an','-sn','-dn','-frames:v',str(length),
                    '-fps_mode','passthrough','-pix_fmt','yuv420p','-f','framemd5','-']).decode()
        return [line.split(',')[-1].strip() for line in raw.splitlines() if not line.startswith('#')]
    dst=hashes(path,False);source=hashes(master,True)
    assert len(dst)==length and dst==source
    ref,sr=sf.read(str(SOUND),dtype='float32',start=first*2000,stop=last*2000)
    x=sp.check_output(dec+['-i',str(path),'-vn','-ar','48000','-ac','2','-f','f32le','-'])
    mix=np.frombuffer(x,np.float32).reshape((-1,2))[:len(ref)]
    assert mix.shape==ref.shape and sr==48000
    align=[]
    offsets=[2400,49000,193000,365000,520000,586000,805000,981000] if first==IN else [2400,56000,116000,175000,201000,288000,391000,505000]
    for k in offsets:
        a=ref[k:k+26214].mean(axis=1);b=mix[k:k+26214].mean(axis=1)
        c=correlate(a,b,method='fft')
        lag=int(np.argmax(c)-(len(a)-1))
        val=float(np.max(c)/(np.linalg.norm(a)*np.linalg.norm(b)))
        assert abs(lag)<=1 and val>.98,(k,lag,val)
        align.append([k,lag,round(val,6)])
    report=dict(file=name,sha256=sha(path),width=video['width'],height=video['height'],decoded=len(dst),
        clip_seconds=length/FPS,match_to_master=True,first=first+1,last=last,alignment=align)
    if first==IN:report.update(duel=(CHASE-IN)/FPS,level=(LEVEL-IN)/FPS,clear=(CLEAR-IN)/FPS)
    else:report.update(lights_out=(421-first)/FPS,launch=(427-first)/FPS,first_pass=(591-first)/FPS)
    return report
def start(out,source=None):
    master=source or out/MOVIES['hd']
    dest=out/START_NAME
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out,prefix='.launch-') as work:
        tmp=Path(work)/'launch.mp4'
        video=Path(work)/'picture.mp4'
        common=[FF,'-v','error','-y','-nostdin','-xerror']
        # A frame-counted intermediate preserves B-frames, including the last
        # two display frames before the edit to the red car.
        sp.run(common+['-ss',str(GRID/FPS),'-i',str(master),'-map','0:v:0','-map_metadata','-1',
               '-map_chapters','-1','-c:v','copy','-frames:v',str(END-GRID),str(video)],check=True)
        sp.run(common+['-i',str(video),'-ss',str(GRID/FPS),'-i',str(SOUND),'-map','0:v:0','-map','1:a:0',
               '-map_metadata','-1','-map_chapters','-1','-c:v','copy','-af',
               f'afade=t=in:ss=0:ns=960,afade=t=out:ss={(END-GRID)*2000-3840}:ns=3840',
               '-c:a','aac','-b:a','320k','-ar','48000','-movie_timescale','48000',
               '-metadata','title=AI 大奖赛 · 熄灯发车','-metadata','composer=破风 · Late Apex',
               '-metadata','comment=虚构无人方程式竞赛。63 号的 66.0 分和赛果为剧情设定。',
               '-movflags','+faststart','-t',str((END-GRID)/FPS),str(tmp)],check=True)
        report=validate(tmp,master,GRID,END,START_NAME)
        tmp.replace(dest)
    folder=BUILD/'quality';folder.mkdir(exist_ok=True,parents=True)
    (folder/'launch-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Launch matched',report['decoded'],'frames, 8 audio sync points checked.',dest)
def encode(out):
    hd=out/MOVIES['hd'];dest=out/NAME;tmp=out/('.'+NAME+'.working.mp4')
    cmd=[FF,'-v','error','-y','-nostdin','-xerror','-ss',str(IN/FPS),'-i',str(hd),
        '-ss',str(IN/FPS),'-i',str(SOUND),'-map','0:v:0','-map','1:a:0','-map_metadata','-1','-map_chapters','-1',
        '-c:v','copy','-af','afade=t=in:ss=0:ns=960','-c:a','aac','-b:a','320k','-ar','48000',
        '-metadata','title=AI 大奖赛 · 22 秒夺冠','-metadata','composer=破风 · Late Apex',
        '-metadata','comment=虚构无人方程式竞赛。63 号的 66.0 分和夺冠为剧情设定。',
        '-movie_timescale','48000','-movflags','+faststart','-t',f'{LENGTH/FPS:.6f}',str(tmp)]
    sp.run(cmd,check=True)
    report=validate(tmp,hd)
    tmp.replace(dest)
    folder=BUILD/'quality';folder.mkdir(exist_ok=True,parents=True)
    (folder/'duel-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Final 526 frames matched, 8 audio sync points checked.',dest)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--launch-only',action='store_true')
    parser.add_argument('--source',type=Path,help='Alternative H.264 source for a launch proof')
    args=parser.parse_args()
    if not args.launch_only:encode(args.out)
    start(args.out,args.source)
