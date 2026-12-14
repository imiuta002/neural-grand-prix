// The flight must also work when shared as a single HTML file. A person
// with the matching feature may then select it, without uploading anything.
import {chromium} from 'playwright-core'
import {mkdir,mkdtemp,rm,copyFile,writeFile} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const proof=process.argv.includes('--proof'),dir='build/pursuit-print'
const root=process.argv.includes('--root')?process.argv[process.argv.indexOf('--root')+1]:proof?dir+'/proof':'../output/AI大奖赛·赛道特别版'
const folder=await mkdtemp(join(dir,'relink-')),name='穿越机·计时台.html',source=resolve(root,'AI大奖赛·高清.mp4')
const target=join(dir,proof?'ui-test':'ui')
await mkdir(target,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--mute-audio']})
const page=await browser.newPage({viewport:{width:1080,height:760},offline:true})
const problems=[],links=[],selections=[]
page.on('pageerror',e=>problems.push(e.message))
page.on('request',r=>{if(/^https?:/.test(r.url()))links.push(r.url())})
try{
 await copyFile(join(root,name),join(folder,name))
 await page.goto(pathToFileURL(resolve(folder,name)).href,{waitUntil:'domcontentloaded',timeout:120000})
 await page.waitForFunction(()=>document.body.dataset.plan==='ready'&&document.querySelector('video').readyState>=2)
 await page.click('#play')
 await page.waitForFunction(()=>document.querySelector('video').currentTime>.2)
 await page.click('[data-at="2581"]')
 await page.waitForFunction(()=>!document.querySelector('video').seeking&&document.getElementById('rank').textContent==='P2')
 await page.click('#compare')
 await page.waitForSelector('#m-alert',{state:'visible'})
 await page.waitForFunction(()=>{const v=document.querySelector('#m-fpv video');return v.readyState>=2&&!v.seeking&&Math.floor(v.currentTime*60)===2580})
 for(const [file,accepted]of [[resolve(dir,proof?'timing-preview.mp4':'timing.mp4'),false],[source,true]]){
  const [chooser]=await Promise.all([page.waitForEvent('filechooser'),page.click('#m-select')])
  await chooser.setFiles(file)
  if(!accepted){
   await page.waitForFunction(()=>{const v=document.querySelector('#m-main video');return v.readyState>=1&&v.duration===48&&!document.getElementById('m-alert').hidden})
   await page.keyboard.press('ArrowRight')
   await page.waitForFunction(()=>{const v=document.querySelector('#m-fpv video');return v.readyState>=2&&!v.seeking&&Math.floor(v.currentTime*60)===2581},null,{timeout:4000})
   await page.keyboard.press('ArrowLeft')
  }else{
   await page.waitForFunction(()=>document.getElementById('match').dataset.shown==='2858,2581'&&document.getElementById('m-alert').hidden)
   await page.keyboard.press('ArrowRight')
   await page.waitForFunction(()=>document.getElementById('match').dataset.shown==='2859,2582')
   assert.equal(await page.locator('#m-rank').innerText(),'P1')
  }
  selections.push(accepted)
 }
 await page.keyboard.press('Escape')
 await page.waitForFunction(()=>{const v=document.querySelector('video');return v.readyState>=2&&!v.seeking&&Math.floor(v.currentTime*60)===2581})
 await page.keyboard.press('c')
 await page.waitForFunction(()=>document.getElementById('match').dataset.shown==='2859,2582')
 assert.deepEqual(problems,[]);assert.deepEqual(links,[])
 await writeFile(join(target,'relink.json'),JSON.stringify({offline:true,selections,problems,links}))
 console.log('PASS standalone flight, missing film, reject wrong movie, select matching film and restore both playheads.')
}finally{await browser.close();await rm(folder,{force:true,recursive:true})}
