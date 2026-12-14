import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {resolve,join} from 'node:path'
import {writeFile,mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'
import sharp from 'sharp'
const args=process.argv.slice(2)
const root=args.includes('--root')?args[args.indexOf('--root')+1]:'build/orbit', preview=args.includes('--quick'), embedded=args.includes('--embedded')
const dest='build/orbit/'+(embedded?'inset':'proof')
await mkdir(dest,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--mute-audio','--allow-file-access-from-files','--disable-background-timer-throttling',...(args.includes('--soft')?['--use-angle=swiftshader']:[])]})
const p=await browser.newPage({offline:true,viewport:{width:1440,height:910}})
p.setDefaultTimeout(25000)
let q=p
const errors=[],layouts=[],glitches=[],picks=[]
let returned=false
p.on('pageerror',e=>{errors.push(e.message);console.log('ERROR',e.message.slice(0,340))})
p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())})
p.on('console',m=>{if(m.type()==='error'){console.log('CONSOLE',m.text().slice(0,420));errors.push(m.text().slice(0,100))}})
const tick=async()=>q.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r)))))
const click=async sel=>{await q.locator(sel).click();await tick()}
const pic=async file=>{await tick();return await p.screenshot({path:join(dest,file+'.jpg'),fullPage:false,quality:92,type:'jpeg'})}
const current=()=>q.evaluate(()=>{const f=document.querySelector('figure');return {...f.dataset,angle:document.querySelector('#angle').textContent,scale:document.querySelector('#scale').textContent,sep:Number(document.querySelector('#explode').value)}})
const pose=async n=>{await click('[data-i="'+n+'"]');assert.equal((await current()).group,String(n))}
const arrive=async n=>q.waitForFunction(n=>Number(document.querySelector('#explode').value)===n&&document.querySelector('#move').textContent===(n?'合拢轮组':'展开轮组'),n)
const layout=async(w,h)=>{
 await p.setViewportSize({width:w,height:h});await tick()
 const m=await q.evaluate(()=>{
    const r=s=>document.querySelector(s).getBoundingClientRect()
    const buttons=[...document.querySelectorAll('button')].map(b=>[b.id||b.textContent.trim(),b.getBoundingClientRect()]).filter(([k,r])=>r.width>=1)
    const bad=buttons.filter(([s,r])=>r.left<-.3||r.right>innerWidth+.3||r.width<24||r.height<24).map(([k])=>k)
    const joint=buttons.filter(([a,b])=>buttons.some(([t,c])=>t!==a&&Math.min(b.right,c.right)-Math.max(b.left,c.left)>1&&Math.min(b.bottom,c.bottom)-Math.max(b.top,c.top)>1)).map(([s])=>s)
    const overflow=[...document.querySelectorAll('h1,header,nav,.tools,.actions,.timeline,.sequence,#desc,main')].filter(x=>x.offsetWidth&&x.scrollWidth>x.clientWidth+2).map(v=>v.id||v.className||v.localName)
    return {w:innerWidth,h:innerHeight,scroll:document.documentElement.scrollWidth,hmax:document.documentElement.scrollHeight,art:Math.round(r('canvas').width),bottom:Math.ceil(r('.timeline').bottom),group:r('figure').height,bad,joint,overflow}
 })
 console.log('LAY',m.w,m.h,m.scroll,m.bottom,m.bad,m.joint,m.overflow)
 layouts.push(m)
 if([320,390,768,844,1440].includes(w))await pic('view-'+w)
 if(m.bad.length||m.joint.length||m.overflow.length||w+1<m.scroll||m.bottom>h+3)glitches.push(m)
}
try{
 await p.goto(pathToFileURL(resolve(root,embedded?'05号·拆解台.html':'05号·轮组检视.html')).href,{waitUntil:'load',timeout:100000})
 if(embedded){
    await p.click('#inspect3d')
    await p.waitForSelector('#viewer')
    q=await (await p.$('#viewer')).contentFrame()
 }
 await q.waitForFunction(()=>document.body.dataset.state)
 const state=await q.evaluate(()=>[document.body.dataset.state,document.body.dataset.triangles])
 console.log('STATE',state)
 assert.deepEqual(state,['ready','73666'])
 await q.evaluate(()=>document.fonts.ready)
 const initial=await pic('open')
 if(!preview){
   const geom=await q.locator('canvas').boundingBox()
   for(const [u,v,id] of [[.77,.365,4],[.364,.48,1],[.642,.458,3],[.14,.59,2]]){
     await p.mouse.click(geom.x+geom.width*u,geom.y+geom.height*v)
     await tick()
     const hit=Number((await current()).group)
     picks.push(hit)
     console.log('pick',u,v,id,hit)
     assert.equal(hit,id)
     await p.keyboard.press('Home')
     await tick();assert.equal((await current()).group,'0')
   }
   await p.keyboard.press('ArrowRight');await tick()
   assert.equal((await current()).angle,'62°')
   await p.keyboard.press('ArrowLeft');await tick()
   assert.equal((await current()).angle,'52°')
   if(embedded){
     await p.keyboard.press('Escape')
     await p.waitForFunction(()=>!document.querySelector('#orbitLayer')?.open&&!document.querySelector('#viewer'))
     await p.keyboard.press('5')
     await p.waitForFunction(()=>document.querySelector('#serial').textContent==='F265'&&!document.querySelector('video').seeking)
     await p.keyboard.press('d')
     await p.waitForSelector('#viewer')
     q=await (await p.$('#viewer')).contentFrame()
     await q.waitForFunction(()=>document.body.dataset.state==='ready')
     await tick()
     assert.equal((await current()).group,'4')
     assert(await p.evaluate(()=>document.querySelector('video').paused))
     await p.keyboard.press('Escape')
     await p.waitForFunction(()=>!document.querySelector('#orbitLayer')?.open&&!document.querySelector('#viewer'))
     assert.equal(await p.textContent('#serial'),'F265')
     await p.click('#play')
     await p.waitForFunction(()=>!document.querySelector('video').paused)
     await p.keyboard.press('d')
     await p.waitForSelector('#viewer')
     q=await (await p.$('#viewer')).contentFrame()
     await q.waitForFunction(()=>document.body.dataset.state==='ready')
     assert(await p.evaluate(()=>document.querySelector('video').paused))
     await q.locator('#exit').click()
     await p.waitForFunction(()=>!document.querySelector('video').paused&&!document.querySelector('#viewer'))
     returned=true
     await p.keyboard.press('1')
     await p.keyboard.press('d')
     await p.waitForSelector('#viewer')
     q=await (await p.$('#viewer')).contentFrame()
     await q.waitForFunction(()=>document.body.dataset.state==='ready')
   }
 }
 await pose(4)
 await pic('caliper')
 await pose(6)
 await pic('drive')
 await click('#stop')
 await q.waitForFunction(()=>document.querySelector('figure').dataset.dyno==='rest')
 await pic('stop')
 assert(Number((await current()).heat)>.1)
 if(!preview){
    await click('#stop')
    await q.waitForFunction(()=>document.querySelector('figure').dataset.dyno==='ready')
    assert(Number((await current()).rpm)>8)
    for(let i=1;i<6;i++){await pose(i);await pic('group-'+i)}
    await pose(0)
    await click('#collapse');await arrive(0)
    const closed=await pic('closed')
    const compare=async a=>sharp(a).greyscale().resize(280,167,{fit:'fill'}).raw().toBuffer()
    const l=await compare(initial),r=await compare(closed)
    assert(l.reduce((s,v,i)=>s+Math.abs(v-r[i]),0)/l.length>4)
    await click('#collapse');await arrive(1000)
    await click('[data-bearing="2"]')
    await q.waitForFunction(()=>document.querySelector('#angle').textContent==='180°')
    await pic('back')
    await click('#plus');assert.notEqual((await current()).scale,'1.0 ×')
    await click('#minus')
    await click('#autorotate');const a=await current();await p.waitForTimeout(520);assert.notEqual(a.angle,(await current()).angle)
    await click('#autorotate')
    const box=await q.locator('canvas').boundingBox(),x=box.x+box.width*.4,y=box.y+box.height*.5
    const was=await current()
    await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x+151,y+40,{steps:7});await p.mouse.up();await tick()
    assert.notEqual((await current()).angle,was.angle)
    await p.mouse.wheel(0,-120);await tick();assert.notEqual((await current()).scale,was.scale)
    await click('#home')
    const area=await q.locator('#explode').boundingBox()
    await p.mouse.click(area.x+area.width*.47,area.y+area.height*.5)
    assert(Math.abs((await current()).sep-470)<4)
    await click('#home')
    for(const [w,h]of [[1440,910],[1366,768],[1210,792],[1110,740],[1000,730],[900,695],[830,690],[768,1024],[640,830],[560,860],[501,780],[430,932],[390,844],[375,667],[360,640],[320,568],[844,390],[740,360],[568,320]])await layout(w,h)
    if(embedded){await q.locator('#exit').click();await p.waitForFunction(()=>!document.querySelector('#orbitLayer')?.open)}
    assert.deepEqual(glitches,[])
    assert.deepEqual(errors,[])
    const record={state,layouts,glitches,errors,picks,returned}
    await writeFile(dest+'/checks.json',JSON.stringify(record,null,2))
 }
 console.log('PASS',root)
}finally{await browser.close()}
