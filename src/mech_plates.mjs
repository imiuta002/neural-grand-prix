/* Transparent, 2x leader lines and titles from the same projected anchors
   used in the self-contained wheel study. No artwork is attached by eye. */
import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
import {readFile,writeFile,mkdir,copyFile,rename,access,link} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import sharp from 'sharp'
import {graphics} from './mech_labels.mjs'
const D='build/mechanics'
const frames=JSON.parse(await readFile(D+'/positions.json','utf8'))
const all=process.argv.includes('--all')
const inspect=process.argv.includes('--inspect')
const stamp=n=>String(n).padStart(4,'0')+'.png'
const keys=process.argv.filter(n=>/^\d+$/.test(n)).map(Number)
const poses=all?frames.map(f=>f.f):keys.length?keys:[1,59,74,105,153,187,215,228,238,257,265,321]
const stage=all?D+'/type':D+'/try'
await mkdir(stage,{recursive:true})
const f=type=>pathToFileURL(resolve('broadcastfinal/fonts/'+type+'.woff2')).href
const html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>@font-face{font-family:Pit;src:url('+f('race')+');font-style:italic;font-weight:800}@font-face{font-family:Numeral;src:url('+f('num')+');font-weight:600}html,body{width:1920px;height:864px;overflow:hidden;margin:0;background:transparent}svg text{font-family:"PingFang SC","Microsoft YaHei",sans-serif}svg text[style*="CN"]{font-family:"PingFang SC","Microsoft YaHei",sans-serif!important}</style><body></body></html>'
const test=stage+'/stage.html'
await writeFile(test,html)
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-networking','--mute-audio','--allow-file-access-from-files']})
sharp.concurrency(3);sharp.cache(false)
const labels=new Map()
const issues=[]
const files=async f=>{try{await access(f);return true}catch{return false}}
try {
 const page=await browser.newPage({viewport:{width:1920,height:864},deviceScaleFactor:2,offline:true})
 page.on('pageerror',e=>issues.push(e.message))
 page.on('console',m=>{if(m.type()==='error')issues.push(m.text().slice(0,250))})
 await page.goto(pathToFileURL(resolve(test)).href)
 await page.evaluate(async()=>{await Promise.all([document.fonts.load('italic 800 40px Pit'),document.fonts.load('600 24px Numeral')]);await document.fonts.ready})
 for(const n of poses){
    const name=stamp(n),buf=graphics(frames[n-1]),dest=stage+'/'+name
    const a=buf.includes('opacity=')
    if(!labels.has(buf)){
        const problem=await page.evaluate(async s=>{
           document.body.innerHTML=s;await document.fonts.ready
           const bad=[]
           for(const t of document.querySelectorAll('text,polyline,circle')){
              const r=t.getBoundingClientRect()
              if(r.x<4||r.y<4||r.bottom>860||r.right>1916||r.width<=0||r.height<=0)bad.push([t.tagName,t.textContent,Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)])
           }
           return bad
        },buf)
        assert(problem.length===0,JSON.stringify([n,problem]))
        const image=await page.screenshot({type:'png',omitBackground:true,animations:'disabled'})
        const info=await sharp(image).metadata()
        assert(info.width===3840&&info.height===1728&&info.hasAlpha)
        const tmp=dest+'.part';await writeFile(tmp,image);await rename(tmp,dest)
        labels.set(buf,dest)
    } else {
        const tmp=dest+'.temp'+process.pid
        try{await link(labels.get(buf),tmp)}catch{await copyFile(labels.get(buf),tmp)}
        await rename(tmp,dest)
    }
    if(!all||inspect){
        let raw
        for(const key of ['raw','proxy','motion','amber','studio','research']){
            const p=D+'/'+key+'/'+name
            if(await files(p)){raw=p;break}
        }
        if(raw){
            const base=await sharp(raw).resize(1920,864,{fit:'fill'}).png().toBuffer()
            const layer=await sharp(dest).resize(1920,864).png().toBuffer()
            const combined=await sharp(base).composite([{input:layer}]).png().toBuffer()
            await sharp(combined).resize(1160).png().toFile(D+'/view/'+name)
        }
    }
    if(!all||n%25===0)console.log('ART',n,a)
 }
 assert.deepEqual(issues,[])
 await writeFile(stage+'/coverage.json',JSON.stringify({poses:poses.length,unique:labels.size,issues},null,2))
 console.log('OK',poses.length,labels.size)
}finally{await browser.close()}
