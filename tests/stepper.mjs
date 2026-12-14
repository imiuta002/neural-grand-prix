// Use the offline player, video element and transport to inspect native frames.
import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import assert from 'node:assert/strict'
const arg=process.argv.indexOf('--root')
const root=arg<0?'../output/AI大奖赛·赛道特别版':process.argv[arg+1]
const url=pathToFileURL(resolve(root,'分站回看.html')).href
const dir=arg<0?'build/playcheck':'build/stepcheck'
await mkdir(dir,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--mute-audio','--disable-gpu']})
const page=await browser.newPage({viewport:{width:1440,height:970},offline:true})
const errors=[],exposures=[],layout=[]
page.on('pageerror',e=>errors.push(e.message))
page.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())})
const at=async(n,rank,desc)=>{
 await page.waitForFunction(n=>{
   const f=document.getElementById('film')
   return !f.seeking&&f.paused&&f.readyState>=2&&Math.abs(f.currentTime*24-(n-.5))<.08
 },n,{timeout:9000})
 await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
 const a=await page.evaluate(()=>{
  const f=document.getElementById('film')
  return {time:f.currentTime,frame:document.getElementById('counter').textContent,rank:document.getElementById('rank').textContent,info:document.getElementById('separation').textContent,open:!document.getElementById('transport').hidden,controls:f.controls,slider:Number(document.getElementById('scrubber').value)}
 })
 console.log(n,a.frame,a.rank,a.info)
 assert.equal(a.frame,'F'+String(n).padStart(4,'0'))
 assert.equal(a.rank,'P'+rank);assert.equal(a.slider,n);assert(a.open&&!a.controls)
 if(desc)assert.equal(a.info,desc)
 exposures.push(a)
}
const seek=async n=>page.locator('#scrubber').fill(String(n))
try{
 await page.goto(url)
 await page.waitForFunction(()=>document.querySelector('video').readyState>=1)
 await page.evaluate(()=>document.fonts.ready)
 await page.click('#inspect')
 await at(1,13)
 assert(await page.isDisabled('#prev'))
 await page.click('[data-frame="422"]')
 await at(422,13,'五灯同时熄灭')
 await page.click('#prev')
 await at(421,13,'五盏红灯全亮')
 await page.keyboard.press('Period')
 await at(422,13)
 await page.click('#next')
 await at(423,13)
 await seek(428)
 await at(428,13,'切至 63 号车尾')
 await seek(2830)
 await at(2830,2,'落后 52 号 2.20 米')
 for(const [width,height] of [[1440,970],[981,850],[820,970],[390,844],[320,649]]){
  await page.setViewportSize({width,height})
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(r)))
  const overflow=await page.evaluate(()=>{
    const broken=[...document.querySelectorAll('nav,.tag,.context,.scrub,.marks,.markList,#frame-readout')].filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>n.className||n.id||n.tagName)
    const clipped=[...document.querySelectorAll('#transport button,nav button')].filter(n=>n.getBoundingClientRect().right>innerWidth).map(n=>n.innerText)
    return {width:innerWidth,broken,clipped,excess:document.documentElement.scrollWidth-innerWidth}
  })
  assert.deepEqual(overflow,{width,broken:[],clipped:[],excess:0});layout.push(overflow)
  if([1440,390,320].includes(width))await page.screenshot({path:join(dir,'stepper-'+width+'.jpg'),quality:93})
 }
 await page.click('[data-frame="2858"]')
 await at(2858,2,'与 52 号前翼齐平')
 await page.keyboard.press('Comma')
 await at(2857,2,'落后 52 号 0.08 米')
 await page.locator('#next').dblclick()
 await at(2859,1,'领先 52 号 0.08 米')
 await page.click('[data-frame="2972"]')
 await at(2972,1,'63 号率先压线')
 await seek(3091);await at(3091,1)
 assert(await page.isDisabled('#next'))
 await page.keyboard.press('Escape')
 assert(await page.isHidden('#transport'))
 assert(await page.evaluate(()=>film.controls&&film.paused))
 await page.goto(url+'#frame=2858')
 await at(2858,2)
 await page.click('#resume')
 await page.waitForFunction(()=>!film.paused&&film.currentTime>119.24&&document.getElementById('rank').textContent==='P1')
 assert(await page.isHidden('#transport'))
 await page.click('#inspect')
 await page.waitForFunction(()=>film.paused&&!film.seeking)
 assert(await page.isVisible('#transport'))
 await page.click('[data-jump="13.541667"]')
 await page.waitForFunction(()=>film.currentTime>13.60&&film.currentTime<14.9&&!film.paused)
 assert(await page.isHidden('#transport'))
 await page.evaluate(()=>film.pause())
 if(arg<0){
  await page.goto(pathToFileURL(resolve(root,'有声分镜.html')).href)
  await page.waitForFunction(()=>film.readyState>=1)
  assert(await page.evaluate(()=>film.hasAttribute('data-storyboard')))
  assert(await page.isHidden('#inspect'));assert(await page.isHidden('#transport'))
  await page.goto(pathToFileURL(resolve(root,'有声分镜.html')).href+'#frame=2858')
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
  assert(await page.isHidden('#transport'))
  assert(await page.evaluate(()=>film.paused&&film.currentTime===0))
 }
 assert.deepEqual(errors,[])
 await writeFile(join(dir,'stepper.json'),JSON.stringify({exposures,layout,errors},null,2))
 console.log('Transport passed: first/last frame, two markers on either side of launch and P1, keyboard, playback, five layouts.')
}finally{await browser.close()}
