/* Capture the moving titles on the show clock. A second, deterministic key pass
   runs the coloured type behind the mesh using the matching Blender ID plane. */
import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {readFile,writeFile,mkdir,link,stat,rm,rename} from 'node:fs/promises'
import {resolve} from 'node:path'
import sharp from 'sharp'
import assert from 'node:assert/strict'
sharp.concurrency(3);sharp.cache(false)
const W=3840,H=1728
const preview=process.argv.includes('--proof')
const previewDir='build/'+(process.env.TEST||'titles01')
const maskDir='build/'+(process.env.RUSHES||'feature')
const dir='build/'+(process.env.PLATE_DIR||'fg'),post='build/graphicsfinal'
const {windows,poses,frames:total,shots}=JSON.parse(await readFile('build/win-final.json','utf8'))
const stamp=i=>String(i).padStart(4,'0')+'.png',ledger=new Map(),checks=[]
const keying=process.argv.includes('--key'),verify=process.argv.includes('--layout')
const range=i=>i>=Number(process.env.START||1)&&i<=Number(process.env.END||total)
const sample=windows.map(([id,a,b])=>Math.round(a*24)+1+Math.round(((b-a)*24-1)*.5))
const picks=(process.env.FRAMES||'').split(',').map(Number).filter(Number.isFinite).filter(a=>a>0)
const frames=(picks.length?picks:preview?sample:Array.from({length:total},(_,i)=>i+1)).filter(range)
await Promise.all([dir,previewDir,post].map(d=>mkdir(d,{recursive:true})))
const exists=async p=>!!(await stat(p).catch(()=>null))
async function key(buf,file,width,write) {
 const h=Math.round(width*.45)
 const [matte,{data,info}]=await Promise.all([sharp(file).resize(width,h).greyscale().raw().toBuffer(),sharp(buf).resize(width,h).ensureAlpha().raw().toBuffer({resolveWithObject:true})])
 assert.equal(matte.length,width*h);assert.equal(info.channels,4)
 let n=0
 for(let i=0;i<matte.length;i++){
   let m=matte[i];if(m<1)continue;n+=m
   const j=i*4+3;data[j]=Math.round(data[j]*(255-m)/255)
 }
 const area=n/255/matte.length
 assert(area>.048&&area<.42,['mask',area,file].join(' '))
 const plate=sharp(data,{raw:{width,height:h,channels:4}}).png({compressionLevel:2})
 if(write){const tmp=write+'.part.png';await plate.toFile(tmp);await rename(tmp,write);return}
 return plate.toBuffer()
}
if(keying){
 let keyed=0,linked=0,pending=0
 for(const frame of frames){
  const src=dir+'/'+stamp(frame),dest=post+'/'+stamp(frame)
  if(!await exists(src)){pending++;continue}
  if(!process.env.FORCE&&await exists(dest))continue
  if(!poses[frame]){
   await rm(dest,{force:true});await link(src,dest);linked++
  }else{
   const m=maskDir+'-mattes/plate_'+stamp(frame)
   if(!await exists(m)||(!process.argv.includes('--from-masks')&&!await exists(maskDir+'/'+stamp(frame)))){pending++;continue}
   await key(src,m,W,dest);keyed++
   if(keyed%40===0)console.log('matted',keyed,frame)
  }
 }
 console.log({linked,keyed,pending})
 if(process.argv.includes('--complete'))assert.equal(pending,0)
}else{
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-timer-throttling','--disable-background-networking','--allow-file-access-from-files']})
const page=await browser.newPage({viewport:{width:W,height:H},offline:true})
page.setDefaultTimeout(150000)
const err=[]
page.on('pageerror',e=>err.push(e.message))
page.on('console',msg=>{if(msg.type()==='error')err.push(msg.text())})
await page.goto(pathToFileURL(resolve('build/timing-final.html')).href)
await page.evaluate(async()=>{await document.fonts.ready;window.__timelines.neural.pause(0)})
const scoring=await page.evaluate(()=>[document.querySelector('#hero .rating').textContent,document.querySelector('#legend span:last-child').textContent,document.querySelector('#legend span:first-child').textContent])
const roster=JSON.parse(await readFile('assets/grid.json','utf8'))
assert.deepEqual(scoring,[roster.find(c=>c.name==='GPT-6.3').score.toFixed(1),'片中综合分','即时名次'])
if(process.env.STILLS)await page.evaluate(()=>{window.shotStills=true})
try{
for(const frame of frames){
 const t=(frame-1)/24
 const info=await page.evaluate(t=>{
  window.__timelines.neural.time(t,false);updateRows()
  if(window.shotStills){
   const complete=cuts.filter(d=>d<t-.0001).length
   if(cuts.some(d=>Math.abs(d-t)<.36)){
     gains.forEach((g,j)=>g.phase=j<complete?1:0)
     updateRows()
   }
  }
  const forms=[...document.querySelectorAll('.clip')]
  for(const el of forms)el.style.visibility=t+1e-6>=+el.dataset.start&&t+1e-6<+el.dataset.start+ +el.dataset.duration?'visible':'hidden'
  const signature=forms.filter(el=>el.style.visibility==='visible').map(form=>[form.id,form.style.cssText,...[...form.querySelectorAll('*')].map(child=>child.style.cssText)].join('|')).join('~')
  const bio=forms.find(el=>el.classList.contains('profile')&&el.style.visibility==='visible')
  const clips=[...document.querySelectorAll('.entry')].filter(e=>e.scrollWidth>document.getElementById('deck').clientWidth+1).map(x=>x.innerText)
  const rects={}
  if(bio){
    for(const el of bio.querySelectorAll('.model,.marque,.series,.statement')){
      const {x,y,right,bottom}=el.getBoundingClientRect()
      const r=[x/3840,y/1728,right/3840,bottom/1728]
      rects[el.className]=r
      if((x < -6||right>3846||y<0||bottom>1728)&&getComputedStyle(el).opacity>.15)clips.push([el.innerText,r])
    }
  }
  const pos=document.getElementById('tower')
  const visible=el=>getComputedStyle(el).visibility!=='hidden'&&el.getBoundingClientRect().height>0
  const position=[...document.querySelectorAll('.slot')].find(el=>{let rect=el.getBoundingClientRect(),box=el.parentElement.parentElement.getBoundingClientRect();return rect.top<=box.top+45&&rect.bottom>=box.top+45})
  if(visible(pos)&&+getComputedStyle(pos).opacity>.001){
    const race=cuts.filter(d=>t>=d+1/48).length
    const places=[...document.querySelectorAll('.slot')].filter(visible)
    const opponents=[...document.querySelectorAll('.entry')].filter(visible)
    if(places.length!==1||places[0].textContent!=='P'+(13-race)||opponents.length!==1)
      throw new Error('Ambiguous rank at '+t+'s / '+places.map(p=>p.textContent)+' / '+opponents.length)
  }
  const fonts=[...document.fonts].map(x=>x.family+'-'+x.status)
  return {signature,fonts,clips,profile:bio?.id||null,opacity:bio?Number(getComputedStyle(bio).opacity):0,rects,tower:visible(pos)?+getComputedStyle(pos).opacity:0,rank:visible(pos)?position?.textContent:null}
 },t)
 assert.equal(err.length,0,JSON.stringify(err));assert.equal(info.clips.length,0,frame+' '+JSON.stringify(info.clips))
 assert(info.fonts.every(x=>x.endsWith('-loaded')),JSON.stringify(info.fonts))
 const slot=windows.find(([i,a,b])=>t>=a-1e-7&&t<b-1e-7)
 assert.equal(info.profile,slot?'car'+slot[0]:null)
 if(slot)assert(info.tower<.002,[frame,info.profile,info.tower].join(' '))
 const dest=(preview?previewDir:dir)+'/'+stamp(frame)
 if(!verify){
  await rm(dest,{force:true})
  if(ledger.has(info.signature))await link(ledger.get(info.signature),dest)
  else{
   const buf=await page.screenshot({omitBackground:true,animations:'allow',type:'png'})
   const tmp=dest+'.part.png';await writeFile(tmp,buf[25]===6?buf:await sharp(buf).ensureAlpha().png().toBuffer());await rename(tmp,dest);ledger.set(info.signature,dest)
  }
 }
 const {signature,fonts,clips,...reg}=info
 checks.push({frame,t,...reg})
 if(preview&&!verify){
   let input=dest
   if(poses[frame])input=await key(dest,maskDir+'-mattes/plate_'+stamp(frame),W)
   if(poses[frame]&&process.env.STILLS)await writeFile(previewDir+'/key_'+stamp(frame),input)
   let back
   for(const path of [maskDir,'build/feature','build/small'])if(await exists(path+'/'+stamp(frame))){back=path+'/'+stamp(frame);break}
   const raw=back?sharp(back).resize(W,H):sharp({create:{width:W,height:H,channels:3,background:'#554e53'}})
   const chk=await raw.composite([{input}]).png().toBuffer()
   await sharp(chk).resize(1560).jpeg({quality:96}).toFile(previewDir+'/'+stamp(frame).replace('png','jpg'))
   console.log(frame,t,info.rank,info.profile,back||'-')
 }
 if(!preview&&frame%100===0)console.log('captured',frame,ledger.size)
}
const prefix=preview?previewDir+'/layout':verify?'build/layout':process.env.PLATE_DIR?dir+'/layout':'build/feature-plates'
await writeFile(prefix+'.json',JSON.stringify({states:ledger.size,scoring,checks}))
console.log(frames.length+' frames / '+ledger.size+' plate states')
}finally{await browser.close()}
}
