import {chromium} from "playwright-core"
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile} from 'node:fs/promises'
import assert from 'node:assert/strict'
const proof=process.argv.includes('--proof'),peek=process.argv.includes('--screens')
const src=process.argv.includes('--root')?process.argv[process.argv.indexOf('--root')+1]:proof?'build/mechanics/proof':'../output/AI大奖赛·赛道特别版'
const dest='build/mechanics/'+(proof?'draft-ui':'desk-ui')
await mkdir(dest,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--mute-audio','--disable-background-timer-throttling','--allow-file-access-from-files','--disable-gpu']})
const p=await browser.newPage({offline:true,viewport:{width:1440,height:900}})
const errors=[],sizes=[]
p.on('pageerror',e=>errors.push(e.message))
p.on('console',e=>{if(e.type()==='error')errors.push(e.text().slice(0,155))})
p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())})
p.setDefaultTimeout(19000)
const key=k=>p.keyboard.press(k)
const wait=n=>p.waitForFunction(f=>{
 const v=document.querySelector('video')
 return v.readyState>=2&&!v.seeking&&Number(document.querySelector('#seek').value)===f&&Math.min(375,1+Math.floor(v.currentTime*24+.0001))===f
},n)
const shot=async s=>{await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));await p.screenshot({path:join(dest,s+'.jpg'),type:'jpeg',quality:91})}
const player=()=>p.evaluate(()=>{
 const q=s=>document.querySelector(s), v=q('video')
 return {f:Number(q('#seek').value),t:v.currentTime,pause:v.paused,rate:v.playbackRate,mute:v.muted,l:v.loop,notes:!q('#drawing').hidden,lens:!q('#glass').hidden,chosen:q('#part').textContent,error:!q('#error').hidden,ann:[...q('#drawing').querySelectorAll('text')].map(x=>x.textContent)}
})
try{
 await p.goto(pathToFileURL(resolve(src,'05号·拆解台.html')).href,{waitUntil:'domcontentloaded',timeout:90000})
 await p.waitForFunction(()=>document.querySelector('video').readyState>=2||document.querySelector('video').error)
 await p.evaluate(()=>document.fonts.ready)
 const info=await p.evaluate(()=>{const v=document.querySelector('video');return [v.videoWidth,v.videoHeight,v.duration,v.error?.code||0]})
 console.log('DECODE',info)
 assert.equal(info[0],proof?960:3840);assert.equal(info[2],15.625)
 await wait(1)
 await shot('title')
 await p.click('[data-k="3"]')
 await wait(153)
 for(const [w,h]of[[1440,900],[1280,830],[1000,750],[981,737],[820,1180],[781,890],[705,850],[560,750],[412,868],[390,844],[375,667],[360,635],[320,568],[844,390],[670,360],[568,320]]){
    await p.setViewportSize({width:w,height:h})
    await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
    const rec=await p.evaluate(()=>{
      const q=s=>document.querySelector(s), r=s=>q(s).getBoundingClientRect()
      const bounds=[...document.querySelectorAll('button')].map(b=>[b.id||b.textContent,b.getBoundingClientRect()]).filter(a=>a[1].width>0)
      const trouble=bounds.filter(([id,b])=>b.x<-.2||b.right>innerWidth+.2||b.width<24||b.height<24||bounds.some(([s,o])=>s!==id&&Math.min(o.right,b.right)-Math.max(o.left,b.left)>1&&Math.min(o.bottom,b.bottom)-Math.max(o.top,b.top)>1)).map(b=>b[0])
      const avail=document.documentElement.scrollWidth
      const active=[...document.querySelectorAll('#drawing text')].map(b=>b.textContent)
      return {w:innerWidth,h:innerHeight,width:avail,trouble,bottom:Math.round(r('.transport').bottom),bar:Math.round(r('.timebar').width),active:active.length,controls:r('#lens').y>=0&&r('#lens').right<innerWidth+.5}
    })
    console.log('SIZE',JSON.stringify(rec));sizes.push(rec)
    if([1440,981,390,320,844,568].includes(w))await shot('screen-'+w)
    if(!peek)assert(!rec.trouble.length&&rec.width===w&&rec.active===8&&rec.controls&&rec.bottom<=h+2,JSON.stringify(rec))
 }
 await p.setViewportSize({width:1440,height:900})
 if(!peek){
    for(const [i,f,part]of [[1,1,'左前轮组'],[2,78,'中央锁母'],[3,153,'轮组分解'],[4,225,'通风制动盘'],[5,265,'六活塞卡钳'],[6,320,'轮组回装']]){
      await key(String(i));await wait(f);const state=await player()
      assert.equal(state.chosen,part);assert(state.pause&&!state.error)
      if(i===3)for(const name of ['中央锁母','六活塞卡钳','十辐轮圈','通风制动盘'])assert(state.ann.includes(name))
      if(i===5)await shot('six')
    }
    await key('5');await wait(265)
    await key('a');assert(!(await player()).notes)
    await key('z');assert((await player()).lens)
    const b=await p.locator('#screen').boundingBox()
    await p.mouse.move(b.x+.524*b.width,b.y+.46*b.height)
    await shot('zoom')
    const lens=await p.locator('#glass').boundingBox()
    assert(lens.width>115&&Math.abs((lens.x+lens.width/2)-(b.x+b.width*.524))<2)
    const sample=await p.evaluate(()=>{const c=document.querySelector('#glass');try{const buf=c.getContext('2d').getImageData(100,100,340,340).data;let s=0,a=0;for(let i=0;i<buf.length;i+=4){s+=buf[i];a+=1}return s/a}catch{return -1}})
    assert(sample===-1||sample>9,'No picture in the lens')
    await key('Escape');assert(!(await player()).lens)
    await p.click('#notes');assert((await player()).notes)
    await key('ArrowLeft');await wait(264)
    await p.click('#next');await wait(265)
    await p.mouse.move(b.x+b.width*.7,b.y+b.height*.43)
    await p.mouse.down()
    await p.mouse.move(b.x+b.width*.4,b.y+b.height*.44,{steps:12})
    await p.mouse.up()
    await p.waitForFunction(()=>!document.querySelector('video').seeking)
    assert(Math.abs((await player()).f-153)<=1)
    await p.click('[data-k="5"]')
    await wait(265)
    await p.click('[data-rate=".5"]');assert.equal((await player()).rate,.5)
    await p.click('#mute');assert((await player()).mute)
    await key('m');assert(!(await player()).mute)
    await p.click('#loop');assert((await player()).l)
    await key('l');assert(!(await player()).l)
    await p.click('#play')
    await p.waitForFunction(()=>Number(document.querySelector('#seek').value)>271)
    await key('Space');assert((await player()).pause)
    await p.click('#full')
    await p.waitForFunction(()=>document.fullscreenElement||document.querySelector('#suite').classList.contains('cinema'))
    await p.click('#full')
    await p.waitForFunction(()=>!document.fullscreenElement&&!document.querySelector('#suite').classList.contains('cinema'))
    await p.click('[data-rate="1"]')
    await key('End');await wait(375)
    await key('ArrowLeft');await wait(374)
    await key('Space')
    await p.waitForFunction(()=>document.querySelector('video').ended)
    await key('Space')
    await p.waitForFunction(()=>Number(document.querySelector('#seek').value)<28)
    await key('Space')
    await key('Home');await wait(1)
    await p.setViewportSize({width:390,height:844})
    await p.click('[data-k="3"]');await wait(153)
    await p.click('#lens');assert((await player()).lens)
    await shot('touchlens')
    assert.deepEqual(errors,[])
    await writeFile(join(dest,'checks.json'),JSON.stringify({info,sizes,sample,errors},null,2))
 }
 console.log('PASS',src)
}finally{await browser.close()}
