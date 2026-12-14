"""Create the public, browser-first distribution. No server, app installation or Git runtime is needed."""
from pathlib import Path
import json,re,sys,hashlib,os,shutil,subprocess as sp,zipfile
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parents[1]
pub=root/'build/public-release'
app=root/'build/showcase/AI大奖赛·互动完整版.app/Contents/Resources/赛道'
if 'GRAND_PRIX_VIEWER' in os.environ:app=Path(os.environ['GRAND_PRIX_VIEWER'])
work=pub/'stage/AI-Grand-Prix'
out=pub/'out'
out.mkdir(exist_ok=True,parents=True)
work.mkdir(exist_ok=True,parents=True)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as fp:
        for chunk in iter(lambda:fp.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def clone(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if dst.is_file() and src.stat().st_mtime<=dst.stat().st_mtime and src.stat().st_size==dst.stat().st_size:return
    if not (sys.platform=='darwin' and sp.run(['/bin/cp','-c',src,dst],stderr=sp.DEVNULL).returncode==0):
        shutil.copyfile(src,dst)
def public_page(s):
    # On the portable edition all films use browser-friendly H.264. Keep
    # the HD alternative if a browser cannot handle a specific UHD stream.
    s=s.replace('"codec":"hevc"','"codec":"h264"')
    l="  const substitutes={'hd':'AI大奖赛·高清.mp4','fpv':'AI大奖赛·一镜到底·高清60.mp4','angle':'AI大奖赛·新机位25秒.mp4'};"
    s=re.sub(r'^  const substitutes=.*?;$',l,s,flags=re.M)
    s=re.sub(r'^    if\(proxy&&!video.canPlayType.*?usedProxy=true;$','',s,flags=re.M)
    assert '预览·'not in s and 'hvc1.'not in s
    # Make the file-in-ZIP and one-file-only mistakes self-explanatory.
    s=s.replace('<main id="screens"','''<section id="path-help" role="alert" hidden>
  <h2>请先解压，再打开大奖赛</h2>
  <p>在「下载」里找到 AI-Grand-Prix.zip。</p>
  <p>Windows 电脑请右键点它，选「全部解压」。Mac 电脑请双击它。</p>
  <p>打开解压后的文件夹，让「打开大奖赛.html」和「资源」文件夹放在一起。</p>
  <p>双击「打开大奖赛.html」，就可以开始了。</p>
  <button onclick="location.reload()">重新打开</button>
</section>
<main id="screens"''').replace('</style>','''#path-help{position:fixed;inset:var(--bar) 0 0;z-index:20;display:flex;flex-direction:column;align-items:center;justify-content:center;background:var(--bg);padding:18px;gap:12px;text-align:center}#path-help h2{color:var(--mint);font-size:20px}#path-help p{font-size:14px;color:var(--low)}#path-help button{background:var(--mint);color:#06211e;margin:12px;padding:10px 22px;border-radius:5px}</style>''',1)
    s=s.replace("const guide=$('#guide')", """const verifyFolder=new Image();
verifyFolder.onerror=()=>{document.getElementById('path-help').hidden=false};
verifyFolder.src='资源/索引/s08.jpg';
const guide=$('#guide')""")
    return s
def stage(require_media):
    encoded=pub/'media'
    provided=json.loads((pub/'check/encoding.json').read_text()) if (pub/'check/encoding.json').exists() else {}
    if require_media:assert len(provided)==7,len(provided)
    names=set()
    for src in sorted(app.rglob('*')):
        if src.is_dir():continue
        assert not src.is_symlink()
        rel=src.relative_to(app)
        if any(x.startswith('.') for x in rel.parts) or src.name.startswith('预览·'):continue
        assert src.suffix in ('.css','.mp4','.txt','.png','.jpg','.js','.usdz','.glb','.csv','.html'),src
        to=work/rel;names.add(rel.as_posix())
        if rel.as_posix()=='打开大奖赛.html':
            to.write_text(public_page(src.read_text()))
        elif src.name in provided:
            new=encoded/src.name
            assert sha(new)==provided[src.name]['sha256']
            clone(new,to)
        else:clone(src,to)
    if require_media:
        assert not [p for p in work.rglob('*')if p.is_file()and p.relative_to(work).as_posix()not in names]
    sp.run(['node',root/'publish/public_files.mjs'],check=True)
    lite=out/'AI-Grand-Prix-3D.html'
    clone(work/'资源/自由机位.html',lite)
    assert lite.stat().st_size>68000000
    print('Viewer assets',len(names),'standalone 3D',lite.stat().st_size,flush=True)
    return names
def make_zip():
    names=stage(True)
    files=sorted(work/x for x in names)
    zipfile_path=out/'AI-Grand-Prix.zip'
    temp=zipfile_path.with_suffix('.partial')
    with zipfile.ZipFile(temp,'w',allowZip64=False)as z:
        for f in files:
            compress=f.suffix in ('.html','.js','.csv','.css','.txt')
            z.write(f,arcname=f.relative_to(work.parent).as_posix(),compress_type=zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED,compresslevel=4 if compress else 0)
    assert temp.stat().st_size<2**31,temp.stat().st_size
    with zipfile.ZipFile(temp) as z:
        assert len(z.namelist())==len(names)
        assert z.testzip() is None
    temp.replace(zipfile_path)
    print('ZIP',zipfile_path.stat().st_size,'bytes',flush=True)
    artifacts=[zipfile_path,out/'AI-Grand-Prix-3D.html']
    (out/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.name+'\n' for p in artifacts))
    print((out/'SHA256SUMS.txt').read_text(),flush=True)
if __name__=='__main__':
    if '--stage' in sys.argv:stage(False)
    else:make_zip()
