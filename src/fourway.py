"""Four synchronized directors' feeds. A single 2x2 raster makes it possible
to change cameras without decoding, seeking or restarting the soundtrack."""
import json,base64,argparse,subprocess as sp,os,sys,hashlib
from pathlib import Path
from fractions import Fraction
from math import floor,cos,pi
import numpy as np
import soundfile as sf
from scipy.signal import correlate
from film import N,FRAMES,H,FPS,frame_name
from vision import CUTS,ANGLED
from race import coords,kph,clock
from finish import BUILD,OUT,FF,FP,probe,CURVE,HERE,SOUND
START=2710;END=2983;COUNT=END-START+1
CAMS=ANGLED
D=BUILD/'director';D.mkdir(parents=True,exist_ok=True)
VID='AI大奖赛·决胜弯四机位.mp4';PLAYER='决胜弯·导播台.html'
def layer(width=1920):
    height=round(width*.45)
    return CURVE+f',scale={width}:{height}:in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,format=yuv420p'
def sourceargs(preview):
    args=[]
    for c in CAMS:
        if preview:
            src=BUILD/c/'2858.png'
            if not src.exists() and c=='feature':src=BUILD/'sizzle-hd'/'2858.png'
            assert src.exists(),src
            args+=['-threads','2','-framerate','24','-loop','1','-i',str(src)]
        else:
            assert all((BUILD/c/frame_name(n)).is_file()for n in range(START,END+1)),c
            args+=['-threads','3','-framerate','24','-start_number',str(START),'-i',str(BUILD/c/'%04d.png')]
    return args
def audio():
    data,sr=sf.read(SOUND,start=(START-1)*2000,stop=END*2000)
    assert sr==48000 and data.shape==(COUNT*2000,2)
    data[:1200]*=np.sin(np.linspace(0.,pi/2,1200))[:,None]**2
    data[-3960:]*=np.cos(np.linspace(0.,pi/2,3960))[:,None]**2
    sf.write(D/'track.wav',data,sr,subtype='PCM_24')
    return data
def movie(dest,preview=False):
    dest.mkdir(exist_ok=True,parents=True)
    cols=['[a]','[b]','[c]','[d]']
    target=dest/VID
    tmp=D/'multiview-temp.mp4'
    w=864 if preview else 1920
    graph=';'.join(f'[{i}:v]'+layer(w)+out for i,out in enumerate(cols))
    graph+=';[a][b][c][d]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0:shortest=1[grid]'
    # Orange crosses one cut after white. Keep frame-level chapter cues.
    cmd=[FF,'-nostdin','-nostats','-hide_banner','-loglevel','error','-xerror','-y','-filter_complex_threads','5']
    ref=audio()
    cmd+=sourceargs(preview)+['-i',str(D/'track.wav'),'-filter_complex',graph,'-map','[grid]','-map','4:a:0','-map_metadata','-1']
    cmd+=['-c:v','libx264','-preset','ultrafast' if preview else 'slow','-crf','20' if preview else '15.5','-threads','9','-g','24','-keyint_min','1',
          '-pix_fmt','yuv420p','-profile:v','high','-level:v','5.1','-maxrate','112M','-bufsize','220M','-force_key_frames',
          ','.join(str((n-START)/24.) for n in (2710,2770,2791,2810,2820,2858,2893,2895,2906,2945,2948,2972,2978)),
          '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
          '-c:a','aac','-b:a','320k','-ar','48000','-movie_timescale','48000','-t',str(COUNT/24.),'-movflags','+faststart',
          '-metadata','title=AI 大奖赛 · 决胜弯四机位','-metadata','artist=Neural Grand Prix','-metadata','composer=破风 · Late Apex',
          '-metadata','comment=左上正片，右上直升机，左下看台，右下车载。四路画面同步，声音来自同一时间的正片。',str(tmp)]
    sp.run(cmd,check=True)
    info=probe(tmp)
    video,sound=info['streams'][:2]
    assert video['width']==w*2 and video['height']==round(w*.45)*2,(video['width'],video['height'])
    assert video['avg_frame_rate']=='24/1' and int(video['nb_frames'])==COUNT
    assert int(sound['sample_rate'])==48000 and int(sound['duration_ts'])==len(ref)
    if not preview:validate(tmp,ref)
    tmp.replace(target)
    print('Synchronized',target,round(target.stat().st_size/1e6,2),'MB')
def signature(args,filters,w,h):
    data=sp.check_output([FF,'-nostdin','-v','error','-nostats','-xerror','-filter_threads','3']+args+[
        '-an','-vf',filters+f'scale={w}:{h}:in_range=tv:out_range=full:flags=area,format=gray','-frames:v',str(COUNT),'-f','rawvideo','-'])
    return np.frombuffer(data,np.uint8).reshape(COUNT,h,w).astype(np.int16)
