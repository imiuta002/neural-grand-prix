"""Re-render a complete edited project directly from its packed .blend.
The optional frame arguments are inclusive; defaults to the entire release.
"""
import bpy,os,sys,time
from pathlib import Path
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'src'))
from film import *
from portraits import masks,assign_index
from shoot import configure
def run(order=None):
    args=sys.argv[sys.argv.index('--')+1:] if order is None and '--' in sys.argv else []
    first=int(args[0]) if args else 1;last=int(args[1]) if len(args)>1 else N if not args else first
    assert 1<=first<=last<=N
    f=Path(os.getenv('SCENE','../AI大奖赛.blend'))
    if not f.exists():f=HOME/'build/final-lap.blend'
    bpy.ops.wm.open_mainfile(filepath=str(f.resolve()))
    sc=bpy.context.scene
    assert sc.frame_start==1 and sc.frame_end==N and sc.render.fps==FPS
    path=HOME/'build'/os.getenv('DIR','feature')
    folder=path.with_name(path.name+'-mattes')
    path.mkdir(parents=True,exist_ok=True)
    os.environ.setdefault('W','3840');os.environ.setdefault('SS','18')
    configure(sc);sc.frame_end=N
    if os.environ.get('COMPUTE')=='NONE':sc.cycles.device='CPU'
    assign_index(sc)
    matte=masks(sc,folder)
    fileNode=next(nd for nd in sc.node_tree.nodes if nd.type=='OUTPUT_FILE' and nd.base_path==str(folder.resolve()))
    for i in (range(first,last+1) if order is None else order):
        out=path/frame_name(i)
        fr=FRAMES[i-1];mp=folder/('plate_'+frame_name(i))
        # Rendering an altered scene must not replace a symlink target in the initial negative.
        if not os.getenv('REPLACE') and out.is_file() and (fr.normal or mp.exists()):continue
        start=time.time();sc.frame_set(i)
        fileNode.mute=fr.normal
        if not fr.normal:matte.index=fr.car+1
        sc.render.filepath=str(out.with_suffix('.part.png'))
        bpy.ops.render.render(write_still=True)
        assert fr.normal or mp.is_file()
        os.replace(sc.render.filepath,out)
        print('READY',i,round(time.time()-start,3),flush=True)
if __name__=='__main__':run()
