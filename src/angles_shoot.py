"""Native HD ISO cameras, in film-frame order. Main picture is rendered
separately at full release resolution by negative_run.py."""
import argparse,subprocess as sp,os,sys,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
B=HERE/'build'
ORDER=list(dict.fromkeys([2858,2859,2857,2710,2734,2769,2791,2810,2820,2868,2893,2906,2948,2972,2977,2978,2983]+list(range(2710,2984))))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('view',nargs='*')
    p.add_argument('--blender',default=os.getenv('BLENDER',str(B/'Blender.app/Contents/MacOS/Blender')))
    args=p.parse_args()
    views=args.view or ['air','seat','cam']
    assert set(views)<=set(['air','seat','cam'])
    for group in [ORDER[:17],ORDER[17:]]:
        for key in views:
            camera=B/('replay-'+key+'.blend')
            shot='iso-'+key
            assert camera.is_file()
            (B/shot).mkdir(exist_ok=True)
            checksum=hashlib.sha256(camera.read_bytes()).hexdigest()
            stamp=B/shot/'source.txt'
            if stamp.is_file():assert stamp.read_text()==checksum
            else:stamp.write_text(checksum)
            seq=[n for n in group if not (B/shot/f'{n:04}.png').exists()]
            if not seq:continue
            print('Exposure',key,len(seq),seq[0],seq[-1],flush=True)
            expr="import sys;sys.path.insert(0,'src');import reprint;reprint.run("+str(seq)+")"
            with (B/(shot+'.log')).open('a') as log:
                sp.run([args.blender,'-b','-t','7','--factory-startup','--python-exit-code','1','--python-expr',expr],
                       env={**os.environ,'W':'1920','SS':'14','SCENE':str(camera),'DIR':shot},
                       stdout=log,stderr=sp.STDOUT,cwd=HERE,check=True)
            assert all((B/shot/f'{n:04}.png').is_file() for n in group)
            print('Ready',key,len(group),flush=True)
if __name__=='__main__':main()
