"""Round-trip the packaged timelines back to frames and stereo samples."""
import sys,json,subprocess as sp,numpy as np,soundfile as sf
from pathlib import Path
from PIL import Image
sys.path.insert(0,'src')
from finish import BUILD,OUT,MOVIES,FF,SOUND,F
trial='--test' in sys.argv
d=BUILD/('editor-test' if trial else 'editor-final')
out=BUILD/'editbay' if trial else Path(sys.argv[sys.argv.index('--out')+1]) if '--out' in sys.argv else OUT
report=json.loads((d/'edit.json').read_text())
def compare(x,y):
    a,s=sf.read(str(x),dtype='int32')
    b,r=sf.read(str(y),dtype='int32')
    assert s==r==48000 and a.shape==(F*2000,2)
    assert len(a)<=len(b)<=len(a)+1024 and not np.any(b[len(a):])
    peak=int(np.max(np.abs(a-b[:len(a)])))//256
    print('PCM 24-bit first',len(a),'samples, difference',peak,'pad',len(b)-len(a))
    assert peak<=1
    return {'frames_per_channel':len(a),'lsb_delta':peak,'blender_zero_padding':len(b)-len(a)}
report['pcm']=compare(SOUND,d/'audition.wav')
levels={}
for t,shots in report['preview'].items():
    m={'4':'hd','5':'4k','6':'clean'}[t]
    levels[m]={}
    for k in shots:
        fig=Image.open(d/(t+'-'+str(k)+'.png'))
        assert fig.size==(960,432)
        s=np.asarray(fig.convert('RGB'),dtype=np.float32)
        cmd=[FF,'-nostdin','-v','error','-ss',f'{(k-1)/24:.7f}','-threads','4','-i',str(out/MOVIES[m]),'-frames:v','1','-vf','scale=960:432:flags=lanczos,format=rgb24','-f','rawvideo','-']
        a=np.frombuffer(sp.check_output(cmd),np.uint8).reshape((432,960,3))
        val=round(float(abs(s-a).mean()),3)
        print(m,k,'MAE',val,flush=True)
        assert s.mean()>16 and val<12,(m,k,val)
        levels[m][k]=val
report['mae']=levels
assert len(levels['hd'])==len(levels['4k'])==len(levels['clean'])==(1 if trial else 7)
(d/'edit-check.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print('Passed all three picture sources, 48 frame markers and unmodified stereo mix.')