def validate(file,ref):
    # Compare every quadrant of every decoded exposure with a separate
    # decode of the specific Cycles render. Also look +/- 2 frames away.
    rows=[]
    dec=signature(['-threads','7','-i',str(file)],'',320,144)
    for i,c in enumerate(CAMS):
        args=['-threads','4','-framerate','24','-start_number',str(START),'-i',str(BUILD/c/'%04d.png')]
        truth=signature(args,layer()+',',160,72)
        y=72*(i//2);x=160*(i%2)
        quad=dec[:,y:y+72,x:x+160]
        err=np.abs(quad-truth).mean((1,2))
        offsets=np.stack([np.abs(quad-np.roll(truth,j,axis=0)).mean((1,2)) for j in (-2,-1,0,1,2)])
        wrong=np.where(np.argmin(offsets,axis=0)!=2)[0]
        print('MATCH',i,c,round(float(err.max()),3),len(wrong),flush=True)
        assert err.max()<3.2 and not len(wrong),(c,err.max(),wrong)
        rows.append(dict(camera=c,decoded=COUNT,frames_off=len(wrong),max_luma_mae=float(err.max())))
    pcm=np.frombuffer(sp.check_output([FF,'-v','error','-nostdin','-i',str(file),'-vn','-ar','48000','-ac','2','-f','f32le','-']),np.float32).reshape((-1,2))[:len(ref)]
    tests=[]
    for n in (2710,2752,2788,2820,2858,2859,2906,2948,2972,2978):
        k=min((n-START)*2000,len(ref)-20000)
        a=ref[k:k+20000].mean(axis=1);b=pcm[k:k+20000].mean(axis=1)
        c=correlate(a,b,method='fft');lag=int(np.argmax(c)-len(b)+1);confidence=float(c.max()/np.linalg.norm(a)/np.linalg.norm(b))
        assert abs(lag)<=1 and confidence>.97,(n,lag,confidence)
        tests.append((n,lag,confidence))
    (D/'sync.json').write_text(json.dumps(dict(first=START,last=END,video=rows,audio=tests),indent=2))
def keys():
    result=[]
    for n in range(START,END+1):
        t=FRAMES[n-1].t
        a=coords(H,clock(t))[0];b=coords(0,clock(t))[0]
        result.append([round((a-b)*100),round(kph(clock(t))),round(a*100)])
    assert result[2858-START][0]==0 and result[2857-START][0]<0<result[2859-START][0]
    assert result[2972-START][0]==1912
    return result
def build(dest):
    movie_file=dest/VID
    assert movie_file.exists()
    page=(HERE/'design/director.html').read_text()
    for key in ['race','num','body']:
        page=page.replace('@@'+key+'@@','data:font/woff2;base64,'+base64.b64encode((HERE/'broadcastfinal/fonts'/(key+'.woff2')).read_bytes()).decode())
    page=page.replace('@@EDL@@',json.dumps([e[:2] for e in CUTS],separators=(',',':')))
    page=page.replace('@@DATA@@',json.dumps(keys(),separators=(',',':')))
    from cut_index import media_index
    data=None if dest==D/'proof' else media_index(movie_file)
    if data:
        from local_cut import compatible_sources
        data['compatible']=compatible_sources(data['hash'])
    for name,path in [('CUT_STYLE','design/director_edit.css'),('CUT_ACTIONS','design/director_edit.html'),
                      ('CUT_ENGINE','src/cut_export.js'),('CUT_APP','src/director_edit.js')]:
        page=page.replace('@@'+name+'@@',(HERE/path).read_text())
    page=page.replace('@@MEDIA_INDEX@@',json.dumps(data,separators=(',',':')))
    from embedded_media import embed
    page=embed(page,movie_file).replace('  v.src=source;', '  v.ngpMovie=file;\n  v.src=source;')
    assert 'v.ngpMovie=file;' in page
    assert '@@' not in page
    tmp=dest/('.'+PLAYER+'.tmp')
    tmp.write_text(page);tmp.replace(dest/PLAYER)
    print('Director',dest/PLAYER,len(page))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--proof',action='store_true');p.add_argument('--video',action='store_true')
    p.add_argument('--page',action='store_true');p.add_argument('--validate',action='store_true')
    args=p.parse_args()
    dest=D/'proof' if args.proof else OUT
    if args.validate:validate(dest/VID,audio())
    else:
        if not args.page:movie(dest,args.proof)
        if not args.video:build(dest)
