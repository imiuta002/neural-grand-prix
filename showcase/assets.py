"""Build the offline exhibition from the sealed race edition. Never modify the sources."""
from pathlib import Path
import base64,hashlib,json,os,sys,shutil,subprocess as sp
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SRC=ROOT.parent/'output/AI大奖赛·赛道特别版'
BUILD=ROOT/'build'
APP=BUILD/'showcase/AI大奖赛·互动完整版.app'
BASE=APP/'Contents/Resources/赛道'
ASSETS=BASE/'资源'
QC=BUILD/'showcase-qc'
FONT=ROOT/'broadcastfinal/fonts'
PAGES={'director':'决胜弯·导播台.html','track':'自由机位.html','race':'分站回看.html','flight':'穿越机·计时台.html','garage':'13车·围场车库.html','bench':'05号·拆解台.html','wheel':'05号·轮组检视.html','board':'有声分镜.html'}
sys.path.insert(0,str(ROOT/'src'))
def write(dst,blob):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if isinstance(blob,str):blob=blob.encode()
    if dst.exists() and dst.stat().st_size==len(blob) and dst.read_bytes()==blob:return
    tmp=dst.with_suffix(dst.suffix+'.partial')
    tmp.write_bytes(blob)
    tmp.replace(dst)
def cp(src,dst):
    assert src.is_file(),src
    dst.parent.mkdir(exist_ok=True,parents=True)
    if dst.exists() and src.stat().st_size==dst.stat().st_size and dst.stat().st_mtime>=src.stat().st_mtime:return
    part=dst.with_suffix(dst.suffix+'.partial')
    if sp.run(['/bin/cp','-c',src,part]).returncode:shutil.copyfile(src,part)
    assert part.stat().st_size==src.stat().st_size
    part.replace(dst)
def short(x):
    return json.dumps(x,separators=(',',':'),ensure_ascii=False)
def jsfont(name):
    return 'data:font/woff2;base64,'+base64.b64encode((FONT/(name+'.woff2')).read_bytes()).decode()
def image_data(x):
    with Image.open(ASSETS/x['file']) as f:x.update(w=f.width,h=f.height)
    return x
def fallback_versions():
    """Keep a local preview for browsers lacking HEVC, including the clean cut."""
    for cut in ('4K无字幕','22秒导播剪辑4K'):
        src=ASSETS/f'AI大奖赛·{cut}.mp4'
        dst=ASSETS/f'预览·{cut}.mp4'
        if dst.exists() and dst.stat().st_mtime>=src.stat().st_mtime:continue
        temp=dst.with_suffix('.part.mp4')
        sp.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-y','-hwaccel','videotoolbox',
                '-i',src,'-map','0:v:0','-map','0:a:0','-filter:v','scale=1920:864:flags=lanczos,format=yuv420p',
                '-c:v','h264_videotoolbox','-b:v','15800k','-maxrate','24000k','-g','24','-tag:v','avc1',
                '-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709','-c:a','copy',
                '-movflags','+faststart',temp],check=True)
        temp.replace(dst)
