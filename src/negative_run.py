"""Run a resumable full-resolution shoot. A file is considered ready only
after the atomic rename of its RGB exposure and any required Object Index pass.
Use with a Python environment containing ffmpeg and the project Node modules."""
from pathlib import Path
import sys,os,subprocess as sp,time,struct,json,argparse,hashlib
from film import N,FRAMES,frame_name
from feature_board import PICKS
from finish import BUILD,HERE

def digest(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def validate(p,color):
    if not p.is_file():return False
    with p.open('rb') as f:
        data=f.read(27)
        if len(data)!=27 or struct.unpack('>IIBB',data[16:26])!=(3840,1728,8,color):return False
        f.seek(-8,2)
        return f.read(4)==b'IEND'
def ready(k):
    f=frame_name(k)
    return validate(BUILD/'feature'/f,2) and (FRAMES[k-1].normal or validate(BUILD/'feature-mattes'/('plate_'+f),0))

def publish(folder,frame):
    """Only introduce new exposures, never replace a frame of the main reel."""
    if ready(frame):return
    files=[('',frame_name(frame),2)]
    if not FRAMES[frame-1].normal:
        files.insert(0,('-mattes','plate_'+frame_name(frame),0))
    if not all(validate(BUILD/(folder+suffix)/name,kind) for suffix,name,kind in files):
        return
    for suffix,name,kind in files:
        src=BUILD/(folder+suffix)/name
        dst=BUILD/('feature'+suffix)/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        try:os.link(src,dst)
        except FileExistsError:
            assert validate(dst,kind) and digest(src)==digest(dst),('different take',dst)
    assert ready(frame)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--blender',default=os.getenv('BLENDER','build/Blender.app/Contents/MacOS/Blender'))
    p.add_argument('--batch',type=int,default=144)
    p.add_argument('--threads',type=int,default=8)
    p.add_argument('--check',action='store_true')
    p.add_argument('--only',choices=['sprint','duel'],help='Expose just the main-reel frames for one short')
    args=p.parse_args()
    project=BUILD/'final-lap.blend'
    stamp=digest(project)
    logs=BUILD/'rushes';logs.mkdir(exist_ok=True)
    batch=logs/'active.txt'
    assert not batch.is_file() or batch.read_text().strip()==stamp,'The packed negative changed. Use a fresh build directory.'
    if not batch.exists():batch.write_text(stamp+'\n')
    folder='feature'
    ordered=list(dict.fromkeys(PICKS+[2589,2546,2752,2774,2788,2830,2857,2858,2860,2905,2906,2978,2979,2983]+list(range(2710,2984))+list(range(1,N+1))))
    if args.only:
        if args.only=='sprint':
            from sprint import FR
            ordered=sorted(set(FR))
        else:
            from vision import montage
            ordered=[i for i in range(2566,N+1) if montage(i)==1]
        folder='subset-'+args.only
        logs=logs/args.only
        logs.mkdir(exist_ok=True)
        if not args.check:
            marker=logs/'source.txt'
            if marker.exists():assert marker.read_text().strip()==stamp
            else:marker.write_text(stamp+'\n')
            for k in ordered:publish(folder,k)
    size=len(ordered)
    missing=[k for k in ordered if not ready(k)]
    print('READY',size-len(missing),'to expose',len(missing),'scene',stamp,flush=True)
    if args.check:
        assert not missing,missing[:10]
        return
    for k in missing:
        for d,fn in [(folder,frame_name(k)),(folder+'-mattes','plate_'+frame_name(k))]:
            file=BUILD/d/fn
            if file.is_file():file.rename(logs/(fn+'.rejected'))
    for i in range(0,len(missing),args.batch):
        bloc=missing[i:i+args.batch]
        assert digest(project)==stamp
        for attempt in range(3):
            left=[k for k in bloc if not ready(k)]
            if not left:break
            serial=time.strftime('%m%d-%H%M%S')
            log=logs/f'{serial}-{i:04d}.log'
            print('RENDER',i,'count',len(left),'first',left[0],'last',left[-1],log.name,flush=True)
            expr="import sys;sys.path.insert(0,'src');import reprint;reprint.run("+str(left)+")"
            with log.open('w') as out:
                result=sp.run([args.blender,'-b','-t',str(args.threads),'--factory-startup','--python-exit-code','1','--python-expr',expr],
                    cwd=HERE,env={**os.environ,'SCENE':str(project),'W':'3840','SS':'18','DIR':folder},stdout=out,stderr=sp.STDOUT)
            if args.only:
                for frame in left:publish(folder,frame)
            if result.returncode:
                print('RETRY',attempt,log.read_bytes()[-480:],flush=True)
                if attempt==2:raise RuntimeError(log)
        assert all(ready(k) for k in bloc)
        selected=','.join(str(k) for k in bloc if not FRAMES[k-1].normal)
        if selected:
            sp.run(['node','src/feature_plates.mjs','--key'],env={**os.environ,'FRAMES':selected},cwd=HERE,check=True)
        print('COMPLETE',size-len(missing)+i+len(bloc),'/',size,time.strftime('%H:%M:%S'),flush=True)
    env=os.environ.copy()
    if args.only:env['FRAMES']=','.join(map(str,ordered))
    sp.run(['node','src/feature_plates.mjs','--key','--complete'],cwd=HERE,env=env,check=True)
    assert all(ready(k) for k in ordered)
    if args.only:
        print('SHORT READY',args.only,size,flush=True)
        return
    print('ALL NEGATIVES AND MATTE PASSES READY',flush=True)
if __name__=='__main__':main()
