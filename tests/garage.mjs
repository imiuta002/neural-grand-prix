import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {resolve,join} from 'node:path'
import {writeFile,readFile,mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'
import sharp from 'sharp'
const args=process.argv.slice(2)
const has=s=>args.includes(s)
const opt=(s,f)=>has(s)?args[args.indexOf(s)+1]:f
const proof=has('--proof'),small=has('--quick'),narrow=has('--narrow'),motion=has('--motion')
const root=opt('--root',proof?'build/garage':resolve(process.cwd().endsWith('制作工程')?'..':'../output/AI大奖赛·赛道特别版'))
const dir=opt('--dir','build/garage/'+(proof?'pilot':'checks'))
await mkdir(dir,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--disable-background-timer-throttling','--no-first-run','--mute-audio',...(has('--soft')?['--use-angle=swiftshader']:[])]})
const p=await browser.newPage({offline:true,hasTouch:narrow,viewport:narrow?{width:390,height:844}:{width:1440,height:900},reducedMotion:motion?'no-preference':'reduce',acceptDownloads:true})
p.setDefaultTimeout(32000)
const errors=[],layouts=[],glitches=[],photos=[],cars=[],actions=[]
p.on('pageerror',e=>{errors.push(e.message.slice(0,255));console.log('ERROR',e.message.slice(0,320))})
p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())})
p.on('console',m=>{if(m.type()==='error'){console.log('CONSOLE',m.text().slice(0,500));errors.push(m.text().slice(0,300))}})
const tick=()=>p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r)))))
const state=()=>p.evaluate(()=>{const s=x=>document.querySelector(x);return {...s('figure').dataset,status:document.body.dataset.state,title:document.title,lens:s('.lens [aria-pressed=true]')?.dataset.mm,yaw:s('#yaw').textContent,zoom:s('#zoom').textContent,gl:s('canvas').getContext('webgl2')?.getError(),shot:location.hash}})
async function snap(tag){
  await tick()
  const f=join(dir,tag+'.jpg')
  const b=await p.screenshot({path:f,type:'jpeg',quality:94})
  const meta=await sharp(b).metadata()
  photos.push([tag,meta.width,meta.height])
  console.log('VIEW',tag,meta.width,meta.height)
}
async function ready(no,slot){
  await p.waitForFunction(([id,v])=>{
    const f=document.querySelector('figure')
    return document.body.dataset.state==='ready'&&f.dataset.no===id&&f.dataset.slot===String(v)&&f.dataset.motion==='still'&&f.dataset.lift===(v===3?'1.000':'0.000')
  },[no,slot])
  await tick()
  const u=await state()
  assert.equal(u.gl,0);assert(Number(u.triangles)>80000)
  return u
}
const press=async k=>{await p.keyboard.press(k);await tick()}
const click=async selector=>{await p.click(selector);await tick()}
const slot=async v=>{
  const id=(await state()).no
  await press(String(v+1))
  const n=await ready(id,v)
  assert.equal(n.shot,'#'+id+(v?'/'+(v+1):''))
  return n
}
const layout=async(w,h)=>{
 await p.setViewportSize({width:w,height:h});await tick()
 const m=await p.evaluate(()=>{
  const $=s=>document.querySelector(s),r=s=>$(s).getBoundingClientRect()
  const buttons=[...document.querySelectorAll('button:not(.choice)')].filter(b=>b.offsetWidth).map(b=>[b.id||b.textContent.trim(),b.getBoundingClientRect()])
  const bad=buttons.filter(([s,r])=>r.left<-.3||r.right>innerWidth+.3||r.width<24||r.height<24).map(([k])=>k)
  const joint=buttons.filter(([a,b])=>buttons.some(([t,c])=>t!==a&&Math.min(b.right,c.right)-Math.max(b.left,c.left)>1&&Math.min(b.bottom,c.bottom)-Math.max(b.top,c.top)>1)).map(([s])=>s)
  const flow=[...document.querySelectorAll('header,.identity,.left,h2,.caption,.tools,.marks,.row,.lens,.locator,.carline,.foot,#detail')].filter(x=>x.offsetWidth&&x.scrollWidth>x.clientWidth+2).map(v=>v.id||v.className||v.localName)
  const left=r('.left'),right=r('.switch')
  const choice=r('.choice[aria-pressed=true]'),rail=r('#rail')
  const width=document.documentElement.scrollWidth, bottom=Math.ceil(r('.marks').bottom)
  const inside=choice.left>rail.left-2&&choice.right<rail.right+2
  return {w:innerWidth,h:innerHeight,width,bottom,full:document.documentElement.scrollHeight,car:Math.round(r('figure').height),gap:right.left-left.right,inside,bad,joint,flow}
 })
 layouts.push(m)
 const issue=m.joint.length||m.flow.length||m.bad.length||m.gap<0||m.width>w||m.bottom>h+3||!m.inside
 if(issue){console.log('LAYOUT',JSON.stringify(m));glitches.push(m)}
 if([1440,1280,1024,800,740,568,390,320].includes(w))await snap('screen-'+w)
}
async function start(){
  let file=pathToFileURL(resolve(root,'13车·围场车库.html'))
  if(has('--hash'))file.hash=opt('--hash','63')
  await p.goto(file.href,{waitUntil:'load',timeout:85000})
  await p.waitForFunction(()=>!!document.body.dataset.state&&document.body.dataset.state!=='loading')
  const q=await state();console.log('INIT',JSON.stringify(q))
  assert.equal(q.status,'ready')
  await p.evaluate(()=>document.fonts.ready)
  await tick()
  await snap('initial')
  assert.equal(q.gl,0)
  if(has('--open'))return
  if(!has('--layout')){
    for(const i of [1,2,3,4,5,6,0]){
      await slot(i);await snap(q.no+'-slot-'+i)
      if(i===3){
        await click('#hub')
        await p.waitForFunction(()=>document.querySelector('figure').dataset.lift==='0.000'&&document.querySelector('figure').dataset.motion==='still')
        await snap('wheel-back')
        await press('w');await ready(q.no,3)
      }
    }
    await press('l');await p.waitForFunction(()=>document.querySelector('figure').dataset.light==='1.00')
    await snap('night')
    await press('l')
  }
  if(!small||has('--layout')){
    await click('[data-no="41"]')
    await ready('41',0)
    await slot(3)
    for(const [w,h] of [[1850,1100],[1440,900],[1366,768],[1280,750],[1210,800],[1100,740],[1024,720],[1001,644],[960,670],[840,794],[800,900],[700,856],[640,840],[540,844],[450,824],[390,844],[375,667],[350,631],[320,568],[844,390],[740,360],[568,320]]){
      await layout(w,h)
    }
    await p.setViewportSize({width:1440,height:900});await tick()
    await slot(0)
  }
  if(!small&&!has('--layout'))await validateActions()
  if(!small||has('--layout'))assert.deepEqual(glitches,[])
  assert.deepEqual(errors,[])
}
async function validateActions(){
 const ids=await p.locator('.choice').evaluateAll(els=>els.map(e=>e.dataset.no))
 assert.equal(ids.length,13);assert.equal(new Set(ids).size,13)
 const scene=await p.locator('figure').boundingBox()
 const detailChecks=async caption=>{
   const shot=await p.screenshot({clip:{x:scene.x+.16*scene.width,y:scene.y+.275*scene.height,width:.68*scene.width,height:.45*scene.height}})
   const avg=await sharp(shot).greyscale().resize({width:180}).raw().toBuffer()
   const sum=avg.reduce((a,x)=>a+x,0)/avg.length
   const contrast=Math.sqrt(avg.reduce((a,x)=>a+(x-sum)**2,0)/avg.length)
   assert(sum>13&&sum<218&&contrast>12,[caption,sum,contrast].join(' '))
   return [caption,Number(sum.toFixed(2)),Number(contrast.toFixed(2))]
 }
 for(const id of ids){
   await click('[data-no="'+id+'"]')
   const stat=await ready(id,0)
   const labels=[await detailChecks('body')]
   await snap('car-'+id)
   await slot(3)
   labels.push(await detailChecks('macro'))
   await snap('rim-'+id)
   if(['03','04','63'].includes(id)){
     await slot(4)
     labels.push(await detailChecks('cockpit'))
     await snap('tub-'+id)
   }
   await slot(0)
   cars.push({id,title:stat.title,triangles:+stat.triangles,labels})
 }
 assert.equal(cars.reduce((a,x)=>a+x.triangles,0),2096294)
 await press('a');await ready('52',0)
 await press('d');await ready('63',0)
 await click('#next');await ready('03',0)
 await click('#previous');await ready('63',0)
 actions.push('selection')
 for(const f of [35,110,58]){
   await click('[data-mm="'+f+'"]')
   await p.waitForFunction(()=>document.querySelector('figure').dataset.motion==='still')
   const s=await state();assert.equal(s.lens,String(f))
   await snap('lens-'+f)
 }
 actions.push('lens')
 const x=scene.x+scene.width*.525,y=scene.y+scene.height*.55
 const was=await state()
 await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x+142,y+45,{steps:7});await p.mouse.up();await tick()
 assert.notEqual((await state()).yaw,was.yaw)
 await p.mouse.wheel(0,-125);await tick()
 assert.notEqual((await state()).zoom,was.zoom)
 await click('#rotating');const spin=await state()
 await p.waitForFunction(y=>document.querySelector('#yaw').textContent!==y,spin.yaw)
 await click('#rotating')
 await press('0');await ready('63',0)
 await p.mouse.dblclick(x,y);await tick()
 await p.waitForFunction(()=>document.querySelector('figure').dataset.focus==='point'&&document.querySelector('figure').dataset.motion==='still')
 await snap('pick')
 await press('Home');await ready('63',0)
 assert.equal((await state()).zoom,'1.0 ×')
 actions.push('orbit','point')
 await press('h')
 assert(await p.evaluate(()=>!document.querySelector('header').offsetHeight))
 await press('Escape')
 assert(await p.evaluate(()=>document.querySelector('header').offsetHeight>1))
 await press('f')
 await p.waitForFunction(()=>document.body.classList.contains('full'))
 await tick()
 await press('f')
 await p.waitForFunction(()=>!document.body.classList.contains('full'))
 await tick()
 actions.push('clean','full')
 const before=await state()
 const [download]=await Promise.all([p.waitForEvent('download',{timeout:40000}),p.click('#save')])
 assert.equal(await download.failure(),null)
 const raw=await readFile(await download.path())
 const s=await sharp(raw).metadata()
 const variance=(await sharp(raw).resize(320).stats()).channels[0].stdev
 assert.equal(s.format,'png');assert.equal(Math.max(s.width,s.height),3840);assert(variance>23)
 await writeFile(join(dir,'camera-sample.png'),raw)
 assert.equal((await state()).gl,0)
 assert.equal((await state()).yaw,before.yaw)
 actions.push(['photo',s.width,s.height,Number(variance.toFixed(3))])
 for(const [width,height] of [[390,844],[844,390],[320,568]]){
   await p.setViewportSize({width,height});await tick()
   await press('1');await ready('63',0)
   await snap('pick-'+width)
   await press('d');await ready('03',0)
   await press('a');await ready('63',0)
   const fits=await p.evaluate(()=>{
     const b=document.querySelector('.choice[aria-pressed=true]').getBoundingClientRect()
     return b.left>=-.4&&b.right<=innerWidth+.4
   })
   assert(fits,'choice slides into view')
 }
 actions.push('narrow')
 console.log('ACTS',JSON.stringify(actions))
}
try{
 await start()
 console.log('PASS',root)
}finally{
 const report={cars,errors,layouts,glitches,photos,actions}
 await writeFile(join(dir,'report.json'),JSON.stringify(report,null,2))
 await browser.close()
}
