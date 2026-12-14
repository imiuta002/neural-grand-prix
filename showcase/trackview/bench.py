from pathlib import Path
import time,sys
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parents[2]/'build'/'trackview'
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True,args=['--disable-background-networking','--mute-audio'])
    page=browser.new_page(viewport={'width':1440,'height':710},device_scale_factor=2)
    page.on('console',lambda msg: print(msg.type,msg.text[:400],flush=True))
    page.on('pageerror',lambda e:print('err',e,flush=True))
    page.goto((D/'自由机位.html').as_uri(),wait_until='networkidle',timeout=120000)
    page.wait_for_function("document.body.dataset.state==='ready'",timeout=20000)
    print(page.evaluate('[document.querySelector("canvas").width,document.querySelector("canvas").height]'),flush=True)
    for cam,frame in [(1,1),(4,635),(3,124),(5,1667),(6,1384),(2,2440),(4,2512)]:
        page.evaluate("h=>postMessage({type:'ngp-cue',hash:h},'*')",f'63/{cam}/f{frame}')
        page.wait_for_function(f"document.body.dataset.frame==='{frame}'",timeout=6000)
        result=page.evaluate('''async()=>{const q=s=>document.querySelector(s),f=()=>Number(document.body.dataset.frame);let m=[],u=performance.now();q('#play').click();await new Promise(done=>{function draw(t){m.push([t,f()]);if(t-u<1550)requestAnimationFrame(draw);else done()}requestAnimationFrame(draw)});q('#play').click();const unique=new Set(m.map(p=>p[1])).size;return [m.length,unique,Math.round(1000*(unique-1)/(m.at(-1)[0]-m[0][0])),f(),q('#score').currentTime] }''')
        print(cam,frame,result,flush=True)
    browser.close()
