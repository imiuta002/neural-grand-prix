import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {mkdir,access,writeFile} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import assert from 'node:assert/strict'
const board=process.argv.includes('--board'),pre=process.argv.includes('--preflight'),play=process.argv.includes('--play')
const rough=process.argv.includes('--rough')
const root=process.argv.includes('--root')?process.argv[process.argv.indexOf('--root')+1]:pre?'build/premiere':'../output/AI大奖赛·赛道特别版',dir=rough?'build/roughcheck':pre?'build/premierecheck':board?'build/boardcheck':'build/playcheck'
await mkdir(dir,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--mute-audio','--disable-gpu']})
const page=await browser.newPage({viewport:{width:1440,height:970},offline:true})
const errors=[]
page.on('pageerror',err=>errors.push(err.message))
page.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
page.on('request',request=>{if(request.url().startsWith('https:'))errors.push(request.url())})
try{
 await page.goto(pathToFileURL(resolve(root,board?'有声分镜.html':'分站回看.html')).href)
 await page.evaluate(async()=>{await document.fonts.ready; await Promise.all(Array.from(document.images,i=>i.decode()))})
 await page.waitForFunction(()=>document.querySelector('video').readyState>=1,null,{timeout:15000})
 assert.equal(await page.locator('.row').count(),13)
 const meta=await page.evaluate(()=>{const f=document.querySelector('video');return [f.videoWidth,f.videoHeight,f.duration]})
 assert.deepEqual(meta.slice(0,2),rough?[960,432]:pre||board?[1280,576]:[1920,864]);assert(Math.abs(meta[2]-3091/24)<.025)
 console.log('video',meta)
 const cc=await page.evaluate(()=>{const c=film.textTracks[0];let mode=c.mode;c.mode='hidden';let count=c.cues.length;c.mode=mode;return [mode,count]})
 assert.deepEqual(cc,['disabled',44])
 const all=await page.evaluate(()=>{const starts=cars.map(c=>frames[Math.round(c.seek*24)][5]); return [frames.length,shots.length,starts,frames[0][3],frames[frames.length-1][3]]});assert.deepEqual(all,[3091,48,Array.from({length:13},(_,i)=>i),13,1])
 const finale=await page.evaluate(()=>[cars[0].challenge,...[2709,2710,2830,2858,2859,2905].map(k=>frames[k-1][3])])
 assert.deepEqual(finale,[112.875,2,2,2,2,1,1])
 const layout=[]
 for(const [width,height] of [[1440,970],[1280,830],[981,850],[820,970],[390,844],[320,649]]){
   await page.setViewportSize({width,height})
   await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
   const result=await page.evaluate(()=>{
    const q=s=>document.querySelector(s)
    const h0=q('.facts').getBoundingClientRect().height
    const prev=q('#speed').textContent
    q('#speed').textContent='317'
    const h1=q('.facts').getBoundingClientRect().height
    q('#speed').textContent=prev
    if(Math.abs(h1-h0)>2)throw new Error('Telemetry height unstable')
    const overflow=[...document.querySelectorAll('.row,.copy,.tools,.name,.context,.switch,.facts,.namebox,.tag,.key,.filmstrip,.insert-heading,.extras')].filter(n=>n.scrollWidth>n.clientWidth+2).map(n=>n.className)
    return {width:innerWidth,overflow,excess:document.documentElement.scrollWidth-innerWidth,height:document.documentElement.scrollHeight,filmWidth:Math.round(q('video').getBoundingClientRect().width)}
   })
   layout.push(result)
   console.log(JSON.stringify(result))
   if([1440,390,981,320].includes(width))await page.screenshot({path:dir+'/program-'+width+'.jpg',type:'jpeg',quality:91,fullPage:width===1440||width===320||width===390})
 }
 await page.setViewportSize({width:1440,height:970})
 await page.click('#launch')
 await page.waitForFunction(()=>film.currentTime>.12)
 await page.evaluate(()=>film.pause())
 const entry=await page.locator('.row .name').allTextContents()
 assert(entry[0].startsWith('GPT-6.3')&&entry[1].startsWith('Claude Fable'))
 const scoring=await page.evaluate(()=>[document.querySelector('#metric').textContent,document.querySelector('.row .val').textContent,cars[12].score,cars[12].aa_score,cars[12].index,cars[12].aa_index,cars[12].grid,cars[12].finish])
 assert.deepEqual(scoring,['片中综合分','66.0',66,64,1,2,13,1])
 await page.click('[data-sort="finish"]')
 assert((await page.locator('.row .name').first().innerText()).startsWith('GPT-6.3'))
 const tests=[]
 for(let i=0;i<13;i++){
    await page.click('.row[data-id="'+i+'"]')
    await page.waitForFunction(i=>!film.seeking&&film.currentTime>=cars[i].seek-.03&&Math.abs(film.currentTime-cars[i].seek)<1,i,{timeout:15000})
    const test=await page.evaluate(i=>{film.pause();tick();return [selected.id,film.currentTime,cars[i].seek,document.querySelector('#rank').textContent,document.querySelector('#model').textContent]},i)
    const carFile=await page.evaluate(()=>[document.querySelector('#garage').getAttribute('href'),String(selected.number).padStart(2,'0')]);assert.equal(carFile[0],'13车·围场车库.html#'+carFile[1])
    if(!pre&&(i===10||i===12)){
      const [garage]=await Promise.all([page.context().waitForEvent('page',{timeout:30000}),page.click('#garage')])
      await garage.waitForFunction(()=>document.body.dataset.state==='ready')
      assert.equal(await garage.locator('figure').getAttribute('data-no'),carFile[1])
      assert.equal(await page.locator('video').evaluate(v=>v.paused),true)
      await garage.close()
    }
    const current=await page.evaluate(()=>[nodes.shot.textContent,nodes.release.href,nodes.release.textContent,nodes.detail.textContent])
    assert(current[0].includes('极慢镜')&&current[1].startsWith('https://')&&current[2].includes('首发')&&current[3].length>15,[i,current])
    await page.click('#watchDuel')
    await page.waitForFunction(i=>!film.seeking&&film.currentTime>=cars[i].challenge-.045&&Math.abs(film.currentTime-cars[i].challenge)<1.1,i,{timeout:9000})
    const dual=await page.evaluate(i=>{film.pause();tick();return [selected.id,film.currentTime,cars[i].challenge]},i)
    assert(dual[0]===i)
    tests.push({test,current,dual})
    assert(test[0]===i && Math.abs(test[1]-test[2])<1)
 }
 await page.click('[data-sort="index"]')
 await page.setViewportSize({width:390,height:844})
 await page.click('.row[data-id="0"]')
 await page.waitForFunction(()=>!film.seeking&&film.currentTime>=108.87)
 await page.evaluate(()=>{film.pause();tick()})
 await page.screenshot({path:dir+'/program-duel.jpg',quality:90})
 await page.click('[data-jump="106.875"]')
 await page.waitForFunction(()=>!film.seeking&&film.currentTime>=106.87&&film.currentTime<108.85)
 await page.evaluate(()=>{film.pause();tick()})
 assert.equal(await page.locator('#rank').innerText(),'P2')
 assert.equal(await page.locator('#rival').innerText(),'Claude')
 await page.click('[data-jump="122.59"]')
 await page.waitForFunction(()=>!film.seeking&&film.currentTime>=122.59)
 await page.evaluate(()=>{film.pause();tick()})
 assert((await page.locator('#rank').innerText())==='P1')
 const inserts=[]
 for(const [k,id] of [[224,9],[326,12],[945,12],[1348,12],[2240,2],[2324,12],[2530,12]]){
   const b='[data-first="'+k+'"]'
   await page.click(b)
   const t=(k-1)/24
   await page.waitForFunction(a=>!film.seeking&&film.currentTime>=a-.0001&&film.currentTime<a+1,t,{timeout:12000})
   const state=await page.evaluate((sel)=>{
      film.pause();tick()
      const r=film.getBoundingClientRect()
      return [nodes.shot.textContent,selected.id,film.currentTime,document.querySelector(sel).getAttribute('aria-current'),r.top,r.bottom]
   },b)
   assert.equal(state[1],id);assert.equal(state[3],'true')
   assert(state[4]>=-.5&&state[5]<=845)
   inserts.push(state)
 }
 assert.equal(await page.locator('a[href="决胜弯·导播台.html"]').count(),2)
 assert.equal(await page.locator('a[href="05号·拆解台.html"]').count(),1)
 assert.equal(await page.locator('a[href="穿越机·计时台.html"][data-external]').count(),1)
 assert.equal(await page.locator('a[href="AI大奖赛·22秒导播剪辑4K.mp4"]').count(),1)
 await page.click('#explain')
 assert(await page.locator('details').evaluate(el=>el.open))
 assert(await page.locator('summary').evaluate(el=>document.activeElement===el))
 assert.deepEqual(errors,[])
 assert(layout.every(r=>!r.excess&&!r.overflow.length),JSON.stringify(layout))
 if(!pre){
   for(const local of await page.locator('a').evaluateAll(es=>es.map(e=>e.getAttribute('href')).filter(x=>!x.startsWith('https:')&&!x.startsWith('#'))))await access(join(root,local.split('#')[0]))
 }
 await page.click('.row[data-id="12"]')
 await page.waitForFunction(()=>!film.seeking&&film.currentTime>35.62&&film.currentTime<36.5)
 await page.evaluate(()=>{film.pause();tick()})
 assert.equal(await page.locator('#model').innerText(),'GPT-6.3 Astra')
 await page.click('#watchIntro')
 await page.waitForFunction(()=>!film.seeking && film.currentTime<36.5 && film.currentTime>35.31)
 await page.evaluate(()=>film.pause())
 const report={meta,layout,tests,errors,cc,all,scoring,inserts}
 if(play){
   await page.setViewportSize({width:1440,height:970})
   await page.evaluate(()=>window.scrollTo(0,0))
   await page.click('[data-jump="0"]')
   await page.waitForFunction(()=>film.ended,null,{timeout:178000})
   report.playback=await page.evaluate(()=>{const q=film.getVideoPlaybackQuality();return {ended:film.ended,t:film.currentTime,position:nodes.rank.textContent,total:q.totalVideoFrames,dropped:q.droppedVideoFrames,error:film.error}})
   console.log(report.playback)
   assert(report.playback.ended && !report.playback.error && report.playback.position==='P1')
 }
 await writeFile(dir+'/programme-test.json',JSON.stringify(report,null,2))
 console.log('All 13 introductions + 13 race seek targets, seven inserts, both sorts, 6 layouts and film metadata verified.')
}finally{
 if(errors.length)console.log(errors)
 await browser.close()
}
