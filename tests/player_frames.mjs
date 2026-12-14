// Confirm the actual decoded exposures a viewer sees after pausing and stepping.
// Compare the rendered <video> pixels with the target and its two neighbours.
import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import sharp from 'sharp'
const arg=process.argv.indexOf('--root'),root=arg<0?'../output/AI大奖赛·赛道特别版':process.argv[arg+1]
const dir='build/playcheck',url=pathToFileURL(resolve(root,'分站回看.html')).href
await mkdir(dir,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--mute-audio','--disable-gpu','--force-color-profile=srgb']})
const page=await browser.newPage({viewport:{width:1440,height:960},offline:true})
const errors=[],report=[]
page.on('pageerror',e=>errors.push(e.message))
const W=480,H=216,bytes=W*H*3
function decoded(n){
 const result=execFileSync(process.env.FFMPEG||'ffmpeg',['-v','error','-nostdin','-threads','3','-ss',String((n-2)/24),'-i',join(root,'AI大奖赛·高清.mp4'),'-frames:v','3','-an','-dn','-sn','-vf','scale='+W+':'+H+':in_color_matrix=bt709:out_range=full:flags=area,format=rgb24','-f','rawvideo','-'],{maxBuffer:bytes*4})
 assert.equal(result.length,3*bytes)
 return result
}
async function inspect(n,rank){
 await page.waitForFunction(n=>film.readyState>=2&&!film.seeking&&film.paused&&Math.abs(film.currentTime*24-n+.5)<.08,n)
 await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
 assert.equal(await page.locator('#rank').innerText(),'P'+rank)
 const pixels=await page.locator('#film').screenshot({animations:'disabled'})
 const scaled=await sharp(pixels).removeAlpha().resize(W,H,{fit:'fill'}).raw().toBuffer()
 assert.equal(scaled.length,bytes)
 const sample=decoded(n)
 const diff=[0,1,2].map(j=>{
  let err=0
  // Ignore a 2-pixel perimeter because the responsive stage has fractional dimensions.
  for(let y=2;y<H-2;y++)for(let x=6;x<3*W-6;x++){
    const i=y*W*3+x
    err+=Math.abs(scaled[i]-sample[j*bytes+i])
  }
  return +(err/(3*(W-4)*(H-4))).toFixed(4)
 })
 const chosen=n+diff.indexOf(Math.min(...diff))-1
 console.log(n,'P'+rank,'adjacent frame errors',diff,'decoded',chosen)
 await writeFile(join(dir,'browser-'+n+'.png'),pixels)
 report.push({requested:n,visible:chosen,rank,errors:diff})
 assert.equal(chosen,n)
 assert(diff[1]<12)
}
try{
 await page.goto(url+'#frame=422')
 await inspect(422,13)
 await page.click('#prev');await inspect(421,13)
 await page.locator('#scrubber').fill('428');await inspect(428,13)
 await page.click('#next');await inspect(429,13)
 await page.locator('#scrubber').fill('2830');await inspect(2830,2)
 await page.click('[data-frame="2858"]');await inspect(2858,2)
 await page.keyboard.press('Period');await inspect(2859,1)
 await page.click('[data-frame="2972"]');await inspect(2972,1)
 assert.deepEqual(errors,[])
 await writeFile(join(dir,'browser-frames.json'),JSON.stringify(report,null,2))
}finally{await browser.close()}
