import {chromium} from 'playwright-core'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile,readFile} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const proof=process.argv.includes('--proof'),peek=process.argv.includes('--screens')
const root=process.argv.includes('--root')?process.argv[process.argv.indexOf('--root')+1]:proof?'build/pursuit-print/proof':'../output/AI大奖赛·赛道特别版'
const web=join('build','pursuit-print',proof?'ui-test':'ui')
await mkdir(web,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
 args:['--disable-background-networking','--mute-audio','--disable-background-timer-throttling']})
const page=await browser.newPage({offline:true,acceptDownloads:true,viewport:{width:1440,height:935}})
page.setDefaultTimeout(20000)
const issues=[],sizes=[]
page.on('pageerror',e=>{issues.push(e.message);console.error(e.message)})
page.on('console',m=>{if(m.type()==='error')issues.push(m.text().slice(0,200))})
page.on('request',r=>{if(/^https?:/.test(r.url()))issues.push(r.url())})
const data=JSON.parse(await readFile('build/pursuit-print/clock.json'))
const state=async()=>page.evaluate(()=>{
 const $=q=>document.querySelector(q),v=$('video')
 const order=[...document.querySelectorAll('.car')].sort((a,b)=>a.getBoundingClientRect().top-b.getBoundingClientRect().top)
 return {frame:+$('#frame').textContent.slice(1),display:$('#time').textContent,pos:$('#rank').textContent,decoded:Math.min(2880,Math.floor(v.currentTime*60+.0002)+1),
        kmh:+$('#speed').textContent,z:+$('#height').textContent,mm:+$('#lens').textContent,rate:v.playbackRate,muted:v.muted,loop:v.loop,paused:v.paused,
        order:order.map(c=>c.dataset.no),level:order.filter(c=>c.classList.contains('same')).map(c=>c.dataset.no),gap:order.find(c=>c.dataset.no==='52').querySelector('.distance').textContent}
})
const key=k=>page.keyboard.press(k)
const wait=async n=>page.waitForFunction(f=>{const q=s=>document.querySelector(s),v=q('video')
 return !v.seeking&&v.readyState>=2&&Math.min(2880,Math.floor(v.currentTime*60+.0002)+1)===f&&Number(q('#seek').value)===f},n)
