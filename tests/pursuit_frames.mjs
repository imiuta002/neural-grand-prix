// Verify the actual video surface and timing tower on the last duel, then
// step through all rivals. Compare Chrome's decoded pixels with FFmpeg.
import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {mkdir,writeFile,readFile} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import sharp from 'sharp'
const trial=process.argv.includes('--trial')
const opt=process.argv.indexOf('--root')
const root=opt>=0?process.argv[opt+1]:trial?'build/pursuit-print/proof':'../output/AI大奖赛·赛道特别版'
const dir='build/pursuit-print',display=join(dir,trial?'ui-test':'ui')
await mkdir(display,{recursive:true})
const clock=JSON.parse(await readFile(join(dir,'clock.json'),'utf8'))
const url=pathToFileURL(resolve(root,'穿越机·计时台.html')).href
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
 args:['--disable-background-networking','--mute-audio','--force-color-profile=srgb']})
const page=await browser.newPage({viewport:{width:1440,height:935},offline:true})
const W=480,H=216,size=W*H*3,errors=[],observed=[]
page.on('pageerror',err=>errors.push(err.message))
const video=join(dir,trial?'timing-preview.mp4':'timing.mp4')
const reference=n=>{
 const frames=execFileSync(process.env.FFMPEG||'ffmpeg',['-nostdin','-v','error','-threads','4','-ss',String((n-2)/60),'-i',video,
    '-frames:v','3','-an','-sn','-dn','-vf','scale=480:216:in_color_matrix=bt709:out_range=full:flags=area,format=rgb24',
    '-fps_mode','passthrough','-f','rawvideo','-'],{maxBuffer:size*4})
 assert.equal(frames.length,3*size)
 return frames
}
async function inspect(n,rank){
 await page.waitForFunction(k=>{
    const e=document.querySelector('video')
    return e.readyState>=2&&e.paused&&!e.seeking&&Math.floor(e.currentTime*60)+1===k&&document.getElementById('seek').value===String(k)
 },n)
 await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
 const [current,place,png]=await page.evaluate(()=>{
    const v=document.querySelector('video'),c=document.createElement('canvas'),t=c.getContext('2d',{alpha:false})
    c.width=v.videoWidth;c.height=v.videoHeight
    t.drawImage(v,0,0)
    return [document.querySelector('#frame').textContent,document.querySelector('#rank').textContent,c.toDataURL('image/png').split(',')[1]]
 })
 assert.equal(+current.substring(1),n)
 assert.equal(place,'P'+rank)
 const {data,info}=await sharp(Buffer.from(png,'base64')).removeAlpha().raw().toBuffer({resolveWithObject:true})
 const f=info.width/W
 assert([2,4].includes(f)&&info.height===H*f&&info.channels===3)
 // Use the same exact area average as the reference decoder.
 const smooth=new Float32Array(size)
 for(let y=0,o=0;y<info.height;y++)for(let x=0;x<info.width;x++,o+=3){
    const i=(Math.floor(y/f)*W+Math.floor(x/f))*3
    smooth[i]+=data[o];smooth[i+1]+=data[o+1];smooth[i+2]+=data[o+2]
 }
 for(let k=0;k<size;k++)smooth[k]/=f*f
 const ref=reference(n)
 const error=pixels=>[0,1,2].map(j=>{
    let total=0
    for(let i=0;i<size;i++)total+=Math.abs(ref[j*size+i]-pixels[i])
    return +(total/size).toFixed(5)
 })
 const mae=error(smooth)
 const shown=n+mae.indexOf(Math.min(...mae))-1
 const record={requested:n,visible:shown,place,mae}
 observed.push(record)
 // Held preview frames repeat the same image until the next key exposure.
 if(!trial||n===2581)assert.equal(shown,n,JSON.stringify(record))
 assert(mae[1]<7,JSON.stringify(record))
 if(n>=2580&&n<=2582)console.log('Front wing',record)
}
const key=k=>page.keyboard.press(k)
try{
 await page.goto(url+'#f2581',{waitUntil:'domcontentloaded',timeout:120000})
 await inspect(2581,2)
 await key('ArrowRight');await inspect(2582,1)
 await key('ArrowLeft');await inspect(2581,2)
 await key('ArrowLeft');await inspect(2580,2)
 await page.click('[data-at="121"]');await inspect(121,13)
 for(const [n,i] of clock.events){
   await page.click('.car[data-no="'+clock.cars[i].no+'"]')
   await inspect(n,i+2)
   await key('ArrowLeft');await inspect(n-1,i+2)
   await key('ArrowRight');await key('ArrowRight');await inspect(n+1,i+1)
 }
 await page.click('[data-at="2821"]');await inspect(2821,1)
 assert.equal(observed.length,42)
 assert.deepEqual(errors,[])
 await writeFile(join(display,'frames.json'),JSON.stringify(observed,null,2))
 console.log('CHECKED',observed.length,'seeks',trial?'still timing preview':'60p release',Math.max(...observed.map(x=>x.mae[1])))
}finally{await browser.close()}
