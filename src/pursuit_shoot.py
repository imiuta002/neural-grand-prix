"""Render each 60p exposure in the packed Blender scene on its own clock."""
from pathlib import Path
import sys,time,bpy,os,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from shoot import configure
D=ROOT/'build'
def render(order):
    scene=Path(os.getenv('TAKE',D/'pursuit-hfr.blend'))
    if not scene.is_file():scene=ROOT.parent/'穿越机·一镜到底.blend'
    bpy.ops.wm.open_mainfile(filepath=str(scene.resolve()),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    assert sc.render.fps==60 and sc.frame_start==1 and sc.frame_end==2880
    assert sc.camera.name.startswith('Pursuit | FPV')
    os.environ.setdefault('W','3840');os.environ.setdefault('SS','18')
    root=D/os.getenv('DIR','pursuit-uhd')
    root.mkdir(exist_ok=True,parents=True)
    configure(sc);sc.render.fps=60;sc.frame_start=1;sc.frame_end=2880
    if os.getenv('COMPUTE')=='NONE':sc.cycles.device='CPU'
    if root==D/'pursuit-uhd':
        assert (sc.render.resolution_x,sc.render.resolution_y,sc.cycles.samples)==(3840,1728,18)
        with scene.open('rb') as f:stamp=hashlib.file_digest(f,'sha256').hexdigest()
        mark=root/'source.txt'
        if mark.exists():assert mark.read_text().strip()==stamp
        else:mark.write_text(stamp+'\n')
    assert not bpy.utils.blend_paths(packed=False)
    for n in order:
        assert 1<=n<=2880
        out=root/f'{n:04d}.png'
        if out.is_file() and not os.getenv('REPLACE'):continue
        t=time.monotonic()
        sc.frame_set(n)
        assert sc.camera.name.startswith('Pursuit | FPV') and .425<sc.render.motion_blur_shutter<.57,(n,sc.render.motion_blur_shutter)
        sc.render.filepath=str(out.with_suffix('.part.png'))
        bpy.ops.render.render(write_still=True)
        os.replace(sc.render.filepath,out)
        print('READY',n,round(time.monotonic()-t,3),flush=True)
if __name__=='__main__':
    argv=sys.argv[sys.argv.index('--')+1:]if '--'in sys.argv else []
    render([int(i) for seq in argv for i in seq.split(',')]or range(1,2881))
