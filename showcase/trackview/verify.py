from pathlib import Path
import sys,time,json,base64,struct
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parents[2]/'build'/'trackview'
F=(D/'自由机位.html').as_uri()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True,args=['--disable-background-networking','--mute-audio'])
    page=browser.new_page(viewport={'width':1280,'height':618},device_scale_factor=1)
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.on('console',lambda msg: errors.append(msg.text) if msg.type=='error' else None)
    page.goto(F+'#f2581',wait_until='networkidle',timeout=120000)
    page.wait_for_function("document.body.dataset.state==='ready'",timeout=30000)
    def q(s):return page.locator(s)
    def f(n):page.wait_for_function(f"document.body.dataset.frame==='{n}'",timeout=5000)
    f(2581);assert q('#place').text_content()=='P2'
    q('#next').click();f(2582);assert q('#place').text_content()=='P1'
    q('#prev').click();f(2581);assert q('#place').text_content()=='P2'
    pairs=page.evaluate('raceData.events')
    for n,id in pairs:
        expected=2+id
        page.evaluate("f=>postMessage({type:'ngp-cue',hash:'f'+f},'*')",n);f(n)
        assert q('#place').text_content()==f'P{expected}'
        page.keyboard.press("ArrowRight");f(n+1)
        assert q('#place').text_content()==f'P{expected-1}'
    print('Verified 12 overtakes, 13 places',flush=True)
    page.evaluate("postMessage({type:'ngp-cue',hash:'63/4/f2581'},'*')");f(2581)
    with page.expect_download(timeout=15000) as info:
        q('#snap').click()
    tmp=D/'4k.png';info.value.save_as(str(tmp))
    dims=struct.unpack('>II',tmp.read_bytes()[16:24]);assert dims==(3840,1728)
    print('Photo',dims,tmp.stat().st_size,flush=True)
    q('#full').click();page.wait_for_function("document.fullscreenElement||document.getElementById('pit').classList.contains('cinema')")
    page.keyboard.press('f');page.wait_for_function("!document.fullscreenElement&&!document.getElementById('pit').classList.contains('cinema')")
    q('#play').click();page.wait_for_function('Number(document.body.dataset.frame)>2590')
    page.evaluate("postMessage({type:'ngp-pause'},'*')")
    page.wait_for_function('document.querySelector("audio").paused')
    a=page.evaluate("document.body.dataset.frame");page.wait_for_timeout(240);assert a==page.evaluate('document.body.dataset.frame')
    print('Playback, pause and fullscreen OK',flush=True)
    result=page.evaluate('''async()=>{
      const out=document.createElement("canvas"),src=document.getElementById('race');
      out.width=6*340;out.height=13*124;const ctx=out.getContext('2d');
      let log=[];
      const scene=async (c,k,n)=>{
         window.postMessage({type:"ngp-cue",hash:c.no+"/"+k+"/f"+n},"*");
         const tick=()=>new Promise(r=>requestAnimationFrame(r));
         for(let j=0;j<300;j++){
           await tick();let d=document.body.dataset;
           if(+d.frame===n&&+d.camera===k&&d.car===c.no&&j>1)break;
           if(j===299)throw Error('Unresponsive viewport');
         }
         return document.body.dataset.frame
      };
      for(const [i,c] of raceData.cars.entries()){
        const n=i===12?2581:c.match;
        for(let k=1;k<=6;k++){
          await scene(c,k,n);
          ctx.drawImage(src,(k-1)*340,(12-i)*124,338,122);
          log.push([c.no,k,n,document.getElementById('place').textContent]);
        }
      }
      return [out.toDataURL('image/jpeg',.9).split(',')[1],log,src.getContext('webgl2').getError()];
    }''')
    (D/'angles.jpg').write_bytes(base64.b64decode(result[0]));assert result[2]==0
    assert len(result[1])==78
    print('Camera presets × cars',len(result[1]),flush=True)
    print('Errors',errors,flush=True);assert not errors
    (D/'proof.json').write_text(json.dumps({'views':result[1],'points':pairs,'export':dims,'errors':errors},ensure_ascii=False,indent=1))
    browser.close()
