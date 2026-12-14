from pathlib import Path
import json,sys,time,os,traceback
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
QC=HERE.parent/'build/showcase-qc'
PORT=(Path(os.environ.get('APP_ROOT',str(HERE.parent/'build/showcase/AI大奖赛·互动完整版.app')))/'Contents/Resources/赛道/打开大奖赛.html').resolve()
chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
def start(p,w=1440,h=820):
    b=p.chromium.launch(executable_path=chrome,headless=True,args=['--enable-unsafe-swiftshader','--mute-audio','--disable-background-networking','--disable-extensions','--no-first-run'])
    pg=b.new_page(viewport={'width':w,'height':h},device_scale_factor=1,locale='zh-CN',accept_downloads=True)
    pg.set_default_timeout(6600)
    pg.on('pageerror',lambda error:print('PAGEERROR',str(error)[:210]))
    pg.on('console',lambda m:print('CONSOLE',m.type,m.text[:180]) if m.type=='error' else None)
    pg.on('requestfailed',lambda r:print('failed',r.failure,r.url[:108])if r.failure!='net::ERR_ABORTED' else None)
    pg.goto(PORT.as_uri(),wait_until='domcontentloaded',timeout=30000)
    pg.evaluate('document.fonts.ready')
    return b,pg
def room(pg,k):
    pg.wait_for_selector('#room-'+k+'[data-ready=yes]',timeout=20000)
    f=pg.query_selector('#room-'+k).content_frame()
    f.evaluate('document.fonts.ready')
    if k in ('director','flight','race','board','bench'):
        f.wait_for_function("document.querySelector('video').readyState>=2&&!document.querySelector('video').seeking")
    if k in ('garage','wheel','track'):
        f.wait_for_function("document.body.dataset.state==='ready'",timeout=24000)
    return f
def capture(pg,k):
    pg.wait_for_timeout(210)
    pg.screenshot(path=QC/(k+'.jpg'),type='jpeg',quality=88,timeout=20000)
def screen(pg,k,w):
    pg.evaluate('k=>window.ngpRoute(k)',k)
    id=k.split('/')[0]
    f=room(pg,id)if id!='library'else pg
    if k.startswith('library/'):
        if k.split('/')[1] in ('hd','clean'):f.wait_for_function('document.querySelector("#movie").readyState>=2')
        else:f.wait_for_function('document.querySelector("#still").naturalWidth>0')
    print('SHOW',w,k,f.evaluate('''()=>[innerWidth,innerHeight,document.body.scrollWidth,document.documentElement.scrollHeight,document.querySelector("#error:not([hidden])")?.textContent||'',document.querySelector("#serial")?.textContent||'',document.querySelector("video")?.currentTime,document.body.dataset.state]'''))
    capture(pg,'ui-'+str(w)+'-'+k.replace('/','-'))
def run():
    with sync_playwright() as p:
        b,pg=start(p)
        try:
            print('target',PORT,pg.title())
            print('layers',pg.evaluate('Object.keys(BOOTH.info)'))
            for w,h in [(1440,820),(390,812),(1280,712),(1024,690),(320,672),(1728,1040)]:
                pg.set_viewport_size({'width':w,'height':h})
                for k in (['director','race','flight','garage','bench','wheel','board','library/s08','library/c63','library/p2','library/hd'] if w in (1440,390) else ['director','garage','library/s08']):
                    try:screen(pg,k,w)
                    except Exception as e:
                        print('FAIL',k,str(e)[:230])
                        capture(pg,'fail-'+str(w)+'-'+k.replace('/','-'))
            pg.evaluate("ngpRoute('director')");pg.locator('#syncButton').click();pg.wait_for_selector('#targets button')
            capture(pg,'sync');pg.locator('#helpButton').click();capture(pg,'help')
        finally:b.close()
if __name__=='__main__':run()
