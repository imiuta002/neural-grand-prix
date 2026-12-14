"""Read the chase back from an encoded movie. Check the identity of every
frame against its two neighbouring exposures and recognise the order shown
on the rendered timing tower separately from the camera projection test.
"""
from pathlib import Path
import sys,json,argparse,subprocess as sp
import numpy as np
from PIL import Image
sys.path.insert(0,'src')
from film import CHASE,LEVEL,CLEAR,N,FPS,frame_name
from finish import FF,BUILD,ORIGINAL,OUT,MOVIES,probe
from championship import NAME,IN
W=600;H=270
D=CLEAR-CHASE
def block(path,rect=(0,0,W,H)):
    with Image.open(path) as im:
        small=im.convert('RGB').resize((W,H),Image.Resampling.BOX)
    return np.array(small.crop(rect),dtype=np.float32)
def sequence(path,first):
    cmd=[FF,'-v','error','-nostdin','-xerror','-threads','5','-ss','%.8f'%((CHASE-first)/FPS),
       '-i',str(path),'-frames:v',str(D),'-an','-sn','-dn','-vf',
       f'scale={W}:{H}:in_color_matrix=bt709:out_range=full:flags=area,format=rgb24',
       '-fps_mode','passthrough','-f','rawvideo','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as proc:
        for j in range(D):
            data=proc.stdout.read(W*H*3)
            assert len(data)==W*H*3
            yield np.frombuffer(data,np.uint8).reshape(H,W,3).astype(np.float32)
        assert not proc.stdout.read(1) and proc.wait()==0
def evaluate(mode,path,rough):
    info=probe(path)
    n=int(info['streams'][0]['nb_frames']);assert n in (N,N-IN)
    first=N-n
    # Timing strip bounds in the title source. Exclude the middle row so
    # rolling ranks are checked only against the exposed number.
    rect=(17,22,37,35)
    patterns=[block(BUILD/'fg'/frame_name(k),rect) for k in (LEVEL+1,LEVEL+2)]
    visibility=json.loads((BUILD/'feature-plates.json').read_text())['checks']
    assert visibility[CHASE]['tower']==0 and all(r['tower']>.5 for r in visibility[CHASE+1:CLEAR])
    rank=[];closest=[];errors=[];sep=[]
    def ref(j):
        assert 0<=j<D
        p=(BUILD/'telecine/base' if mode=='workprint' else BUILD/'overtake-proxies' if rough else ORIGINAL)/frame_name(CHASE+j+1)
        return block(p)[58::2,::2]
    queue=[None,ref(0)]
    for j,frame in enumerate(sequence(path,first)):
        queue.append(ref(j+1) if j+1<D else None)
        a=frame[58::2,::2]
        distances=[float(np.mean(abs(a-x))) if x is not None else 500. for x in queue]
        near=int(np.argmin(distances))-1
        errors.append(distances[1]);closest.append(near)
        if mode!='clean' and visibility[CHASE+j]['tower']>0.:
            tile=frame[rect[1]:rect[3],rect[0]:rect[2]]
            fits=[float(np.mean(abs(tile-b))) for b in patterns]
            rank.append(2-int(np.argmin(fits)));sep.append(abs(fits[0]-fits[1]))
        queue.pop(0)
    wrong=[j+CHASE+1 for j,off in enumerate(closest) if off]
    order=[j+CHASE+2 for j,k in enumerate(rank) if k!=(2 if j+CHASE+1<=LEVEL else 1)]
    report=dict(movie=path.name,exposures=D,first=CHASE+1,last=CLEAR,wrong_frame=wrong,wrong_rank=order,
        worst_frame_error=round(max(errors),4),visible_ranks=len(rank),
        rank_one_at=(2+CHASE+rank.index(1)) if rank and 1 in rank else None,
        min_template_margin=round(min(sep),4) if sep else None)
    print(mode,report,flush=True)
    assert not wrong and not order and max(errors)<12
    if mode!='clean':assert report['rank_one_at']==LEVEL+2 and len(rank)==D-1
    (BUILD/'quality').mkdir(exist_ok=True,parents=True)
    (BUILD/'quality'/('duel-'+mode+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('modes',nargs='*');p.add_argument('--out',type=Path,default=OUT)
    a=p.parse_args()
    paths={'workprint':BUILD/'全片样片.mp4','clip-proof':BUILD/'review/63号·争冠至冲线·修订.mp4',
           'excerpt':a.out/NAME,**{m:a.out/name for m,name in MOVIES.items()}}
    for m in a.modes or ['hd','4k','clean','excerpt']:
        evaluate(m,paths[m],m in ('workprint','clip-proof'))
