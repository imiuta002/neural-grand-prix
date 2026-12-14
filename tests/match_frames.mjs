// Compare the pixels in both halves of the paired still viewer with each
// requested exposure and its two neighbours. Use the unmodified browser
// viewport: local movies may not be copied through a cross-origin canvas.
import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile,readFile} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import sharp from 'sharp'
const proof=process.argv.includes('--proof'),dir='build/pursuit-print',target=join(dir,proof?'ui-test':'ui')
const root=process.argv.includes('--root')?process.argv[process.argv.indexOf('--root')+1]:proof?dir+'/proof':'../output/AI大奖赛·赛道特别版'
await mkdir(target,{recursive:true})
const clock=JSON.parse(await readFile(join(dir,'clock.json'),'utf8'))
const {first,main,flight}=clock.match
const sources=[join(root,'AI大奖赛·高清.mp4'),join(dir,proof?'timing-preview.mp4':'timing.mp4')]
const W=480,H=216,bytes=W*H*3
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
 args:['--disable-background-networking','--mute-audio','--force-color-profile=srgb']})
const page=await browser.newPage({viewport:{width:1600,height:940},offline:true})
const observations=[],errors=[]
page.on('pageerror',e=>errors.push(e.message))
function measure(img,index,n){
 const raw=execFileSync(process.env.FFMPEG||'ffmpeg',['-v','error','-nostdin','-threads','4',
   '-ss',String((n-2)/(index?60:24)),'-i',sources[index],'-frames:v','3','-an','-dn','-sn',
   '-vf','scale=480:216:in_color_matrix=bt709:out_range=full:flags=area,format=rgb24','-fps_mode','passthrough','-f','rawvideo','-'],{maxBuffer:bytes*4})
 assert.equal(raw.length,bytes*3)
 const mae=[0,1,2].map(j=>{
  let sum=0
  for(let y=2;y<H-2;y++)for(let x=6;x<3*(W-2);x++){
   const i=y*3*W+x
   sum+=Math.abs(img[i]-raw[j*bytes+i])
  }
  return +(sum/(3*(W-4)*(H-4))).toFixed(4)
 })
 const seen=n+mae.indexOf(Math.min(...mae))-1
 const out={wanted:n,seen,mae}
 assert(mae[1]<12,JSON.stringify(out))
 // Held images are used only in the inexpensive contact-sheet rehearsal.
 if(!proof||!index)assert.equal(seen,n,JSON.stringify(out))
 return out
}
async function check(a,b){
 await page.waitForFunction(([x,y])=>document.getElementById('match')?.dataset.shown===x+','+y,[a,b])
 await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
 const rank=await page.locator('#m-rank').innerText()
 const snap=await page.screenshot({animations:'disabled'})
 const rects=await page.locator('.m-viewer').evaluateAll(ns=>ns.map(el=>{
  const box=el.getBoundingClientRect()
  return {left:Math.round(box.left),top:Math.round(box.top),width:Math.round(box.width),height:Math.round(box.height)}
 }))
 assert.equal(rects.length,2)
 const images=await Promise.all(rects.map(r=>sharp(snap).extract(r).removeAlpha().resize(W,H,{fit:'fill'}).raw().toBuffer()))
 const pair={a:measure(images[0],0,a),b:measure(images[1],1,b),rank}
 console.log(a,b,rank,pair.a.mae,pair.b.mae)
 assert.equal(rank,'P'+(13-clock.events.filter(([n])=>n<b).length))
 observations.push(pair)
}
try{
 await page.goto(pathToFileURL(resolve(root,'穿越机·计时台.html')).href+'#main2858',{waitUntil:'domcontentloaded',timeout:120000})
 await check(2858,2581)
 await page.keyboard.press('ArrowLeft');await check(2857,2580)
 await page.keyboard.press('ArrowRight');await page.keyboard.press('ArrowRight');await check(2859,2582)
 for(const [n] of clock.events){
  await page.click('[data-encounter="'+n+'"]');await check(main[n-1],n)
 }
 for(const k of [963,1385,2267,2355,2590]){
  await page.click('[data-main="'+k+'"]');await check(k,flight[k-first])
 }
 for(const k of [121,2821]){
  await page.click('[data-dual="'+k+'"]');await check(main[k-1],k)
 }
 assert.equal(observations.length,22)
 assert.deepEqual(errors,[])
 await writeFile(join(target,'match-frames.json'),JSON.stringify(observations,null,2))
 console.log('BOTH PLAYERS CHECKED',observations.length,'pairs')
}finally{await browser.close()}
