from pathlib import Path
import sys,time,json
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parents[2]/'build'/'trackview'
f=(D/'自由机位.html').resolve().as_uri()
sw='sw' in sys.argv
log=[]
def status(*args):print(*args,flush=True)
with sync_playwright() as p:
    opts=['--disable-background-networking','--mute-audio','--no-first-run']
    if sw:opts.extend(['--disable-gpu','--enable-unsafe-swiftshader'])
    browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True,args=opts)
    page=browser.new_page(viewport={'width':1440,'height':710})
    page.on('console',lambda msg:status(msg.type,msg.text[:500]))
    page.on('pageerror',lambda e:status('error',e))
    start=time.time()
    page.goto(f,wait_until='networkidle',timeout=120000)
    page.wait_for_function("document.body.dataset.state!=='loading'",timeout=120000)
    status('READY',time.time()-start,page.evaluate("({...document.body.dataset})"),page.evaluate('''()=>{let g=document.querySelector('canvas').getContext('webgl2'),e=g.getExtension('WEBGL_debug_renderer_info');return e&&g.getParameter(e.UNMASKED_RENDERER_WEBGL)}'''))
    def snap(tag):
        page.wait_for_timeout(300 if not sw else 690)
        page.screenshot(path=str(D/((('sw-' if sw else '')+str(tag))+'.jpg')),type='jpeg',quality=92,timeout=90000)
        status(tag,page.evaluate('''[document.body.scrollWidth,document.body.scrollHeight,{...document.body.dataset},document.getElementById("place").textContent,document.getElementById("speed").textContent]'''))
    def cue(h):
        page.evaluate("(h)=>window.postMessage({type:'ngp-cue',hash:h},'*')",h)
        if '/f' in h:
            page.wait_for_function("document.body.dataset.frame==='"+h.split('/f')[1]+"'",timeout=30000)
    snap('home')
    if page.evaluate("document.body.dataset.state!=='ready'"):sys.exit(1)
    if 'quick' not in sys.argv:
        for tag,h in [('chase','63/1/f121'),('front','63/3/f184'),('pair','63/2/f2581'),('bird','63/6/f2581'),('high','63/5/f1194'),('duel','63/4/f2581'),('legacy','03/2/f633'),('finish','63/2/f2821'),('stand','63/5/f46'),('glass','63/3/f2221')]:
            cue(h);snap(tag)
        cue('63/4/f431')
        page.locator('#play').click()
        page.wait_for_timeout(1340)
        status('run',page.evaluate("[document.body.dataset.frame,document.querySelector('audio').currentTime]"))
        page.locator('#play').click()
        page.mouse.move(710,300);page.mouse.down();page.mouse.move(540,426,steps=9);page.mouse.up()
        page.mouse.wheel(0,-102);snap('dragged')
        page.locator('#cars button[data-no="52"]').click()
        page.keyboard.press('3')
        snap('claude')
        for w,h in [(390,720),(320,585),(820,590),(1280,617)]:
            page.set_viewport_size({'width':w,'height':h})
            cue('63/4/f2581');snap('small-'+str(w))
    browser.close()
