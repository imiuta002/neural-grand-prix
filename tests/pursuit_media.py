"""Compare the two real 60p outputs against all of the graded camera frames."""
from pathlib import Path
import json,sys,os,subprocess as sp,hashlib
import numpy as np
import soundfile as sf
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pursuit_sound import inspect_audio
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from pursuit_master import NAME,D,RUSH,DIR,OUT,FPS,TOTAL,TRACK,CHAPTERS,inspect,graph,grade,digest
from finish import FF,FP
from motion_extra import evaluate,read
from fractions import Fraction
def compare(sample,expected):
    # Check location, brightness and neighbouring exposures independently
    # for every frame (including the first and last frame).
    mae=[];distance=[];wrong=[]
    for i,frame in enumerate(sample):
        d=frame.astype(np.int16)
        options=[(float(np.abs(d-expected[j]).mean()),j) for j in range(max(0,i-2),min(TOTAL,i+3))]
        own=next(a for a,b in options if i==b)
        runner=min(a for a,b in options if b!=i)
        mae.append(own);distance.append(runner-own)
        if min(options)[1]!=i:wrong.append([i+1,min(options)[1]+1])
    return dict(decoded=len(sample),mae=float(np.mean(mae)),max_mae=float(max(mae)),peak=int(np.argmax(mae)+1),runner_up=float(min(distance)),wrong=wrong)
def test():
    src=json.loads((TRACK.parent/'mix-report.json').read_text())
    reference,sr=sf.read(TRACK,dtype='int32',always_2d=True)
    reference >>= 8
    assert sr==48000 and reference.shape==(2304000,2)
    assert src['mix']['sha256']==digest(TRACK)
    basis=read(['-framerate','60','-start_number','1','-i',str(DIR/'%04d.png')],TOTAL,graph()+','+grade()+',')
    report=[]
    for film,hd in ((OUT/NAME,False),(RUSH,True)):
        meta=inspect(film,hd)
        sha=digest(film)
        assert sha==json.loads((D/('probe-hd.json' if hd else 'probe-4k.json')).read_text())['sha256']
        sample=read(['-i',str(film)],TOTAL)
        matches=compare(sample,basis)
        print(film.name, matches,flush=True)
        info=evaluate(film.name,sample,1,[1])
        probes=json.loads(sp.check_output([FP,'-v','error','-select_streams','v','-show_entries','stream=time_base:packet=pts,flags','-of','json',str(film)]))
        base=Fraction(probes['streams'][0]['time_base'])
        pts=[(int(a['pts'])*base*FPS,'K' in a['flags']) for a in probes['packets']]
        assert [t for t,_ in sorted(pts)]==list(range(2880))
        keys={int(t)+1 for t,k in pts if k}
        assert all(f in keys for f,title in CHAPTERS),keys
        audio=inspect_audio(film,reference,src['scene']['field'])
        print('AAC',len(audio['alignment']),audio['integrated_lufs'],audio['true_peak_dbtp'],flush=True)
        report.append(dict(clip=film.name,sha256=sha,picture=matches,motion=info,audio=audio,keyframes=sorted(keys)))
        (D/'combined.json').write_text(json.dumps(report,ensure_ascii=False,indent=1))
        assert matches['decoded']==2880 and not matches['wrong'] and matches['max_mae']<2.15
        assert not info['repeated'] and not info['candidates']
        assert len(audio['alignment'])==39 and abs(audio['integrated_lufs']-src['mix']['integrated_lufs'])<.23
        del sample
    print('VERIFIED 60 Hz',len(report),'movies',len(report)*TOTAL,'exposures',flush=True)
if __name__=='__main__':test()
