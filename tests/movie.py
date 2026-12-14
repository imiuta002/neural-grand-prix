"""Decode every movie frame and audio sample. Verify viewability, cut points and mix sync."""
import sys,argparse,subprocess as sp,re,hashlib,os,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.signal import correlate,correlation_lags
import soundfile as sf
sys.path.insert(0,'src')
from finish import BUILD,OUT,FF,FP,MOVIES,check,probe,TITLES,F,SOUND,FEATURE,ORIGINAL,PLATES,CHAPTERS
from film import FRAMES,PORTRAITS,CUTS,outtime
def decode(path,name,n,workprint=False):
    settings=probe(path) if workprint else check(path,name,n)
    v=next(s for s in settings['streams'] if s['codec_type']=='video')
    a=next(s for s in settings['streams'] if s['codec_type']=='audio')
    print(name,v['codec_name'],v['width'],v['height'],v['duration'],a['codec_name'],flush=True)
    root=BUILD/'quality';root.mkdir(exist_ok=True,parents=True)
    report=dict(filename=path.name,codec=v['codec_name'],width=v['width'],height=v['height'],time_video=float(v['duration']),time_audio=float(a['duration']),nb_frames=int(v['nb_frames']),data_size=path.stat().st_size)
    assert abs(report['time_video']-n/24)<.01 and abs(report['time_audio']-n/24)<.024
    assert v['avg_frame_rate']=='24/1' and a['sample_rate']=='48000' and a['channels']==2
    assert int(v['nb_frames'])==n
    w,h=440,198
    base=[FF,'-nostdin','-hide_banner','-v','error','-xerror','-err_detect','explode','-threads','6','-i',str(path)]
    starts=[round(s*24)+1 for s,_ in TITLES if s*24<n]
    ends=starts[1:]+[n+1]
    refs=[min(b-1,(a+b)//2) for a,b in zip(starts,ends)]
    extra=[round(outtime(t)*24)+1 for t in [13.3,14.6,16,20,22.5,26,29,32,35,38,43,51,55,59.5]] if FEATURE else [321,355,386,482,542,626,698,770,842,914,1034,1226,1240,1290,1321,1362,1402,1427,1438,1440]
    picks=sorted(set(refs+[f for f in extra if f<=n]))
    sheet=Image.new('RGB',(w*4,(h+21)*((len(picks)+3)//4)),(13,18,19));pen=ImageDraw.Draw(sheet)
    samples=[];diffs=[];means=[];ic=0;zeros=[];dark=[]
    with sp.Popen(base+['-an','-sn','-dn','-vf',f'scale={w}:{h}:in_color_matrix=bt709:out_range=full:flags=area,format=rgb24','-vsync','0','-f','rawvideo','-'],stdout=sp.PIPE) as pipe:
        prev=None
        while True:
            raw=pipe.stdout.read(w*h*3)
            if not raw:break
            ic+=1
            assert len(raw)==w*h*3
            frame=np.frombuffer(raw,np.uint8).reshape((h,w,3))
            lum=float(frame.mean());means.append(lum)
            if lum<8:dark.append(ic)
            if prev is not None:
                diff=float(np.mean(np.abs(frame.astype(np.int16)-prev)))
                diffs.append(diff)
                if diff<.01:zeros.append(ic)
            prev=frame
            if ic in picks:
                j=picks.index(ic);x=j%4*w;y=j//4*(h+21)
                sheet.paste(Image.fromarray(frame),(x,y));pen.text((x+5,y+h+3),'%04d    %06.3f s'%(ic,(ic-1)/24),fill=(220,228,226))
            if ic in refs:
                samples.append((ic,frame))
        assert pipe.wait()==0,'FFmpeg error while decoding frames'
    assert ic==n
    report.update(frames_decoded=ic,black=dark,frozen=zeros,largest_frame_differences=sorted([[round(d,2),f+2] for f,d in enumerate(diffs)],reverse=True)[:35])
    report['cuts']={str(f):round(diffs[f-2],2) for f in starts if f>1}
    report['minimum_noncut_delta']=round(min(diffs),4)
    assert not zeros and all(t>=F-2 for t in dark),(zeros,dark)
    if n==F:
        assert min(report['cuts'].values())>5,report['cuts']
        if name!='clean':assert means[-1]<6
        else:assert means[-1]>18
    sheet.save(root/(name+'-review.jpg'),quality=94,subsampling=0)
    if n==F and not workprint:
        # Cross-check live pictures against independently reduced sources away from graphic overlays.
        mae={}
        for f,frame in samples:
            with Image.open(ORIGINAL/('%04d.png'%f)) as orig:
                img=orig.convert('RGB').resize((w,h),Image.Resampling.BOX)
            if name!='clean':
                with Image.open(PLATES/('%04d.png'%f)) as plate:
                    overlay=plate.convert('RGBA').resize((w,h),Image.Resampling.BOX)
                    img.paste(overlay,(0,0),overlay)
            # The light print curve in finish.py is deliberately absent in this independent comparison.
            mae[f]=round(float(np.mean(np.abs(np.asarray(img,np.float32)-frame))),2)
        report['reference_mae']=mae
        assert max(mae.values())<14,mae
    # Check several transients for zero drift against the stereo master, from grid to flag.
    raw=sp.check_output(base+['-map','0:a:0','-vn','-ar','48000','-ac','2','-f','f32le','-'])
    audio=np.frombuffer(raw,dtype='<f4').reshape((-1,2))
    ref,sr=sf.read(str(SOUND),dtype='float32')
    assert sr==48000 and abs(len(audio)-n*2000)<=1024
    report['aac_samples_per_channel']=len(audio)
    alignment=[]
    for at in sorted(set([max(0.,t+.1) for t,_ in TITLES]+[.07,1.35,6.18,9.8,13.,17.55,26,33.9,40.3,49.8,50.85,54.8,59.32]+[p.start+2 for p in PORTRAITS])):
        if at+.36>n/24:continue
        k=round(at*sr);x=audio[k:k+16384].mean(axis=1);y=ref[k:k+16384].mean(axis=1)
        r=correlate(x,y,mode='full',method='fft')
        m=np.argmax(r);lag=int(m-(len(y)-1));peak=float(r[m]/np.sqrt(np.sum(x*x)*np.sum(y*y)))
        alignment.append(dict(t=at,lag=lag,corr=round(peak,5)))
    report['sync']=alignment
    assert all(abs(c['lag'])<=2 and c['corr']>.97 for c in alignment),alignment
    # EBU R128 of decoded stereo audio, including AAC encoding overshoot.
    analysis=sp.run([FF,'-nostdin','-hide_banner','-v','info','-i',str(path),'-map','0:a:0','-af','ebur128=peak=true','-f','null','-'],stderr=sp.PIPE,check=True)
    summary=analysis.stderr.decode('utf8',errors='ignore').split('Summary:')[-1]
    report['integrated_lufs']=float(re.search(r'I:\s*([+-]?[\d.]+) LUFS',summary)[1])
    report['true_peak_dbtp']=float(re.search(r'Peak:\s*([+-]?[\d.]+) dBFS',summary)[1])
    if n==F:
        assert -15.5<report['integrated_lufs']<-13.5
        assert report['true_peak_dbtp']<-.4
    with path.open('rb') as fp:report['sha256']=hashlib.file_digest(fp,'sha256').hexdigest()
    (root/(name+'-report.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print(name,ic,'frames,',len(alignment),'sync checks,',report['integrated_lufs'],'LUFS,',report['true_peak_dbtp'],'dBTP',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',nargs='*');parser.add_argument('--clip',type=float);parser.add_argument('--path',type=Path)
    args=parser.parse_args()
    for mode in args.mode or list(MOVIES):
        if mode=='workprint':decode(args.path or BUILD/('全片样片.mp4' if FEATURE else '动态样片.mp4'),mode,F,True)
        else:decode(args.path or (BUILD/'clip' if args.clip else OUT)/MOVIES[mode],mode if not args.clip else mode,round(args.clip*24) if args.clip else F)
