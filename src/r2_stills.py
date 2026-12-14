"""Straight RGB pulls from Cycles, including the two views of the actual LF kit."""
from pathlib import Path
from PIL import Image
import hashlib,shutil,sys,json
from finish import OUT,BUILD
def save_stills():
    shots=['红色卡钳','63号排气','直道看台','低空过弯','碳盘升温','高台追摇','低空追击','轮对轮','前轮拆解','六活塞卡钳','穿过灯拱','前翼齐平','火花越线']
    picks=[253,326,954,1385,2267,2325,2590,2858,153,265,1538,2581,2821]
    target=OUT/'4K剧照'
    target.mkdir(exist_ok=True,parents=True)
    stills=[]
    for k,(name,n) in enumerate(zip(shots,picks),1):
        folder='pursuit-uhd' if k>10 else 'mechanics/raw' if k>8 else 'feature'
        source=BUILD/folder/f'{n:04}.png'
        file=target/f'{k:02}·{name}.png'
        with Image.open(source) as im:
            assert im.mode=='RGB' and im.size==(3840,1728)
            im.verify()
        digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
        if not file.exists() or digest(file)!=digest(source):
            tmp=file.with_name('.'+file.name+'.part')
            shutil.copyfile(source,tmp);tmp.replace(file)
        assert digest(source)==digest(file)
        stills.append(dict(shot=k,path=str(file.relative_to(OUT)),scene='Pursuit' if k>10 else '05' if k>8 else 'Race',frame=n,fps=60 if k>10 else 24,sha256=digest(file)))
    (BUILD/'stills.json').write_text(json.dumps(stills,ensure_ascii=False,indent=2))
    print('4K pulls',len(stills),target)
if __name__=='__main__':save_stills()
