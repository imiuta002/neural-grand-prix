"""Offline usability checks on real, extracted distribution downloads."""
from pathlib import Path
import sys,os,subprocess as sp,hashlib,json,zipfile,shutil,re
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
pub=root/'build/public-release'
sys.path.insert(0,str(root/'showcase'))
import probe
import actions
downloads=Path(sys.argv[1]).resolve()
test=Path(sys.argv[2]).resolve()
test.mkdir(parents=True,exist_ok=True)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()
def single():
    lite=downloads/'AI-Grand-Prix-3D.html'
    with sync_playwright()as p:
        b=p.chromium.launch(executable_path=probe.chrome,headless=True,args=['--mute-audio','--disable-background-networking','--enable-unsafe-swiftshader'])
        c=b.new_context(viewport={'width':1440,'height':808},offline=True)
        a=c.new_page();issues=[]
        a.on('pageerror',lambda e:issues.append(str(e)[:180]))
        a.on('request',lambda q:issues.append(q.url[:80]) if q.url.startswith(('http:','https:'))else None)
        a.goto(lite.as_uri(),wait_until='domcontentloaded',timeout=60000)
        a.wait_for_function("document.body.dataset.state==='ready'",timeout=32000)
        assert a.locator('#cars button').count()==13 and a.locator('#lenses button').count()==6
        a.locator('#pair').click()
        a.wait_for_function("document.body.dataset.frame==='2581'&&document.querySelector('#place').textContent==='P2'")
        a.screenshot(path=test/'quickview.jpg',type='jpeg',quality=90)
        a.keyboard.press('ArrowRight')
        a.wait_for_function("document.body.dataset.frame==='2582'&&document.querySelector('#place').textContent==='P1'")
        for i in range(1,7):
            a.keyboard.press(str(i))
            a.wait_for_function('n=>Number(document.body.dataset.camera)===n',arg=i)
        for k in ['52','03','63']:
            a.locator('#cars button[data-no="'+k+'"]').click()
            a.wait_for_function("n=>document.body.dataset.car===n",arg=k)
        a.locator('#play').click()
        a.wait_for_function("document.querySelector('audio').currentTime>43.12&&!document.querySelector('audio').paused")
        a.locator('#play').click()
        assert not issues,issues
        print('PASS standalone 3D download, no network, six modes, 13 cars, pass and sound',flush=True)
        b.close()
def full():
    archive=downloads/'AI-Grand-Prix.zip'
    expected={name:h for h,name in (ln.split('  ',1) for ln in (downloads/'SHA256SUMS.txt').read_text().splitlines())}
    assert set(expected)=={'AI-Grand-Prix.zip','AI-Grand-Prix-3D.html'}
    for name,h in expected.items():
        assert digest(downloads/name)==h
        print('digest OK',name,h,flush=True)
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        assert len(names)==len(set(names)) and all(n.startswith('AI-Grand-Prix/') and '\\'not in n and '..'not in n.split('/') and not n.endswith(('.DS_Store','.command','.sh','.log')) for n in names)
        assert 'AI-Grand-Prix/打开大奖赛.html'in names
        assert all(len(n)<131 for n in names)
        if sys.platform=='darwin':sp.run(['/usr/bin/ditto','-x','-k',archive,test],check=True)
        else:z.extractall(test)
        for e in z.infolist():
            assert (test/e.filename).stat().st_size==e.file_size,e.filename
        print('Extracted',len(names),'entries',flush=True)
    probe.PORT=test/'AI-Grand-Prix/打开大奖赛.html'
    probe.QC=test/'qa'
    probe.QC.mkdir(exist_ok=True)
    actions.QC=probe.QC
    assets=probe.PORT.parent/'资源'
    assert len(list(assets.rglob('*.mp4')))==14
    miss=test/'single/打开大奖赛.html'; miss.parent.mkdir(exist_ok=True);shutil.copyfile(probe.PORT,miss)
    with sync_playwright()as p:
        b=p.chromium.launch(executable_path=probe.chrome,headless=True,args=['--mute-audio','--disable-background-networking'])
        pg=b.new_page(offline=True);pg.goto(miss.as_uri(),wait_until='domcontentloaded');pg.wait_for_selector('#path-help',timeout=6000)
        print('PASS actionable help for incomplete extraction',flush=True);b.close()
    original=actions.start
    def offline(*a,**kw):
        browser,page=original(*a,**kw)
        page.context.set_offline(True)
        return browser,page
    actions.start=offline
    actions.main()
    print('PASS the full downloaded viewer in offline mode')
if __name__=='__main__':
    single()
    if '--lite'not in sys.argv:full()
