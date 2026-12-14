// Operate the real offline controls, including opening the other angle
// directly from the feature, rather than assigning either video time here.
import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile,readFile} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import assert from 'node:assert/strict'
const proof=process.argv.includes('--proof'),shot=process.argv.includes('--screens')
const dir='build/pursuit-print', target=join(dir,proof?'ui-test':'ui')
const root=process.argv.includes('--root')?process.argv[process.argv.indexOf('--root')+1]:proof?dir+'/proof':'../output/AI大奖赛·赛道特别版'
const data=JSON.parse(await readFile(dir+'/clock.json','utf8'))
const {first,last,main,flight,stamp}=data.match
const pageURL=s=>pathToFileURL(resolve(root,s+'.html')).href
await mkdir(target,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--mute-audio','--force-color-profile=srgb']})
const context=await browser.newContext({viewport:{width:1440,height:900},offline:true})
const page=await context.newPage(),errors=[],layouts=[],seeks=[],transitions=[],direct=[]
const monitor=p=>{
 p.on('pageerror',e=>errors.push(e.message))
 p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,150))})
 p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())})
 p.setDefaultTimeout(18000)
}
monitor(page)
const two=async(p=page)=>p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
const read=async(a,b,p=page)=>{
 await p.waitForFunction(([a,b])=>document.getElementById('match')?.dataset.shown===a+','+b,[a,b])
 await two(p)
 const result=await p.evaluate(()=>{
   const $=q=>document.querySelector(q)
   const films=[...document.querySelectorAll('.m-viewer video')]
   return {frames:films.map((v,j)=>Math.floor(v.currentTime*(j?60:24)+.001)+1),
     held:films.every(v=>!v.seeking&&v.paused&&v.readyState>=2&&v.muted)&&$('video').paused,
     pos:$('#m-rank').textContent,detail:$('#m-rival').textContent,
     link:$('#m-main-link').getAttribute('href'),seen:$('#match').open,offset:$('#m-offset').textContent,
     printed:[$('#m-master-n').textContent,$('#m-fpv-n').textContent].map(s=>+s.slice(1))}
 })
 assert(result.seen&&result.held)
 assert.deepEqual(result.frames,[a,b]);assert.deepEqual(result.printed,[a,b])
 assert.equal(result.link,'分站回看.html#frame='+a)
 assert.equal(result.pos,'P'+(13-data.events.filter(([f])=>f<b).length))
 const delta=Math.abs(stamp[a-first]/1000-(b-1)/.06)
 assert(delta<=25.001)
 seeks.push([a,b,result.pos,Math.round(delta*1000)/1000])
 return result
}
const fly=(n,p)=>read(main[n-1],n,p)
const film=(n,p)=>read(n,flight[n-first],p)
const click=q=>page.locator(q).click()
const key=k=>page.keyboard.press(k)
const snap=file=>page.screenshot({path:join(target,'match-'+file+'.jpg'),quality:91,type:'jpeg'})
const layout=async(w,h)=>{
 await page.setViewportSize({width:w,height:h});await two()
 const r=await page.evaluate(()=>{
  const dlg=document.getElementById('match'),q=s=>[...dlg.querySelectorAll(s)]
  const controls=q('button,a').map(el=>[el.id||el.textContent,el.getBoundingClientRect()]).filter(([,r])=>r.width)
  const clashes=controls.filter(([k,r],i)=>r.width<23||r.height<23||r.left<-.5||r.right>innerWidth+.5||
     controls.some(([,z],j)=>i!==j&&Math.min(r.right,z.right)-Math.max(r.left,z.left)>1&&Math.min(r.bottom,z.bottom)-Math.max(r.top,z.top)>1)).map(([k])=>k)
  const crop=q('.m-cap,.m-jog,.m-head,.m-readout,.m-quick,#m-opponents button,#m-opponents small').filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>[e.textContent.trim().slice(0,13),e.scrollWidth-e.clientWidth])
  const frames=q('.m-viewer').map(d=>d.getBoundingClientRect())
  return {w:innerWidth,h:innerHeight,overflow:dlg.scrollWidth-dlg.clientWidth,crop,clashes,foot:Math.ceil(q('.m-line')[0].getBoundingClientRect().bottom),aspect:frames.every(o=>Math.abs(o.width/o.height-20/9)<.01)}
 })
 if(r.crop.length||r.clashes.length||r.overflow||!r.aspect||r.foot>r.h+4||[1440,390,320,768,844,1366].includes(w))await snap(String(w))
 if(r.crop.length||r.clashes.length||r.overflow||r.foot>r.h+4)console.log('CHECK',r)
 if(!shot)assert(r.aspect&&!r.crop.length&&!r.clashes.length&&!r.overflow,JSON.stringify(r))
 layouts.push(r)
}
try{
 await page.goto(pageURL('穿越机·计时台'),{waitUntil:'domcontentloaded',timeout:120000})
 await page.waitForFunction(()=>document.body.dataset.plan==='ready'&&document.querySelector('video').readyState>=2)
 assert.equal(await page.locator('video').count(),1)
 await click('#compare')
 const title=await fly(2581)
 assert.equal(title.offset,'同一时刻');assert.equal(title.detail,'与 52 号并排')
 await snap('duel')
 for(const [w,h] of [[2048,1152],[1680,1050],[1440,900],[1366,768],[1280,720],[1194,834],[1097,700],[1021,678],[1020,735],[990,780],[900,655],[844,1090],[768,1024],[696,876],[695,890],[615,900],[551,733],[475,845],[430,800],[393,852],[390,844],[375,667],[360,635],[320,568],[844,390],[740,360],[568,320]])await layout(w,h)
 console.log('PAIRED LAYOUTS',layouts.length)
 if(!shot){
  await page.setViewportSize({width:1440,height:900})
  await key('ArrowLeft');await fly(2580);await key('ArrowRight');await fly(2581)
  await key('Period');await film(2859)
  await key('Comma');await film(2858)
  await click('#m-back');await film(2857)
  await click('#m-step');await film(2858)
  for(const [n,i]of data.events){
    await click('[data-encounter="'+n+'"]');const at=await fly(n)
    assert.equal(at.detail,'与 '+data.cars[i].no+' 号并排')
    await click('#m-fback');const pre=await fly(n-1)
    await key('ArrowRight');await fly(n)
    await click('#m-fstep');const post=await fly(n+1)
    assert.equal(at.pos,pre.pos);assert.notEqual(post.pos,pre.pos)
    transitions.push([n,i,main[n-1],at.pos,post.pos])
  }
  for(const n of [963,1385,2267,2355,2590]){
    await click('[data-main="'+n+'"]');await film(n);await snap(n)
  }
  for(const n of [121,2821]){
    await click('[data-dual="'+n+'"]');await fly(n)
  }
  await key('Home');await fly(1);assert(await page.isDisabled('#m-back'));assert(await page.isDisabled('#m-fback'))
  await key('End');await fly(2880);assert(await page.isDisabled('#m-fstep'))
  await key('[');await fly(2821);await key('[');await fly(2581)
  await key(']');await fly(2821)
  await page.locator('#m-scrub').fill('1760');await fly(1760)
  await key('Escape')
  await page.waitForFunction(()=>!document.getElementById('match').open&&!document.querySelector('video').seeking&&document.getElementById('frame').textContent==='F1760')
  await key('c');await fly(1760)
  await click('#m-play')
  await page.waitForFunction(()=>!document.getElementById('match').open&&!document.querySelector('video').paused&&document.querySelector('video').currentTime>29.6)
  await click('#compare');await page.waitForFunction(()=>!!document.getElementById('match').dataset.shown)
  const baseline=await page.evaluate(()=>[...document.querySelectorAll('video')].every(v=>v.paused))
  assert(baseline)
  await click('#m-close')
  await page.goto(pageURL('穿越机·计时台')+'#pair2581');await fly(2581)
  const [filmPage]=await Promise.all([context.waitForEvent('page'),click('#m-main-link')])
  monitor(filmPage)
  await filmPage.waitForFunction(()=>!film.seeking&&film.paused&&document.getElementById('counter').textContent==='F2858')
  assert.equal(await filmPage.locator('#rank').innerText(),'P2')
  await page.close()
  for(const n of [1,373,374,422,896,897,2830,2858,2859,2972,2995,2996,3091]){
   await filmPage.locator('#scrubber').fill(String(n))
   await filmPage.waitForFunction(n=>!film.seeking&&film.paused&&Math.abs(film.currentTime*24-(n-.5))<.1,n)
   const inRange=n>=first&&n<=last
   assert.equal(await filmPage.isVisible('#matchLink'),inRange)
   if(inRange)assert.equal(await filmPage.locator('#matchLink').getAttribute('href'),'穿越机·计时台.html#main'+n)
   if(n===896||n===2859){
    const [other]=await Promise.all([context.waitForEvent('page',{timeout:60000}),filmPage.click('#matchLink')])
    monitor(other)
    const r=await film(n,other);direct.push([n,r.pos])
    if(n===896){
      await other.keyboard.press('Period');await film(897,other)
      await other.keyboard.press('Comma');await film(896,other)
    }
    await other.close()
   }
  }
  await filmPage.close()
  assert(!errors.length,JSON.stringify(errors))
  await writeFile(join(target,'match.json'),JSON.stringify({layouts,seeks,transitions,direct,errors},null,2))
  console.log('PASS',seeks.length,'decoded pairs,',transitions.length,'lead checks,',direct.length,'round trips')
 }
}finally{if(errors.length)console.log(errors);await browser.close()}
