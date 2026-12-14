"""Verify that the visible graphics clear each car in the finished 4K plates.

Read the actual PNG pixel data independently of the renderer used to produce
the typography. Interior title pixels must have zero opacity over a solid
vehicle. Motion-blurred silhouette pixels follow the fractional matte.
"""
import sys,json,hashlib
from pathlib import Path
from PIL import Image
import numpy as np
sys.path.insert(0,'src')
from film import FRAMES,frame_name,HOME,PORTRAITS,N
def check(partial=False):
    root=HOME/'build'
    counts={p.name:dict(frames=0,opaque_mask_pixels=0,protected_title_pixels=0,partial_edges=0) for p in PORTRAITS}
    normal=[];missing=[];peak=0
    for k,frame in enumerate(FRAMES,1):
        raw=root/'fg'/frame_name(k)
        dest=root/'graphicsfinal'/frame_name(k)
        mask=root/'feature-mattes'/('plate_'+frame_name(k))
        if not raw.is_file() or not dest.is_file() or (not frame.normal and not mask.is_file()):
            missing.append(k)
            if partial:continue
            raise FileNotFoundError(f'Frame {k} has missing graphics or matte')
        if frame.normal:
            if not raw.samefile(dest):
                assert hashlib.sha256(raw.read_bytes()).digest()==hashlib.sha256(dest.read_bytes()).digest(),k
            normal.append(k)
            continue
        with Image.open(raw) as layer, Image.open(mask) as car, Image.open(dest) as output:
            assert layer.size==output.size==car.size==(3840,1728)
            assert layer.mode==output.mode=='RGBA' and car.mode=='L'
            a=np.array(layer.getchannel('A'),dtype=np.uint16)
            m=np.array(car,dtype=np.uint16)
            r=np.array(output.getchannel('A'),dtype=np.uint8)
        # Integer round-to-nearest equivalent of the on-set straight alpha key.
        ref=((a*(255-m)+127)//255).astype(np.uint8)
        wrong=int(np.count_nonzero(ref!=r))
        assert not wrong,(k,frame.portrait.name,wrong)
        peak=max(peak,wrong)
        c=counts[frame.portrait.name];c['frames']+=1
        solid=m==255
        c['opaque_mask_pixels']+=int(np.count_nonzero(solid))
        c['protected_title_pixels']+=int(np.count_nonzero(solid&(a>0)))
        c['partial_edges']+=int(np.count_nonzero((m>0)&(m<255)&(a>0)))
        if frame.portrait.first+frame.portrait.length==k:
            print(frame.portrait.name,c['frames'],c['protected_title_pixels'],flush=True)
    if not partial:
        assert all(counts[p.name]['frames']==p.length for p in PORTRAITS)
        assert all(c['protected_title_pixels']>0 and c['partial_edges']>0 for c in counts.values())
        assert len(normal)+sum(c['frames'] for c in counts.values())==N
    out=dict(normal=len(normal),portraits=counts,checked=N-len(missing),missing=len(missing),alpha_errors=peak)
    f=root/'quality'/('coverage-progress.json' if partial else 'coverage.json')
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_text(json.dumps(out,indent=2,ensure_ascii=False))
    print(out['checked'],'frames;',len(missing),'pending;',peak,'alpha mismatches.',flush=True)
if __name__=='__main__':check('--partial' in sys.argv)
