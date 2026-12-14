"""Finish the studio featurette and build its self-contained 4K inspection desk."""
import argparse,json,os,sys,subprocess as sp,base64,hashlib,shutil
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import correlate
from finish import HERE,BUILD,OUT,FF,FP,probe
from sprint import stem_stats
D=BUILD/'mechanics'
TITLE='AI大奖赛·前轮拆解4K.mp4'
PAGE='05号·拆解台.html'
LEN=375
def urifile(path,mime):
    return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode()
def paper(dest,src):
    assert src.is_file()
    html=(HERE/'design/bench.html').read_text()
    template=(HERE/'design/director.html').read_text()
    css=template.split('<style>',1)[1].split('</style>',1)[0]
    audio=template.split('<button class="tool" id="loop"',1)[1].split('</div>',1)[0]
    transport=template.split('<button class="tool" id="play"',1)[1].split('</div>',1)[0]
    brand=template.split('<div class="logo">',1)[1].split('</div>',1)[0]
    html=html.replace('@@BASE@@',css).replace('@@IDENTITY@@',brand)
    html=html.replace('@@PLAY@@','<button class="tool" id="play"'+transport)
    html=html.replace('@@AUDIO@@','<button class="tool" id="loop"'+audio)
    for typ in ['num','race','body']:
        html=html.replace('@@'+typ+'@@',urifile(HERE/'broadcastfinal/fonts'/(typ+'.woff2'),'font/woff2'))
    rows=json.loads((D/'positions.json').read_text())
    assert len(rows)==LEN and all(a['f']==i for i,a in enumerate(rows,1))
    html=html.replace('@@TRACK@@',json.dumps(rows,separators=(',',':')))
    html=html.replace('@@DRAW@@',(HERE/'src/mech_labels.mjs').read_text().replace('export function graphics','function graphics'))
    from orbit_program import page
    html=html.replace('@@VISUAL@@',base64.b64encode(page().encode('utf8')).decode('ascii'))
    assert '@@' not in html.replace('@@VIDEO@@','')
    dest.mkdir(parents=True,exist_ok=True)
    tmp=dest/('.'+PAGE+'.part')
    from embedded_media import embed
    tmp.write_text(embed(html,src))
    tmp.replace(dest/PAGE)
    print('BENCH',dest/PAGE,round((dest/PAGE).stat().st_size/1e6,3),'MB',flush=True)
def feed(proof,clean):
    rgb=D/('proxy' if proof else 'raw')
    for folder in ([rgb] if clean else [rgb,D/'type']):
        assert all((folder/f'{i:04d}.png').exists() for i in range(1,LEN+1)),folder
    cmd=[]
    for folder in ([rgb] if clean else [rgb,D/'type']):
        cmd+=['-framerate','24','-threads','4','-start_number','1','-i',str(folder/'%04d.png')]
    w,h=(960,432) if proof else (3840,1728)
    curve=f'scale={w}:{h}:in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,format=yuv420p'
    if clean:graph='[0:v]'+curve+'[film]'
    else:
        first='[1:v]scale=960:432:flags=lanczos[mark];[0:v][mark]' if proof else '[0:v][1:v]'
        graph=first+'overlay=alpha=straight:format=rgb:shortest=1,'+curve+'[film]'
    return cmd,graph
