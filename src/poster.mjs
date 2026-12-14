/* New vertical print for the trackside edition. Source images are separate
   Cycles exposures at the same physical instant as the horizontal edit. */
import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {resolve,join} from 'node:path'
import sharp from 'sharp'
import {mkdir,copyFile,writeFile} from 'node:fs/promises'
import assert from 'node:assert/strict'
const options=process.argv.slice(2), full=options.length===0
const folder='build/keyfinal',look='build/poster-candidates'
const out=process.env.OUTDIR||(process.cwd().endsWith('/制作工程')?'..':'../output/AI大奖赛·赛道特别版')
for(const x of [folder,look,'build/review',out])await mkdir(x,{recursive:true})
if(full){
  const m=await sharp(folder+'/hero.png').metadata()
  assert(m.width===2560&&m.height===3840)
}
const app=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-networking','--allow-file-access-from-files']})
try{
 const p=await app.newPage({viewport:{width:2560,height:3840},deviceScaleFactor:full?1:.25,offline:true})
 const errors=[]
 p.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
 await p.goto(pathToFileURL(resolve('design/poster.html')).href)
 await p.evaluate(async()=>{await document.fonts.ready;await document.images[0].decode()})
 const fit=await p.evaluate(()=>[...document.querySelectorAll('.lead span,h1 b,h1 em,.eng,.cast,.run')].map(a=>{const r=a.getBoundingClientRect();return [a.className||a.tagName,r.left,r.right,r.top,r.bottom]}))
 console.log(fit)
 assert(!fit.some(a=>a[1]<0||a[2]>2560||a[3]<0||a[4]>3840))
 if(full){
  const file=await p.screenshot({path:folder+'/poster.png',type:'png'})
  await sharp(file).resize(780).jpeg({quality:95}).toFile('build/review/poster.jpg')
  await copyFile(folder+'/poster.png',out+'/AI大奖赛·竖版海报.png')
  await copyFile(folder+'/hero.png',out+'/63号·无字壁纸.png')
  await writeFile(folder+'/type-fit.json',JSON.stringify(fit))
 }else{
  for(const [i,key]of options.entries()){
   await p.evaluate(async src=>{document.images[0].src=src;await document.images[0].decode()},pathToFileURL(resolve('build/'+key+'.png')).href)
   await p.screenshot({path:join(look,String(i+1).padStart(2,'0')+'.png'),type:'png'})
  }
 }
 assert.deepEqual(errors,[])
}finally{await app.close()}
