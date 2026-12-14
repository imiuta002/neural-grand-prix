"""Compare both copies of the 25-second trailer with all 609 source frames.
The overlay is deliberately blank between the title and final standings.
Run after final sprint renders, or with --draft to check an early HD proof.
"""
from pathlib import Path
import argparse,json,sys,subprocess as sp
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from sprint import FR,TAKES,FPS,D,NAME,L
from finish import OUT,BUILD,FF,FP,CURVE,check
from negative_run import digest
from film import frame_name
W,H=320,144
def read(command):
    a=sp.check_output([FF,'-v','error','-nostdin','-xerror','-threads','4','-filter_complex_threads','5']+
        command+['-an','-sn','-dn','-frames:v',str(L),'-fps_mode','passthrough','-threads','2','-f','rawvideo','-'])
    return np.frombuffer(a,'uint8').reshape(L,H,W).astype(np.int16)
end=f'scale={W}:{H}:flags=area:out_range=full,format=gray'
def master(draft):
    root=BUILD/('sizzle-hd'if draft else'feature')
    assert len(FR)==len(set(FR))==L==609 and FR==sorted(FR)
    folder=D
    for i,k in enumerate(FR,1):
        assert (folder/'rgb'/frame_name(i)).resolve()==(root/frame_name(k)).resolve()
        graphic=k if k<=94 or k>=3050 else 100
        assert (folder/'art'/frame_name(i)).resolve()==(BUILD/'fg'/frame_name(graphic)).resolve()
    cmd=[]
    for d in ('rgb','art'):
        cmd+=['-framerate','24','-threads','4','-start_number','1','-i',str(folder/d/'%04d.png')]
    w,h=(1920,864)if draft else(3840,1728)
    m='[0:v]'+CURVE+',format=rgb24[img];'
    m+=('[1:v]scale=1920:864:flags=lanczos,format=rgba[sm];[img][sm]' if draft else '[img][1:v]')
    m+='overlay=format=rgb:alpha=straight:shortest=1,'
    m+=f'scale={w}:{h}:in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,format='
    m+=('yuv420p'if draft else'yuv420p10le')+','+end+'[out]'
    return read(cmd+['-filter_complex',m,'-map','[out]'])
def match(ref,small):
    file=OUT/(NAME+('.mp4' if small else '·4K.mp4'))
    info=check(file,'hd' if small else '4k',L)
    decoded=read(['-i',str(file),'-filter_complex','[0:v]'+end+'[o]','-map','[o]'])
    diff=np.stack([np.abs(decoded-np.roll(ref,j,axis=0)).mean(axis=(1,2))for j in (-2,-1,0,1,2)])
    errors=diff[2]
    mistaken=(np.flatnonzero(diff.argmin(axis=0)!=2)+1).tolist()
    exact=(np.max(diff[2]-np.min(diff,axis=0)))
    p=json.loads(sp.check_output([FP,'-v','error','-select_streams','v:0',
        '-show_entries','stream=time_base:packet=pts,flags','-of','json',str(file)]))
    from fractions import Fraction
    base=Fraction(p['streams'][0]['time_base'])
    pts=[(int(q['pts'])*base*FPS,'K' in q['flags']) for q in p['packets']]
    assert [n for n,key in sorted(pts)]==list(range(L))
    keys={int(n)+1 for n,key in pts if key}
    assert all(FR.index(a)+1 in keys for a,b in TAKES)
    result=dict(filename=file.name,sha256=digest(file),exposures=L,source_frames=FR,
        mean_mae=float(errors.mean()),max_mae=float(errors.max()),worst=int(errors.argmax()+1),
        not_nearest=mistaken,peak_neighbour_advantage=float(exact),keys=sorted(keys))
    print(file.name, len(decoded),'frames',round(errors.max(),4),'MAE peak at',int(errors.argmax()+1),
          'mismatches',mistaken[:15],'advantage',round(exact,4),flush=True)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--draft',action='store_true')
    args=p.parse_args()
    basis=master(args.draft)
    reports=[match(basis,True)]
    if not args.draft:reports.append(match(basis,False))
    dest=D/'draft-measurements.json' if args.draft else BUILD/'quality/sprint-frames.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(reports,ensure_ascii=False,indent=1))
    for rep in reports:
        assert rep['max_mae']<2.15 and not rep['not_nearest']
    print('PASS 25-second cut',len(reports),'formats, all 13 shot boundaries')
