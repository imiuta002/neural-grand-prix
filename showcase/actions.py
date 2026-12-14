"""Production-use paths through the actual offline portal with Playwright."""
from probe import *
import hashlib
def main():
    with sync_playwright() as p:
        b,pg=start(p,1440,855)
        logs=[];bad=[]
        pg.on('pageerror',lambda e:bad.append(str(e)))
        pg.on('console',lambda m:bad.append(m.text[:140]) if m.type=='error' else None)
        pg.on('request',lambda r:bad.append('network '+r.url[:60]) if r.url.startswith('http') else None)
        def check(s,t):
            if not s:raise AssertionError(t)
            logs.append(t);print('PASS',t,flush=True)
        def mainroom(k):
            pg.locator('#rooms [data-room="'+k+'"]').click()
            return room(pg,k)if k!='library' else pg
        def go(k):pg.evaluate('(s)=>ngpRoute(s)',k);return room(pg,k.split('/')[0])if not k.startswith('library') else pg
        def same(label):
            pg.locator('#syncButton').click()
            pg.locator('#targets button',has_text=label).click()
        def videoReady(f):
            f.wait_for_function("!document.querySelector('video').seeking&&document.querySelector('video').readyState>=2")
        def held(f,query,val):
            f.wait_for_function('([q,x])=>document.querySelector(q)?.textContent===x',arg=[query,str(val)])
        def qaOpen():
            d=room(pg,'director')
            check(d.locator('#serial').text_content()=='F2858' and d.locator('#white').text_content()=='P2','Opens in 4-up at the precise side-by-side mark')
            for n in range(1,5):
                d.locator('[data-tile="'+str(n)+'"]').click()
                assert d.locator('#screen').get_attribute('data-cam')==str(n)
                assert d.locator('#serial').text_content()=='F2858'
                d.locator('#one').click()
            d.locator('#next').click();held(d,'#serial','F2859')
            check(d.locator('#white').text_content()=='P1' and d.locator('#dist').text_content()=='0.08','Four click-to-enlarge feeds and the next frame puts 63 ahead by eight centimetres')
            d.locator('#runAll').click()
            d.wait_for_function("document.querySelector('video').currentTime>.08&&document.querySelector('video').currentTime<3")
            d.locator('[data-view="3"]').click();d.locator('[data-rate=".25"]').click()
            check(d.evaluate("!document.querySelector('video').paused&&document.querySelector('video').playbackRate===.25"),'Live changes preserve playback and quarter speed')
            d.locator('[data-f="2858"]').click();d.locator('[data-view="0"]').click();videoReady(d)
            pg.locator('#syncButton').click();pg.locator('#targets button',has_text='完整比赛').wait_for()
            capture(pg,'sync-actions')
            pg.locator('#targets button',has_text='完整比赛').click()
            r=room(pg,'race');held(r,'#counter','F2858')
            assert r.locator('#rank').text_content()=='P2'
            r.locator('#matchLink').click()
            f=room(pg,'flight')
            f.wait_for_selector('#match[data-shown="2858,2581"]')
            check(len(pg.context.pages)==1,'Director to feature to dual-screen stays in one window at F2858 / F2581')
            opponents=f.locator('#m-opponents [data-encounter]')
            assert opponents.count()==12
            pairs=[]
            for i in range(12):
                a=opponents.nth(i);idx=int(a.get_attribute('data-encounter'));a.click()
                f.wait_for_function("n=>document.getElementById('match').getAttribute('data-shown')?.endsWith(','+n)",arg=idx)
                m=int(f.locator('#m-master-n').text_content()[1:])
                assert f.locator('#m-rank').text_content()=='P'+str(13-i)
                pairs.append([m,idx])
                f.locator('#m-fstep').click()
                f.wait_for_function("n=>document.getElementById('match').getAttribute('data-shown')?.endsWith(','+n)",arg=idx+1)
                assert f.locator('#m-rank').text_content()=='P'+str(12-i)
            check(len(pairs)==12 and pairs[-1]==[2858,2581],'All 12 paired overtakes hold the earlier race position then advance by one')
            print('PAIRS',pairs,flush=True);f.locator('#m-fback').click()
            f.wait_for_selector('#match[data-shown="2858,2581"]')
            same('自由视角')
            t=room(pg,'track')
            t.wait_for_function("document.body.dataset.frame==='2581'")
            held(t,'#place','P2');t.locator('#next').click();held(t,'#place','P1')
            for i in range(1,7):
                t.locator('[data-cam="'+str(i)+'"]').click()
                assert t.locator('body').get_attribute('data-camera')==str(i)
            for m,n in pairs:
                pg.evaluate("(n)=>ngpRoute('track/f'+n)",n)
                t.wait_for_function("n=>+document.body.dataset.frame===n",arg=n)
                idx=pairs.index([m,n])
                held(t,'#place','P'+str(13-idx))
                t.locator('#next').click()
                held(t,'#place','P'+str(12-idx))
            check(True,'All 12 passes agree with real-time 3D, all six camera presets respond')
            for btn in t.locator('#cars button').all():
                number=btn.get_attribute('data-no');btn.click()
                assert t.locator('#no').text_content()==number
            check(t.locator('#cars button').count()==13,'All 13 tracking targets can be selected')
            t.locator('[data-cam="4"]').click();t.locator('#pair').click()
            t.wait_for_function("document.body.dataset.frame==='2581'")
            z=t.locator('canvas').bounding_box();px=z['x']+z['width']*.45;py=z['y']+z['height']*.55
            pg.mouse.move(px,py);pg.mouse.down();pg.mouse.move(px+95,py-26,steps=7);pg.mouse.up()
            pg.mouse.wheel(0,-110)
            pg.wait_for_timeout(120);capture(pg,'track-drag')
            t.locator('#reset').click()
            capture(pg,'track-synced')
            t.locator('#play').click();t.wait_for_function('Number(document.body.dataset.frame)>2590')
            same('四机位导播')
            d.wait_for_function('Number(document.querySelector("#seek").value)>2858')
            check(t.locator('audio').first.evaluate('x=>x.paused'),'Switching from a live track view stops its sound and transfers the same race moment')
            return d,r,f,t
        def qaGallery():
            g=mainroom('library')
            checked=0
            for group in ['still','car','print','film']:
                g.locator('[data-group="'+group+'"]').click()
                for b in g.locator('#strip button').all():
                    key=b.get_attribute('data-key');b.click()
                    a=g.evaluate('k=>BOOTH.media.find(x=>x.key===k)',key)
                    if group=='film':
                        g.wait_for_function('document.getElementById("movie").readyState>=1')
                        g.evaluate('()=>{let v=document.getElementById("movie");v.currentTime=v.duration*.4}')
                        g.wait_for_function('()=>{let v=document.getElementById("movie");return !v.seeking&&v.readyState>=2&&v.currentTime>0}')
                        out=g.locator('#movie').evaluate('v=>[v.videoWidth,v.duration,decodeURIComponent(v.currentSrc).split("/").at(-1)]')
                        assert abs(out[1]-a['duration'])<.04 and out[0]>=1920,(key,out)
                        print('MOVIE',key,out)
                    else:
                        g.wait_for_function('a=>{let v=document.getElementById("still");return v.complete&&v.naturalWidth===a.w&&v.naturalHeight===a.h&&decodeURIComponent(v.currentSrc).endsWith(a.file)}',arg=a)
                    assert g.locator('#original').get_attribute('download')==a['file'].split('/')[-1]
                    checked+=1
            check(checked==42,'All 42 gallery originals load, all film previews seek, exact dimensions of all 31 images checked')
            go('library/s10');g.locator('#scale').click();assert g.locator('#scale').get_attribute('aria-pressed')=='true'
            g.locator('#big').click();g.wait_for_function('document.fullscreenElement||document.querySelector("#viewer").classList.contains("big")')
            g.locator('.leave').click();g.wait_for_function('!document.fullscreenElement&&!document.querySelector("#viewer").classList.contains("big")')
            g.locator('#into').click();be=room(g,'bench');held(be,'#serial','F265')
            be.locator('#inspect3d').click()
            sub=be.locator('#viewer').element_handle().content_frame()
            sub.wait_for_function("document.body.dataset.state==='ready'")
            sub.locator('#dyno').click();assert sub.locator('#dyno').get_attribute('aria-pressed')=='true'
            sub.locator('#exit').click();be.wait_for_function('!document.querySelector("#orbitLayer").open')
            check(True,'Zoom, fullscreen, 4K caliper still to the exact brake shot, embedded 3D and dynamometer')
            go('library/c52');g.locator('#into').click();ga=room(g,'garage')
            held(ga,'#raceNum','52')
            for btn in ga.locator('#rail button').all():
                v=btn.get_attribute('data-no');btn.click()
                ga.wait_for_function("id=>document.body.dataset.state==='ready'&&document.querySelector('figure').dataset.no===id",arg=v)
            for k in range(7):
                ga.locator('button[data-slot="'+str(k)+'"]').click()
                ga.wait_for_function("k=>document.querySelectorAll('button[data-slot]')[k].getAttribute('aria-pressed')==='true'||document.querySelectorAll('button[data-slot]')[k].getAttribute('aria-current')==='true'",arg=k)
            check(ga.locator('#rail button').count()==13,'All 13 garage cars and 7 inspection presets, including the brake')
            for n in ['03','52','63']:
                ga.locator('#rail button[data-no="'+n+'"]').click()
                ga.wait_for_function("n=>document.body.dataset.state==='ready'&&document.querySelector('#raceNum').textContent===n",arg=n)
                ga.locator('#followCar').click()
                tr=room(g,'track')
                target=g.evaluate('n=>BOOTH.battles[n]',n)
                tr.wait_for_function("([no,at])=>document.body.dataset.car===no&&+document.body.dataset.frame===at",arg=[n,target])
                tr.locator('#followCar').click()
                ga=room(g,'garage')
                held(ga,'#raceNum',n)
            check(True,'Direct links from garage into the track and back retain the selected 03, 52 and 63 cars')
            d=go('director/frame=2858')
            held(d,'#serial','F2858');d.locator('#followCar').click()
            tr=room(g,'track')
            tr.wait_for_function("document.body.dataset.car==='63'&&document.body.dataset.frame==='2581'")
            check(True,'Director to 3D advances to the same physical time, onboard 63')
            go('library/s11');g.locator('#into').click();f=room(g,'flight')
            held(f,'#frame','F1538');assert not f.locator('#match').evaluate('d=>d.open')
            go('library/s04');g.locator('#into').click();r=room(g,'race')
            held(r,'#counter','F1385')
            r.locator('header .tools .filmBridge').click();bb=room(g,'board')
            bb.locator('#launch').click();bb.wait_for_function('document.querySelector("video").currentTime>.1')
            mainroom('director');bb.wait_for_function('document.querySelector("video").paused')
            check(True,'Gallery to flight and feature, sound storyboard playback, no background audio')
        try:
            director,race,flight,track=qaOpen()
            qaGallery()
            check(not bad and len(pg.context.pages)==1,'No script errors, unrequested network traffic or stray windows')
            print('COMPLETE',len(logs))
        except Exception as e:
            print('FAILED',str(e)[:360],bad[:3]);traceback.print_exc(limit=5);capture(pg,'act-failed');raise
        finally:
            (QC/'interactions.json').write_text(json.dumps(dict(passed=logs,errors=bad),ensure_ascii=False,indent=2))
            b.close()
if __name__=='__main__':main()
