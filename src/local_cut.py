"""Offline alternative for browsers without a local H.264 encoder.
Run: python3 src/local_cut.py "/path/to/AI大奖赛·机位剪辑表.json"
Needs ffmpeg on PATH, or FFMPEG=/path/to/ffmpeg. No Python packages needed.
"""
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('OUTDIR',HERE.parent if HERE.name=='制作工程' else HERE.parent/'output'/'AI大奖赛·赛道特别版'))
MOVIE='AI大奖赛·决胜弯四机位.mp4'
FIRST,LAST=2710,2983
def compatible_sources(source):
    # Only the two publishes of this exact timeline can share cuts. The
    # second publish fixed one opening half-exposure in the first film tile.
    path=HERE/'assets'/'compatible-edits.json'
    if not path.is_file():return []
    data=json.loads(path.read_text(encoding='utf-8'))
    return data['previous'] if data['current']==source else []
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as src:
        for b in iter(lambda:src.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def verify(spec,movie):
    if type(spec)!=dict or (spec.get('version'),spec.get('fps'),spec.get('first'),spec.get('last'))!=(1,24,FIRST,LAST):
        raise ValueError('不是这个版本的剪辑表。请用导播台存下的 JSON 文件。')
    cuts=spec.get('cuts')
    if not isinstance(cuts,list) or not 1<=len(cuts)<=LAST-FIRST+1:raise ValueError('剪辑表没有有效镜头。')
    prev=FIRST-1;old=0
    for item in cuts:
        if not isinstance(item,list) or len(item)!=2 or not all(type(n) is int for n in item):raise ValueError('剪辑表里的帧号或机位有误。')
        n,k=item
        if not prev<n<=LAST or not 1<=k<=4 or old==k or (prev<FIRST and n!=FIRST):
            raise ValueError('剪辑表里的切点或机位有误。')
        prev,old=n,k
    source=digest(movie)
    if spec.get('source') not in [source,*compatible_sources(source)]:raise ValueError('这份表匹配的是另一份四机位片源。请用同一版导播台和视频。')
    return cuts
def filters(cuts):
    # n is zero-based here. Use explicit non-overlapping inclusive end frames.
    def offset(mask,scale):
        take=[]
        for (a,k),(b,_) in zip(cuts,cuts[1:]+[[LAST+1,0]]):
            if (k-1)&mask:take.append(f'between(n,{a-FIRST},{b-1-FIRST})')
        return str(scale)+'*('+('+'.join(take) or '0')+')'
    return "crop=w=1920:h=864:x='"+offset(1,1920)+"':y='"+offset(2,864)+"'"
def make(spec,movie,target):
    cuts=verify(spec,movie)
    ff=os.environ.get('FFMPEG','ffmpeg')
    if shutil.which(ff) is None:raise ValueError('找不到 ffmpeg。可用 FFMPEG 环境变量指定完整路径。')
    if target.suffix.lower()!='.mp4':raise ValueError('请给输出文件使用 .mp4 后缀。')
    if target.exists():raise FileExistsError('文件已存在，请用 --out 换个文件名。')
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent,suffix='.mp4',prefix='.my-reel-',delete=False) as t:
            tmp=Path(t.name)
        command=[ff,'-nostdin','-hide_banner','-xerror','-loglevel','error','-y','-threads','5','-i',str(movie.resolve()),
            '-map','0:v:0','-map','0:a:0','-map_metadata','-1','-vf',filters(cuts),
            '-c:v','libx264','-threads','6','-crf','14','-preset','medium','-g','48','-keyint_min','1',
            '-force_key_frames',','.join(f'{(n-FIRST)/24:.8f}' for n,k in cuts),'-pix_fmt','yuv420p',
            '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
            '-c:a','copy','-movie_timescale','48000','-movflags','+faststart','-metadata','title=AI 大奖赛 · 我的导播',str(tmp)]
        subprocess.run(command,check=True)
        # Create a new filesystem entry without replacing an existing movie.
        try:os.link(tmp,target)
        except FileExistsError:raise
        except OSError:
            with target.open('xb') as dest, tmp.open('rb') as src:shutil.copyfileobj(src,dest)
    finally:
        if tmp:tmp.unlink(missing_ok=True)
    print(target.resolve(),len(cuts),'段 / 274 帧，原声')
if __name__=='__main__':
    p=argparse.ArgumentParser(description='用四机位母片和本版导播台的剪辑表导出逐帧有声视频。')
    p.add_argument('list',type=Path);p.add_argument('--source',type=Path,default=OUT/MOVIE)
    p.add_argument('--out',type=Path,help='新的 MP4 文件路径，默认放在 JSON 旁边')
    args=p.parse_args()
    try:
        if args.list.stat().st_size>32768:raise ValueError('剪辑表过大。')
        spec=json.loads(args.list.read_text(encoding='utf-8'))
        target=args.out or args.list.with_name('AI大奖赛·我的导播.mp4')
        if not args.out:
            i=2
            while target.exists():
                target=args.list.with_name(f'AI大奖赛·我的导播 {i}.mp4');i+=1
        make(spec,args.source,target)
    except (OSError,ValueError,RecursionError,subprocess.CalledProcessError) as exc:p.error(str(exc))
