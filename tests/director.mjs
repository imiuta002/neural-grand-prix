import {chromium} from "playwright-core"
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile} from 'node:fs/promises'
import assert from 'node:assert/strict'
const proof=process.argv.includes('--proof'), peek=process.argv.includes('--screens')
const root=process.argv.includes('--root')?process.argv[process.argv.indexOf('--root')+1]:proof?'build/director/proof':'../output/AI大奖赛·赛道特别版'
const folder=join('build','director',proof?'preview-ui':'screen-ui')
await mkdir(folder,{recursive:true})
const b=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--mute-audio','--disable-background-timer-throttling','--allow-file-access-from-files','--disable-gpu']})
const page=await b.newPage({offline:true,viewport:{width:1440,height:900}})
const errors=[],results=[]
page.on('pageerror',e=>errors.push(e.message))
page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,190))})
page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())})
page.setDefaultTimeout(16000)
const key=k=>page.keyboard.press(k)
const wait=async n=>page.waitForFunction(m=>{const v=document.querySelector('video');return !v.seeking&&v.readyState>=2&&Math.min(2983,2710+Math.floor(v.currentTime*24+.0001))===m&&document.querySelector('#seek').value===String(m)},n)
const state=()=>page.evaluate(()=>{const q=k=>document.querySelector(k),v=q('video');return {f:Number(q('#seek').value),time:v.currentTime,r:q('#white').textContent,cm:Math.round(parseFloat(q('#dist').textContent)*100)*Number(q('#gap').dataset.side),kmh:+q('#kph').textContent,pause:v.paused,rate:v.playbackRate,muted:v.muted,loop:v.loop,cam:q('#screen').dataset.cam,place:q('#place').textContent,load:v.readyState,err:!q('#error').hidden}})
const shoot=async tag=>page.screenshot({path:join(folder,tag+'.jpg'),type:'jpeg',quality:91,fullPage:false})
const layout=async (w,h)=>{
 await page.setViewportSize({width:w,height:h})
 await page.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))})
 const sizes=await page.evaluate(()=>{
   const q=s=>document.querySelector(s),r=s=>q(s).getBoundingClientRect(),doc=document.documentElement
   const buttons=[...document.querySelectorAll('button:not(.tile)')].map(e=>[e.id||e.textContent,e.getBoundingClientRect()]).filter(a=>a[1].width>0)
   if(document.querySelectorAll('header').length!==1)throw Error('Duplicate header');const err=buttons.filter(([s,b])=>b.x<-.3||b.right>innerWidth+.3||b.width<24||b.height<24).map(a=>a[0])
   const out=buttons.filter(([s,b])=>buttons.some(([t,c])=>t!==s&&Math.min(b.right,c.right)-Math.max(b.left,c.left)>1&&Math.min(b.bottom,c.bottom)-Math.max(b.top,c.top)>1)).map(a=>a[0])
   const vis=['header','.row','#screen','.timebar','.transport'].map(s=>r(s)).filter(v=>v.height)
   return {width:innerWidth,height:innerHeight,scroll:doc.scrollWidth,heightScroll:doc.scrollHeight,stageW:Math.round(r('#screen').width),top:Math.round(r('#screen').top),controls:Math.ceil(r('.transport').bottom),err,out,rows:vis.every((v,i)=>!i||v.y>=vis[i-1].bottom-.5)}
 })
 console.log("LAYOUT",JSON.stringify(sizes))
 if([320,390,560,820,844,1280,1440].includes(w))await shoot('screen-'+w)
 if(!peek){
  assert(sizes.scroll<=w+1)
  assert(sizes.rows&&!sizes.err.length&&!sizes.out.length)
  assert(sizes.controls<=h+2||h<540&&w<h)
 }
 results.push(sizes)
}
try{
 await page.goto(pathToFileURL(resolve(root,'决胜弯·导播台.html')).href,{waitUntil:'domcontentloaded',timeout:90000})
 await page.waitForFunction(()=>document.querySelector('video').readyState>=2||document.querySelector('video').error)
 await page.evaluate(()=>document.fonts.ready)
 const meta=await page.evaluate(()=>{const v=document.querySelector('video');return [v.videoWidth,v.videoHeight,v.duration,v.error?.code||0]})
 console.log('DECODE',meta)
 assert.equal(meta[0],proof?1728:3840)
 assert(Math.abs(meta[2]-274/24)<.002)
 await wait(2710)
 await page.click('[data-f="2858"]')
 await wait(2858)
 for(const [w,h] of [[1440,900],[1690,960],[1280,830],[1366,768],[1100,700],[1000,695],[935,720],[901,650],[820,1180],[781,805],[768,1024],[658,790],[560,806],[430,930],[390,844],[375,667],[360,635],[320,568],[844,390],[740,360],[568,320]])await layout(w,h)
 await page.setViewportSize({width:1440,height:900})
 await page.locator('.tile[data-tile="4"]').click()
 await shoot('axle')
 if(!peek){
 const info=await state()
 assert.equal(info.place,'52 号 · 前轴横拍')
 assert.deepEqual([info.r,info.cm,info.kmh,info.pause,info.cam],['P2',0,276,true,'4'])
 await page.click('#one')
 await key('ArrowLeft');await wait(2857)
 const a=await state()
 assert.equal(a.cm,-8);assert.equal(a.r,'P2')
 await key('ArrowRight');await key('ArrowRight');await wait(2859)
 const c=await state();assert.equal(c.cm,8);assert.equal(c.r,'P1')
 for(let i=0;i<=4;i++){
   await key(String(i))
   const st=await state()
   assert.equal(st.time,c.time);assert.equal(st.cam,String(i));assert.equal(st.f,2859)
   const rect=await page.evaluate(()=>{
      const [a,b]=['#screen','video'].map(s=>document.querySelector(s).getBoundingClientRect())
      return [(b.left-a.left)/a.width,(b.top-a.top)/a.height,b.width/a.width,b.height/a.height].map(Math.round)
   })
   assert.deepEqual(rect,i===0?[0,0,1,1]:[i%2?0:-1,i>2?-1:0,2,2])
 }
 await key('5')
 assert.deepEqual([(await state()).cam,(await state()).time],['4',c.time])
 assert(await page.locator('[data-view="4"][data-live]').count()===1)
 await page.click('#one');assert.equal((await state()).cam,'0')
 await page.click('[data-view="5"]')
 const expectedCuts=[[2710,1],[2752,2],[2787,4],[2810,1],[2834,4],[2893,3],[2928,2],[2951,3]]
 const edges=[]
 for (const [a,view] of expectedCuts){
   for(const f of [a-1,a]){
     if(f<2710)continue
     const visible=expectedCuts.filter(([c])=>f>=c).at(-1)[1]
     await page.locator('#seek').evaluate((s,f)=>{s.value=String(f);s.dispatchEvent(new Event('input'))},f)
     await wait(f)
     assert.equal((await state()).cam,String(visible))
     assert(await page.locator('[data-view="'+visible+'"][data-live]').count()===1)
     edges.push([f,visible])
   }
 }
 await page.click('[data-f="2858"]');await wait(2858)
 await shoot('auto')
 for(const [w,h]of [[320,568],[390,844],[820,1180],[1440,900]]){
    await page.setViewportSize({width:w,height:h})
    await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
    await shoot('prog-'+w)
 }
 await page.click('[data-f="2972"]');await wait(2972)
 assert.equal((await state()).cm,1912)
 assert.equal((await state()).cam,'3')
 await page.click('#prev');await wait(2971)
 await page.click('#next');await wait(2972)
 for(let i=0;i<6;i++)await key('ArrowRight')
 await wait(2978)
 assert.equal((await state()).cm,1965)
 await key('Home');await wait(2710)
 assert.equal((await state()).cm,-1257)
 for(const rate of ['.25','.5','1']){
    await page.click('[data-rate="'+rate+'"]')
    assert.equal((await state()).rate,Number(rate))
 }
 await key('m');assert((await state()).muted)
 await page.click('#mute');assert(!(await state()).muted)
 await page.click('#loop');assert((await state()).loop)
 await key('l');assert(!(await state()).loop)
 await page.click('#full')
 await page.waitForFunction(()=>document.fullscreenElement||document.querySelector('#suite').classList.contains('cinema'))
 await page.click('#full')
 await page.waitForFunction(()=>!document.fullscreenElement&&!document.querySelector('#suite').classList.contains('cinema'))
 await key('0')
 await page.evaluate(()=>{const v=document.querySelector('video');window.watch={seeks:0,pauses:0,plays:0};for(const [s,c]of[['seeking','seeks'],['pause','pauses'],['play','plays']])v.addEventListener(s,()=>window.watch[c]++)})
 await page.click('#play')
 await page.waitForFunction(()=>!document.querySelector('video').paused&&Number(document.querySelector('#seek').value)>2718)
 const start=await state()
 for(const k of [4,2,3,1,0]){
    await page.click('[data-view="'+k+'"]')
    await page.waitForTimeout(90)
    const t=await state()
    assert(!t.pause&&!t.err&&t.cam===String(k))
 }
 const end=await state(), opt=await page.evaluate(()=>window.watch)
 assert(end.time>start.time&&end.f>start.f)
 assert.deepEqual(opt,{seeks:0,pauses:0,plays:1})
 await key('Space')
 assert((await state()).pause)
 const slider=await page.locator('#seek').boundingBox()
 await page.mouse.click(slider.x+slider.width*.5,slider.y+slider.height*.5)
 await page.waitForFunction(()=>!document.querySelector('video').seeking)
 assert(Math.abs((await state()).f-2846.5)<1.1)
 await page.click('[data-f="2859"]')
 await wait(2859)
 await page.click('[data-rate=".25"]');await key('Space')
 await page.waitForFunction(()=>Number(document.querySelector('#seek').value)>2861)
 await key('Space')
 assert.equal((await state()).rate,.25)
 await page.click('[data-rate="1"]')
 await page.click('[data-f="2972"]');await wait(2972)
 await key('l');await key('Space')
 await page.waitForFunction(()=>!document.querySelector('video').paused&&Number(document.querySelector('#seek').value)<2750)
 await key('Space');await key('l')
 await page.click('[data-f="2972"]');await wait(2972);await key('Space')
 await page.waitForFunction(()=>document.querySelector('video').ended)
 assert.equal((await state()).f,2983)
 await key('Space');await page.waitForFunction(()=>Number(document.querySelector('#seek').value)<2750)
 await key('Space')
 console.log('PLAY',JSON.stringify({start:start.f,end:end.f,...opt}))
 await key('Home');await wait(2710);await key('5')
 await page.evaluate(()=>{window.roll=[];window.watch={seeks:0,pauses:0,plays:0}
    const stage=document.querySelector('#screen'),s=document.querySelector('#seek')
    const notify=()=>window.roll.push([Number(s.value),Number(stage.dataset.cam)])
    notify()
    new MutationObserver(notify).observe(stage,{attributes:true,attributeFilter:['data-cam']})
 })
 await key('Space')
 await page.waitForFunction(()=>document.querySelector('video').ended,null,{timeout:42000})
 const played=await page.evaluate(()=>({runs:window.roll,events:window.watch}))
 console.log('AUTO',JSON.stringify(played))
 assert.equal(played.events.seeks,0);assert.equal(played.events.plays,1)
 assert.deepEqual(played.runs.map(e=>e[1]),expectedCuts.map(e=>e[1]))
 assert.deepEqual(errors,[])
 await writeFile(join(folder,'checks.json'),JSON.stringify({decoded:meta,layouts:results,controls:opt,edges,played,errors},null,2))
 }
 console.log('PASS',root)
}finally{await b.close()}