def prepare():
    QC.mkdir(exist_ok=True,parents=True)
    ASSETS.mkdir(exist_ok=True,parents=True)
    for src in SRC.iterdir():
        if src.suffix.lower() in ('.csv','.jpg','.png','.mp4','.glb','.usdz'):cp(src,ASSETS/src.name)
    for d in ('赛车档案','4K剧照'):
        for p in sorted((SRC/d).iterdir()):
            if p.suffix.lower() in ('.png','.jpg'):cp(p,ASSETS/d/p.name)
    for p in FONT.glob('*.txt'):cp(p,ASSETS/'字体许可'/p.name)
    cp(BUILD/'pursuit-print/timing.mp4',ASSETS/'AI大奖赛·一镜到底·高清60.mp4')
    fallback_versions()
    print('Cloned assets')
    from match_time import maps
    m=maps()
    write(QC/'sync.json',short({k:m[k] for k in ('main','flight','first','last')}))
    picks=json.loads((BUILD/'stills.json').read_text())
    lib=[]
    for s in picks:
        ref={'Race':'race/frame=','Pursuit':'flight/f','05':'bench/frame='}[s['scene']]+str(s['frame'])
        n=s['shot']
        if n==8:ref='director/frame=2858'
        x={'file':s['path'],'name':Path(s['path']).stem.split('·',1)[1],'key':f's{n:02}','type':'still','frame':s['frame'],'route':ref}
        lib.append(image_data(x))
    for p in sorted((SRC/'赛车档案').glob('*.jpg')):
        no,name=p.stem.split(' · ',1)
        x={'file':'赛车档案/'+p.name,'name':name,'key':'c'+no,'type':'car','no':no,'route':'garage/'+no+'/1'}
        lib.append(image_data(x))
    for k,(file,name,dest) in enumerate([('63号·无字壁纸.png','63 号 · 无字壁纸','garage/63/1'),('AI大奖赛·竖版海报.png','AI 大奖赛 · 海报','race'),('13车图鉴.png','13 车图鉴','garage'),('48镜预览.jpg','48 镜 · 正片分镜','board'),('26镜预览.jpg','26 镜 · 初版分镜','board')]):
        lib.append(image_data({'file':file,'name':name,'key':'p'+str(k+1),'type':'print','route':dest}))
    movies=[
        ('4K','正片 · 4K','race',114.0,'hd'),
        ('4K无字幕','正片 · 无字幕','race',57.2,'clean'),
        ('高清','正片 · 高清','race',39.2,'master'),
        ('48秒一镜到底4K60','穿越机 · 一镜到底','flight',37.4,'fpv'),
        ('新机位25秒·4K','新机位集锦 · 4K','race/frame=1385',11.5,'angle'),
        ('新机位25秒','新机位集锦 · 高清','race/frame=954',7.4,'angles'),
        ('22秒导播剪辑4K','争冠 · 导播剪辑','director',13.1,'recut'),
        ('22秒夺冠','争冠 · 原剪辑','race/frame=2566',14.6,'final'),
        ('决胜弯四机位','决胜弯 · 四机位','director',6.16,'quad'),
        ('熄灯发车','熄灯发车','race/frame=422',3.5,'start'),
        ('前轮拆解4K','左前轮拆解','bench/frame=153',6.35,'wheel')
    ]
    for file,name,dest,ts,key in movies:
        file='AI大奖赛·'+file+'.mp4'
        meta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,codec_name,duration,r_frame_rate','-of','json',ASSETS/file]))['streams'][0]
        fps=meta['r_frame_rate'].split('/')
        x={'file':file,'key':key,'name':name,'type':'film','route':dest,'w':meta['width'],'h':meta['height'],'duration':float(meta['duration']),'codec':meta['codec_name'],'hz':int(fps[0])//int(fps[1]),'ts':ts}
        lib.append(x)
    assert len(lib)==42
    def thumb(x):
        file=ASSETS/x['file']
        dst=ASSETS/'索引'/(x['key']+'.jpg')
        dst.parent.mkdir(exist_ok=True,parents=True)
        if not dst.exists() or dst.stat().st_mtime<file.stat().st_mtime:
            cmd=['ffmpeg','-nostdin','-y','-loglevel','error','-threads','2']
            if 'ts'in x:cmd+=['-ss',str(x['ts'])]
            sp.run(cmd+['-i',file,'-frames:v','1','-vf','scale=420:280:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos','-q:v','3','-threads','1',dst],check=True)
        assert dst.stat().st_size>800
        if x['type']=='film':
            big=dst.with_name(x['key']+'-large.jpg')
            if not big.exists() or big.stat().st_mtime<file.stat().st_mtime:
                sp.run(['ffmpeg','-nostdin','-y','-loglevel','error','-threads','2','-ss',str(x['ts']),'-i',file,'-frames:v','1','-vf','scale=1920:864:flags=lanczos','-q:v','2','-threads','1',big],check=True)
            assert big.stat().st_size>12000
    with ThreadPoolExecutor(4) as pool:list(pool.map(thumb,lib))
    write(QC/'library.json',short(lib))
    print('Library',len(lib),'gallery items, validated media clocks',len(m['main']),len(m['flight']))
    for x in lib:
        if x['type']=='film':print(x['key'],x['codec'],x['w'],x['hz'],round(x['duration'],3))
if __name__=='__main__':prepare()