def validate(file,proof,clean):
    meta=probe(file)
    v,a=meta['streams'][:2]
    assert int(v['nb_frames'])==LEN and v['avg_frame_rate']=='24/1'
    assert a['codec_name']=='aac' and int(a['duration_ts'])==LEN*2000 and int(a['sample_rate'])==48000
    assert v['codec_name']=='h264' and v['width']==(960 if proof else 3840) and v['height']==(432 if proof else 1728)
    assert v['color_space']==v['color_transfer']==v['color_primaries']=='bt709'
    base=[FF,'-nostdin','-hide_banner','-loglevel','error','-xerror','-filter_complex_threads','4']
    def luma(args,graph):
        end='scale=240:108:in_range=tv:out_range=full:flags=area,format=gray[o]'
        cmd=base+args+['-filter_complex',graph+end,'-map','[o]','-an','-frames:v',str(LEN),'-threads','1','-f','rawvideo','-']
        return np.frombuffer(sp.check_output(cmd),np.uint8).reshape((LEN,108,240)).astype(np.int16)
    dec=luma(['-threads','5','-i',str(file)],'[0:v]')
    inputs,graph=feed(proof,clean)
    raw=luma(inputs,graph+';[film]')
    err=np.abs(dec-raw).mean((1,2))
    offsets=np.array([np.abs(dec-np.roll(raw,j,axis=0)).mean((1,2))for j in range(-2,3)])
    assert err.max()<2.9 and (err-offsets.min(0)).max()<.08,(float(err.max()),np.argsort(err-offsets.min(0))[-8:])
    assert dec.mean((1,2)).min()>11.
    pcm=np.frombuffer(sp.check_output(base+['-i',str(file),'-vn','-ar','48000','-ac','2','-f','f32le','-']),np.float32).reshape((-1,2))[:LEN*2000]
    ref,sr=sf.read(D/'studio.wav',dtype='float32')
    assert ref.shape==pcm.shape and sr==48000
    beats=[]
    for key in [1,28,59,92,148,171,215,262,285,317,335,363]:
        s=(key-1)*2000
        x=ref[s:s+24000].mean(1);y=pcm[s:s+24000].mean(1)
        score=correlate(x,y,method='fft')
        lag=int(np.argmax(score)-len(y)+1);corr=float(score.max()/np.linalg.norm(x)/np.linalg.norm(y))
        assert abs(lag)<=1 and corr>.97,(key,lag,corr)
        beats.append((key,lag,corr))
    tag=('proof-' if proof else '')+('desk' if clean else 'film')
    meter=stem_stats(file)
    assert -15.7<meter['i']<-13.9 and meter['tp']<-1.4
    report=dict(frames=LEN,width=v['width'],height=v['height'],luma_max=float(err.max()),nearby_error=float((err-offsets.min(0)).max()),sync=beats,meter=meter)
    (D/(tag+'-check.json')).write_text(json.dumps(report,indent=2))
    print('MATCH',tag,LEN,round(float(err.max()),3),len(beats),'zero-offset controls',meter,flush=True)
def movie(dest,proof,clean):
    name='inspect.mp4' if clean else TITLE
    dest.mkdir(parents=True,exist_ok=True)
    tmp=dest/('.'+name+'.partial.mp4')
    frames,graph=feed(proof,clean)
    audio_input='1:a' if clean else '2:a'
    starts=[1,29,48,72,82,96,108,128,153,179,211,225,240,265,287,304,327,348,364]
    cmd=[FF,'-y','-nostdin','-nostats','-hide_banner','-loglevel','error','-xerror','-filter_complex_threads','5']
    cmd+=frames+['-i',str(D/'studio.wav'),'-filter_complex',graph,'-map','[film]','-map',audio_input,'-map_metadata','-1']
    cmd+=['-c:v','libx264','-crf','17.0' if clean else '14.5','-threads','9','-g','10' if clean else '32','-keyint_min','1',
          '-force_key_frames',','.join(str((n-1)/24)for n in starts),'-pix_fmt','yuv420p','-profile:v','high','-level:v','5.1',
          '-preset','veryfast' if proof else 'slow','-maxrate','90M','-bufsize','165M','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
          '-color_range','tv','-c:a','aac','-b:a','320k','-ar','48000','-t',str(LEN/24),'-movie_timescale','48000','-movflags','+faststart',
          '-metadata','title=AI 大奖赛 · 05 号前轮拆解','-metadata','artist=NEURAL GRAND PRIX','-metadata','composer=破风 · Late Apex',
          '-metadata','comment=GPT-5 左前轮组，三维分解展示。位置和间距为展示效果做了调整。',str(tmp)]
    sp.run(cmd,check=True)
    validate(tmp,proof,clean)
    tmp.replace(dest/name)
    print('SAVED',dest/name,(dest/name).stat().st_size,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--proof',action='store_true')
    p.add_argument('--page',action='store_true')
    p.add_argument('--clean',action='store_true')
    p.add_argument('--film',action='store_true')
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    folder=D/'proof' if args.proof else D
    screen=D/'proof' if args.proof else OUT
    if args.check:
        validate(folder/'inspect.mp4',args.proof,True)
        validate(screen/TITLE,args.proof,False)
    else:
        if not args.page:
            if not args.film:movie(folder,args.proof,True)
            if not args.clean:movie(screen,args.proof,False)
        if not args.film:paper(screen,folder/'inspect.mp4')