const test=async n=>{
 await wait(n)
 const s=await state(),r=data.rows[n-1],correct=data.cars.map((c,i)=>[c.no,r[7+3*i]]).sort((a,b)=>b[1]-a[1]).map(c=>c[0])
 assert.deepEqual([s.frame,s.decoded,s.kmh,s.z,s.mm],[n,n,r[1],r[2]/100,r[3]/10])
 assert.deepEqual(s.order,correct)
 assert.equal(s.pos,'P'+(correct.indexOf('63')+1))
 assert(s.paused)
 return s
}
const shot=async(n,fullPage=false)=>page.screenshot({path:join(web,n+'.jpg'),type:'jpeg',quality:90,fullPage})
const layout=async(w,h)=>{
 await page.setViewportSize({width:w,height:h})
 await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
 const res=await page.evaluate(()=>{
   const q=s=>document.querySelector(s),r=s=>q(s).getBoundingClientRect()
   const btn=[...document.querySelectorAll('button,a')].map(e=>[e.id||e.dataset.no||e.textContent,e.getBoundingClientRect()]).filter(a=>a[1].width>0)
   const fail=btn.filter(([s,v])=>v.x<-.5||v.right>innerWidth+.6||v.width<24||v.height<24||btn.some(([t,z])=>t!==s&&Math.min(v.right,z.right)-Math.max(v.left,z.left)>1&&Math.min(v.bottom,z.bottom)-Math.max(v.top,z.top)>1)).map(a=>a[0])
   const text=[...document.querySelectorAll('.team,.car,.figures>div:not(.map),#time,.output button')].filter(el=>el.scrollWidth>el.clientWidth+1).map(c=>[c.textContent.slice(0,22),c.clientWidth,c.scrollWidth])
   const vid=r('#monitor')
   return {w:innerWidth,h:innerHeight,scroll:document.documentElement.scrollWidth,stageWidth:vid.width,controls:Math.ceil(r('.transport').bottom),fail,text,
           canvas:r('#formation').width,foot:Math.ceil(r('main').bottom),onpage:Math.abs(vid.width/vid.height-20/9)<.01}
 })
 sizes.push(res)
 if([1440,1366,1080,991,768,695,390,320,844].includes(w)||res.fail.length||res.text.length>0||res.scroll>w+1)await shot('width-'+w,true)
 if(res.fail.length||res.text.length||res.scroll>w+1||res.controls>h+1||!res.onpage)console.log('LAYOUT',JSON.stringify(res).slice(0,360))
 if(!peek){assert(res.onpage&&res.scroll<=w+1&&!res.fail.length&&!res.text.length&&res.controls<=h+1,JSON.stringify(res))}
}
try{
 const url=pathToFileURL(resolve(root,'穿越机·计时台.html')).href
 await page.goto(url,{waitUntil:'domcontentloaded',timeout:120000})
 await page.waitForFunction(()=>document.body.dataset.plan==='ready'&&document.querySelector('video').readyState>=2)
 const info=await page.evaluate(()=>{const v=document.querySelector('video');return [v.videoWidth,v.videoHeight,v.duration]})
 assert.deepEqual(info,proof?[960,432,48]:[1920,864,48])
 await test(1);await shot('grid',true)
 await page.click('[data-at="2581"]')
 await test(2581)
 await shot('duel',true)
 for(const [w,h]of [[1690,995],[1440,935],[1366,768],[1280,800],[1194,834],[1121,769],[1080,735],[991,740],[990,780],[901,655],[834,1194],[768,1024],[696,876],[695,890],[600,900],[551,733],[530,835],[430,800],[393,852],[390,844],[375,667],[360,635],[320,568],[844,390],[740,360],[568,320]])await layout(w,h)
 console.log('LAYS',sizes.length)
 if(!peek){
 await page.setViewportSize({width:1440,height:935})
 await page.evaluate(()=>scrollTo(0,0))
 const points=[]
 for(const [n,i]of data.events){
   await page.locator('.car[data-no="'+data.cars[i].no+'"]').click()
   const at=await test(n);assert.deepEqual(at.level,[data.cars[i].no])
   await key('ArrowLeft');const prev=await test(n-1)
   await key('ArrowRight');await wait(n);await key('ArrowRight')
   const after=await test(n+1)
   assert.equal(prev.pos,at.pos);assert.notEqual(at.pos,after.pos)
   points.push([n,i,at.pos,after.pos,at.gap,after.gap])
 }
 assert.deepEqual(points.at(-1).slice(2,5),['P2','P1','并排'])
 await key('[');await test(2581);await key('[');await test(2101);await key(']');await test(2581)
 await page.click('[data-at="2821"]');await test(2821)
 await page.click('[data-at="1081"]');await test(1081);await shot('orbit',true)
 await page.click('.car[data-no="63"]');await test(121)
 await key('Home');await test(1);await key('End');await test(2880)
 await key('m');await key('l');await page.click('[data-speed=".25"]')
 const changes=await state();assert(changes.muted&&changes.loop&&changes.rate===.25)
 await key('l');await key('m');await page.click('[data-speed="1"]')
 await key('f');await page.waitForFunction(()=>document.fullscreenElement||document.querySelector('#deck').classList.contains('cinema'))
 await page.waitForTimeout(250);await shot('full')
 await key('f');await page.waitForFunction(()=>!document.fullscreenElement&&!document.querySelector('#deck').classList.contains('cinema'))
 await page.setViewportSize({width:390,height:844})
 await page.locator('.car[data-no="52"]').click()
 await test(2581);await shot('touch')
 await page.setViewportSize({width:1440,height:935})
 await page.evaluate(()=>scrollTo(0,0))
 await key('Home');await test(1)
 const [d]=await Promise.all([page.waitForEvent('download'),page.click('#save')])
 const filename=await d.path(),hash=async f=>createHash('sha256').update(await readFile(f)).digest('hex')
 const sha=await hash(filename);assert.equal(sha,await hash(join('build/pursuit-print',proof?'timing-preview.mp4':'timing.mp4')))
 await d.delete()
 console.log('DOWNLOAD',sha)
 await page.evaluate(()=>{
   window.monitorPlayback={seek:0,pause:0,play:0,rank:[],backward:0,draw:0,last:0};
   const m=window.monitorPlayback,v=document.querySelector('video'),f=document.querySelector('#frame'),p=document.querySelector('#rank')
   for(const [e,t] of [['seeking','seek'],['pause','pause'],['play','play']])v.addEventListener(e,()=>m[t]++)
   new MutationObserver(()=>{const k=Number(f.textContent.slice(1));if(k<m.last)m.backward++;m.last=k;m.draw++
   if(!m.rank.length||m.rank.at(-1)[1]!==p.textContent)m.rank.push([k,p.textContent])}).observe(f,{childList:true,subtree:true,characterData:true})
 })
 await key('Space')
 await page.waitForFunction(()=>document.querySelector('video').ended,null,{timeout:80000})
 const live=await page.evaluate(()=>window.monitorPlayback)
 console.log('OFFLINE',JSON.stringify(live))
 assert.equal(live.seek,0);assert.equal(live.play,1);assert.equal(live.backward,0);assert.equal(live.last,2880)
 assert.deepEqual(live.rank.map(x=>x[1]),Array.from({length:13},(_,i)=>'P'+(13-i)))
 assert.deepEqual(issues,[])
 await writeFile(join(web,'page.json'),JSON.stringify({info,sizes,points,sha,live,issues},null,2))
 }
}finally{await browser.close()}
console.log('PASS')
// Chrome's updater can inherit the test browser's stderr pipe on macOS.
// All assertions, report writes and browser shutdown are complete here.
// Let this standalone CLI finish even if that unrelated pipe stays open.
setTimeout(()=>process.exit(process.exitCode??0),1500).unref()
