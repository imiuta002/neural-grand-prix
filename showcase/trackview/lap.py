from pathlib import Path
import json
from playwright.sync_api import sync_playwright
D=Path(__file__).resolve().parents[2]/'build'/'trackview'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True,args=['--disable-background-networking','--mute-audio'])
    pg=b.new_page(viewport={'width':1440,'height':710})
    errors=[]
    pg.on('pageerror',lambda e:errors.append(str(e)))
    pg.on('console',lambda m:errors.append(m.text[:160]) if m.type=='error' else None)
    pg.goto((D/'自由机位.html').as_uri(),wait_until='networkidle',timeout=120000)
    pg.wait_for_function("document.body.dataset.state==='ready'")
    pg.evaluate('''()=>{
       window.historyLap=[]; const get=s=>document.querySelector(s);
       new MutationObserver(()=>historyLap.push([performance.now(),Number(document.body.dataset.frame),Number(get("#place").textContent.slice(1)),get("#score").currentTime])).observe(document.body,{attributeFilter:['data-frame']});
       get('#play').click()
    }''')
    pg.wait_for_function('document.querySelector("audio").ended&&document.body.dataset.frame==="2880"',timeout=70000)
    arr=pg.evaluate("historyLap")
    count=len(arr)
    ranks=sorted({v[2] for v in arr})
    gaps=[b[1]-a[1] for a,b in zip(arr,arr[1:])]
    report=dict(fps=round(1000*(count-1)/(arr[-1][0]-arr[0][0]),2),minGap=min(gaps),maxGap=max(gaps),ranks=ranks,last=arr[-1],errors=errors)
    print(report,flush=True)
    (D/'lap.json').write_text(json.dumps(report))
    assert ranks==list(range(1,14)) and min(gaps)>=0 and arr[-1][2]==1 and not errors
    b.close()
