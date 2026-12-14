"""Check the new angles and programs independently on either side of every intended edit."""
import sys,os,argparse,subprocess as sp,json
from pathlib import Path
sys.path.insert(0,'src')
from temporal import scan,select,W,H
from finish import OUT,BUILD,FF
from film import CUTS
from vision import CUTS as AUTO
import numpy as np

def read(source,n,filters=''):
    cmd=[FF,'-v','error','-xerror','-nostdin','-threads','4','-filter_threads','4']+source+[
      '-an','-vf',filters+f'scale={W}:{H}:flags=area:out_range=full,format=gray','-frames:v',str(n),'-fps_mode','passthrough','-f','rawvideo','-']
    return np.frombuffer(sp.check_output(cmd),np.uint8).reshape(n,H,W)
def evaluate(key,data,first,cuts):
    starts=sorted(set(cuts))
    assert starts[0]==first
    r=scan(data,[(c-first,key)for c in starts])
    anomalies=[x for x in r if x[9]>4 and min(x[5],x[6])>2.2*x[7]+3]
    delta=np.abs(np.diff(data.astype(np.int16),axis=0)).mean(axis=(1,2))
    luma=data.mean(axis=(1,2))
    peak=select(r,3,5)
    def brief(q):
        return [int(q[0]+first-1),int(q[2]),round(float(q[3]),3),round(float(q[4]),3),round(float(q[9]),3)]
    report={'name':key,'length':len(data),'cut_at':starts,'windows':len(r),
            'min_luma':float(luma.min()),'max_luma':float(luma.max()),
            'repeated':(np.where(delta<=.003)[0]+first).tolist(),'candidates':list(map(brief,anomalies)),
            'strongest':list(map(brief,peak))}
    print(key,len(data),'exposures | min step',round(float(delta.min()),3),'replays',report['repeated'][:4], 'isolated',report['candidates'][:3], 'peak',brief(peak[0]),flush=True)
    return report

def tests():
    p=argparse.ArgumentParser();p.add_argument('items',nargs='*')
    args=p.parse_args();items=args.items or ['iso','quad','mechanics','sprint','vision']
    for name in items:
        reports=[]
        if name in ('iso','quad'):
            flows={}
            for i,angle in enumerate(('main','air','seat','cam')):
                if not i and name=='iso':continue
                cropped=''
                if name=='iso':
                    src=['-framerate','24','-start_number','2710','-i',str(BUILD/('iso-'+angle)/'%04d.png')]
                else:
                    src=['-i',str(OUT/'AI大奖赛·决胜弯四机位.mp4')]
                    cropped=f'crop=1920:864:{1920*(i%2)}:{864*(i//2)},'
                cuts=json.loads((BUILD/('replay-'+angle+'.json')).read_text())['cuts'] if i else [k+1 for k,_ in CUTS if 2710<=k+1<=2983]
                data=read(src,274,cropped)
                reports.append(evaluate(name+'-'+angle,data,2710,cuts))
                flows[i+1]=data
            if name=='quad':
                from vision import feed
                data=np.array([flows[feed(n)][n-2710]for n in range(2710,2984)])
                reports.append(evaluate('program',data,2710,[a for a,b,c in AUTO]))
        elif name=='sprint':
            from sprint import TAKES,NAME,L
            starts=[1]+(1+np.cumsum([b-a+1 for a,b in TAKES[:-1]])).tolist()
            for tag in ('','·4K'):
                data=read(['-i',str(OUT/(NAME+tag+'.mp4'))],L)
                reports.append(evaluate(name+tag,data,1,starts))
        elif name=='mechanics':
            data=read(['-i',str(OUT/'AI大奖赛·前轮拆解4K.mp4')],375)
            reports.append(evaluate(name,data,1,[1]))
        elif name=='vision':
            from vision_master import CUT_POINTS,NAME,FIRST,COUNT
            data=read(['-i',str(OUT/NAME)],COUNT)
            reports.append(evaluate(name,data,FIRST,CUT_POINTS))
        else:raise ValueError(name)
        path=BUILD/'quality'/('motion-'+name+'.json');path.parent.mkdir(exist_ok=True,parents=True)
        path.write_text(json.dumps(reports,indent=2,ensure_ascii=False))
        assert not any(r['candidates'] or r['repeated'] for r in reports),path
if __name__=='__main__':tests()
