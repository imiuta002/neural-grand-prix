"""Decode the launch, each pickup and all twelve leaderboard transitions.

This test looks at pixels after movie compression, independently of Blender.
A frame substitution, one-frame occlusion or fractional scroll is an error.
"""
import sys,subprocess as sp,json,argparse
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,'src')
from finish import FF,BUILD,MOVIES,OUT,ORIGINAL,PLATES,probe
from film import FPS,N,PICKUPS,POSITION_CHANGES,frame_name
W,H=640,288
def frames(file,a,b):
    n=b-a+1
    cmd=[FF,'-nostdin','-v','error','-xerror','-threads','4','-ss',f'{(a-1)/FPS:.9f}',
         '-i',str(file),'-an','-sn','-dn','-frames:v',str(n),'-vf',
         f'scale={W}:{H}:in_color_matrix=bt709:out_range=full:flags=area,format=rgb24',
         '-fps_mode','passthrough','-f','rawvideo','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as proc:
        for j in range(n):
            data=proc.stdout.read(W*H*3)
            assert len(data)==W*H*3,(a,b,j)
            yield np.frombuffer(data,dtype='uint8').reshape((H,W,3)).astype('float32')
        assert not proc.stdout.read(1) and proc.wait()==0
def ref(root,k,area):
    with Image.open(root/frame_name(k)) as im:
        return np.asarray(im.convert('RGB').resize((W,H),Image.Resampling.BOX),dtype=np.float32)[area]
def test(file,mode):
    n=int(probe(file)['streams'][0]['nb_frames'])
    assert n in (607,N)
    base=BUILD/'telecine/base' if mode=='workprint' else ORIGINAL
    detail={}
    failed=[];peak=0.;changes=[];alarm=[];red=[]
    # Flat paint on the surface is allowed to cross frame at high velocity.
    # The centre and the nearby exposures must still match the native frames.
    low=np.s_[60::2,::2,:]
    for a,b,limit in [(214,219,4.),(421,427,0.),(428,487,6.),(704,731,21.),
                      (1182,1196,7.),(1520,1579,10.),(1832,1891,8.),(2276,2293,4.)]:
        if b>n:continue
        luma=[];deltas=[];errs=[]
        def original(k):return ref(base,k,low)
        adjacent=[None,original(a)]
        for k,im in enumerate(frames(file,a,b),a):
            adjacent.append(original(k+1) if k<b else None)
            g=im[low]
            dist=[float(np.mean(abs(g-x))) if x is not None else 1.e4 for x in adjacent]
            if np.argmin(dist)!=1:failed.append(k)
            adjacent.pop(0)
            errs.append(dist[1])
            if luma:deltas.append(float(np.abs(im-prev).mean()))
            luma.append(float(im.mean()));prev=im
            if 421<=k<=427:
                r,g,b0=im[:,:,:3].transpose((2,0,1))
                mask=(r>190)&(r>g+30)&(r>b0+30)
                red.append([int(mask[86:171,x-24:x+24].sum()) for x in (125,222,322,423,527)])
            if 428<=k<=444:
                r,g,b0=im[:,:,:3].transpose((2,0,1))
                alarm.append(int(np.sum(((r>162)&(r>g+43.)&(r>b0+34.))[186:,277:403])))
        step=float(abs(np.diff(luma)).max())
        detail[f'{a}-{b}']={'rgb_error':round(max(errs),4),'max_luminance_step':round(step,4),
                            'max_frame_step':round(max(deltas),4)}
        if limit:assert step<limit,(a,'luminance',step)
        peak=max(peak,max(errs))
    print(mode,'Launch',red[0],max(max(r) for r in red[1:]),'rear lamp min',min(alarm),
          'worst RGB error',peak,'wrong frames',failed,flush=True)
    assert all(v>900 for v in red[0]) and all(max(row)<60 for row in red[1:])
    assert min(alarm)>10 and peak<11 and not failed
    if mode!='clean':
        ranks=np.s_[24:37,20:39,:]
        line=np.s_[42:51,21:122,:]
        keys=[460]+[k+4 for k in POSITION_CHANGES]
        patterns={p:np.stack([ref(BUILD/'fg',x,area) for x in keys]) for p,area in [('rank',ranks),('car',line)]}
        for j,pass_at in enumerate(POSITION_CHANGES):
            if pass_at>n:break
            wrong=[];top=0;shown=[]
            for k,x in enumerate(frames(file,pass_at-3,pass_at+6),pass_at-3):
                expected=j+int(k>=pass_at)
                for p,area in [('rank',ranks),('car',line)]:
                    e=np.abs(patterns[p]-x[area]).mean(axis=(1,2,3))
                    detected=int(e.argmin())
                    if detected!=expected:wrong.append([p,k,detected,expected])
                    top=max(top,float(e[expected]))
                    if p=='rank':shown.append(13-detected)
            print('Switch',pass_at,'error',round(top,3),'mismatch',wrong,flush=True)
            assert not wrong and top<25.
            changes.append(dict(first_leading_frame=pass_at,displayed=shown,worst_error=round(top,4)))
        assert len(changes)==(12 if n==N else 1)
    data=dict(mode=mode,frames=n,segments=detail,substitutions=failed,ranking=changes,
              lamp_pixels=red,rear_lamp_pixels=alarm)
    (BUILD/'quality'/('grid-'+mode+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print('PASS',mode,len(detail),'sequences',len(changes),'changes',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('modes',nargs='*')
    parser.add_argument('--out',type=Path,default=OUT)
    args=parser.parse_args()
    files={'workprint':BUILD/'全片样片.mp4','start':BUILD/'review/从点火到第一次超车.mp4',
           **{m:args.out/name for m,name in MOVIES.items()}}
    for mode in args.modes or ['hd','4k','clean']:
        test(files[mode],mode)
