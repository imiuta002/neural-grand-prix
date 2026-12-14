"""Locate isolated 1-3 frame flashbacks inside each shot for visual review.
Score changes in both directions relative to the surrounding motion, then
look for a near-return to the starting pose. A single hard cut is excluded.
"""
import argparse,json,subprocess as sp,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
sys.path.insert(0,'src')
from film import CUTS,N
from finish import BUILD,OUT,MOVIES,FF
W,H=320,144
def luma(path):
    dec=[FF,'-nostdin','-v','error','-xerror','-threads','4','-i',str(path),
         '-an','-sn','-dn','-vf',f'scale={W}:{H}:flags=area:out_range=full,format=gray',
         '-fps_mode','passthrough','-f','rawvideo','-']
    raw=sp.check_output(dec)
    assert len(raw)==W*H*N,(path,len(raw))
    return np.frombuffer(raw,dtype='uint8').reshape((N,H,W))
def scan(data,cuts=CUTS):
    # Compare a candidate run with both sides of the same camera setup.
    # Fast panning can yield large steps, but natural motion rarely reverts.
    out=[]
    for shot,((a,title),b) in enumerate(zip(cuts,[k for k,_ in cuts[1:]]+[len(data)]),1):
        plane=data[a:b].astype(np.int16)
        d=np.abs(np.diff(plane,axis=0)).mean(axis=(1,2))
        for i in range(1,len(plane)-1):
            for span in (1,2,3):
                j=i+span
                if j>=len(plane):break
                near=np.r_[d[max(0,i-6):i-1],d[j:j+5]]
                base=float(np.median(near))
                pre,post=float(d[i-1]),float(d[j-1])
                paired=min(pre,post)
                jump=max(0.,paired-base)
                left,right=plane[i-1],plane[j]
                back=float(np.abs(right-left).mean())
                ret=max(0.,paired-back)
                mid=plane[i:j].mean(axis=0,dtype=np.float32)
                lft=float(left.mean());rgt=float(right.mean())
                pulse=max(0.,float(mid.mean())-max(lft,rgt),min(lft,rgt)-float(mid.mean()))
                score=jump*(paired+1)/(base+1)+2*ret+pulse
                out.append((i+a+1,shot,span,score,pulse,pre,post,base,back,ret))
    return out
def select(out,key,n):
    chosen=[]
    for row in sorted(out,key=lambda r:-r[key]):
        if all(abs(o[0]-row[0])>8 for o in chosen):
            chosen.append(row)
            if len(chosen)==n:break
    return chosen
def report(mode,path):
    data=luma(path);r=scan(data)
    # Separate large occlusions (e.g., a full width gantry) from a frame
    # repeating out of sequence by comparing the flank-to-flank distance.
    alarms=[q for q in r if q[9]>4 and min(q[5],q[6])>2.2*q[7]+3]
    keys=['first','shot','span','score','brightness_excursion','incoming','outgoing','local_step','flanks','return_delta']
    def pack(item):return {k:round(x,4) for k,x in zip(keys,item)}
    best=select(r,3,12);bright=select(r,4,10);back=select(r,9,10)
    focus=select([row for row in r if 428<row[0]<485],3,4)
    b=BUILD/'quality';b.mkdir(exist_ok=True,parents=True)
    report=dict(file=path.name,frames=len(data),cuts=len(CUTS)-1,intervals=len(r),candidates=list(map(pack,alarms)),
        largest_transitions=list(map(pack,best)),brightness=list(map(pack,bright)),returns=list(map(pack,back)),launch=list(map(pack,focus)))
    (b/('temporal-'+mode+'.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False))
    review=list(dict.fromkeys(best[:7]+bright[:4]+back[:4]+focus[:1]))
    sheet=Image.new('L',(W*4,(H+19)*len(review)),15);pen=ImageDraw.Draw(sheet)
    for i,q in enumerate(review):
        k,shot,span=q[:3];y=i*(H+19)
        for x,frame in enumerate([k-1,k,k+span-1,k+span]):
            sheet.paste(Image.fromarray(data[frame-1]),(x*W,y))
            pen.text((x*W+5,y+H+2),str(frame),fill=245)
        pen.text((W+80,y+H+2),'Shot %02d, span %d, return %.2f'%(shot,span,q[-1]),fill=238)
    sheet.save(b/('temporal-'+mode+'.jpg'),quality=91)
    print(mode,len(r),'intervals,',len(alarms),'large isolated returns.')
    for label,group in [('jump',best),('pulse',bright),('return',back),('start',focus)]:
        print(label,[[t[0],t[2],round(t[4],1),round(t[5],1),round(t[-1],1)] for t in group[:6]])
    for row in alarms[:4]:print('Inspect',pack(row))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('modes',nargs='*')
    p.add_argument('--out',type=Path,default=OUT)
    args=p.parse_args()
    for name in args.modes or ['hd','4k','clean']:
        report(name,BUILD/'全片样片.mp4' if name=='workprint' else args.out/MOVIES[name])
