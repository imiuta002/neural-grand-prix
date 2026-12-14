"""Resumable, full-resolution 60 fps shoot. Never synthesize missing frames."""
from pathlib import Path
import json,argparse,subprocess as sp,os,time
from negative_run import validate,digest,BUILD,HERE
TOTAL=2880
SAMPLES=[1,121,319,397,481,721,871,918,1081,1261,1441,1538,1621,1801,2101,2346,2511,2551,2580,2581,2582,2611,2653,2720,2821,2840,2880]
DIR=BUILD/'pursuit-uhd'
LOG=BUILD/'pursuit-print'
def path(i):return DIR/f'{i:04d}.png'
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--blender',default=os.getenv('BLENDER','build/Blender.app/Contents/MacOS/Blender'))
    p.add_argument('--batch',type=int,default=144)
    p.add_argument('--threads',type=int,default=8)
    p.add_argument('--check',action='store_true')
    p.add_argument('--samples',action='store_true')
    p.add_argument('--first',type=int,default=1)
    p.add_argument('--last',type=int,default=TOTAL)
    args=p.parse_args()
    assert 1<=args.first<=args.last<=TOTAL
    LOG.mkdir(exist_ok=True);DIR.mkdir(exist_ok=True)
    take=BUILD/'pursuit-hfr.blend'
    if not take.is_file():take=HERE.parent/'穿越机·一镜到底.blend'
    stamp=digest(take)
    manifest=DIR/'source.txt'
    if manifest.exists():assert manifest.read_text().strip()==stamp,'Different camera take. Use a new build directory.'
    else:manifest.write_text(stamp+'\n')
    def valid(n):return validate(path(n),2)
    order=SAMPLES if args.samples else list(dict.fromkeys([n for n in SAMPLES if args.first<=n<=args.last]+list(range(args.first,args.last+1))))
    queue=[n for n in order if not valid(n)]
    print('OPEN',len(order)-len(queue),'of',len(order),'remaining',len(queue),stamp,flush=True)
    if args.check:
        assert not queue,queue[:8]
        return
    for n in queue:
        fn=path(n)
        if fn.exists():fn.rename(LOG/(fn.name+'.rejected'))
    for i in range(0,len(queue),args.batch):
        use=queue[i:i+args.batch]
        for attempt in range(3):
            left=[n for n in use if not valid(n)]
            if not left:break
            print('RENDER',i,len(left),'from',left[0],'to',left[-1],flush=True)
            log=LOG/(time.strftime('%m%d-%H%M%S')+f'-{i:04d}.log')
            job=[args.blender,'-b','-t',str(args.threads),'--factory-startup','--disable-autoexec','--python-exit-code','96',
                 '-P','src/pursuit_shoot.py','--',','.join(map(str,left))]
            with log.open('w')as capture:
                res=sp.run(job,cwd=HERE,env={**os.environ,'TAKE':str(take.resolve()),'W':'3840','SS':'18','DIR':'pursuit-uhd'},
                           stdout=capture,stderr=sp.STDOUT)
            if res.returncode:print('RETRY',attempt,log,log.read_bytes()[-320:],flush=True)
        assert all(valid(n)for n in use),use
        print('COMPLETE',len(order)-len(queue)+i+len(use),'/',len(order),time.strftime('%H:%M:%S'),flush=True)
    assert all(valid(n) for n in order)
    print('TAKE OK',len(order),flush=True)
if __name__=='__main__':main()
