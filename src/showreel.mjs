/* Film contact print and full-resolution team proofs. Source exposures are
   indexed by the same cut list as the picture and the music. */
import sharp from 'sharp'
import {chromium} from 'playwright-core'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {readFile,writeFile,mkdir,copyFile} from 'node:fs/promises'
import assert from 'node:assert/strict'
sharp.concurrency(2);sharp.cache(false)
const dir='build/feature-proof',out=process.env.OUTDIR||(process.cwd().endsWith('/制作工程')?'..':'../output/AI大奖赛·赛道特别版')
const stills='build/stills48'
const shots=JSON.parse(await readFile(dir+'/takes.json','utf8'))
const roster=JSON.parse(await readFile('assets/grid.json','utf8'))
assert.equal(shots.length,48)
const pad=n=>String(n).padStart(2,'0'),stamp=k=>String(k).padStart(4,'0')
const tc=f=>pad(Math.floor(f/1440))+':'+pad(Math.floor(f/24)%60)+':'+pad(f%24)
const pageFile=dir+'/contacts.html',carDir=out+'/赛车档案'
const W=3840,H=4700
const html=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>
@font-face{font-family:Race;src:url(../../broadcastfinal/fonts/race.woff2);font-style:italic;font-weight:800}
@font-face{font-family:Lap;src:url(../../broadcastfinal/fonts/num.woff2);font-weight:600}
*{box-sizing:border-box}body{width:${W}px;margin:0;padding:64px 80px 50px;background:#081113;color:#f5fffa;font-family:"PingFang SC",sans-serif;font-weight:650}header{position:relative;display:flex;align-items:center;gap:39px;margin-bottom:50px;height:144px}.flag{width:170px;height:85px;margin-left:17px;transform:skewX(-17deg);background:repeating-conic-gradient(#5ffdd5 0 25%,transparent 0 50%) 50%/85px 85px}.zh{font-size:102px;letter-spacing:-6px;transform:skewX(-10deg)}i{font:italic 800 85px/1 Race}.r{margin-left:auto;text-align:right;color:#5ffdd5;font:italic 800 83px/1.02 Race}header small{display:block;font:600 31px/1.6 Lap;color:#b0bfbd;letter-spacing:1px}.pipe{height:86px;width:3px;background:#5ffdd5}
main{display:grid;grid-template-columns:repeat(4,1fr);gap:32px 21px}article{min-width:0}img{display:block;width:100%;aspect-ratio:20/9;object-fit:cover}
p{display:flex;gap:18px;align-items:center;margin:0;padding:21px 4px 5px;line-height:1.27;font-size:33px;color:#e2eceb}p span{display:block;white-space:nowrap}p i{font-size:41px;min-width:52px;color:#64ffc8;padding:0 2px}p time{margin-left:auto;font:600 30px/1.05 Lap;color:#a5b9bd}article.portrait p i{color:var(--tint)}footer{border-top:2px solid #355050;margin-top:44px;padding-top:27px;display:flex;align-items:center;justify-content:space-between;color:#baccce;font:600 33px/1.4 Lap,"PingFang SC",sans-serif}footer span{display:flex;align-items:center;gap:18px}footer em{font:italic 800 39px/1 Race;color:#5ffdd5}
</style><body><header><div class="flag"></div><div class="zh">AI 大奖赛　赛道特别版</div><div class="pipe"></div><i>NEURAL GRAND PRIX</i><div class="r">48 SHOTS &nbsp; / &nbsp; 13 CARS<small>3840 × 1728　 ·　 24 FPS　 ·　 02:08:19</small></div></header><main>${shots.map(s=>{
 const intro=s.source.includes('1/36'),c=roster.find(r=>s.source.startsWith(r.name+' •'))
 const tint=c&&c.name==='GPT-6.3'?'#5ffdd5':['GLM','Kimi'].includes(c?.name)?c.color:(c?.accent||'#5ffdd5')
 return '<article class="'+(intro?'portrait':'race')+'" style="--tint:'+tint+'"><img src="../stills48/'+stamp(s.pick)+'.jpg"><p><i>'+pad(s.shot)+'</i><span>'+s.name+'</span><time>'+tc(s.first-1)+'</time></p></article>'
}).join('')}</main><footer><span><em>NO. 63</em>　无人方程式　 /　 2.700 KM　 /　 末位发车</span><span>原创配乐《破风》　 /　 123 BPM　　·　　时间码　分 ∶ 秒 ∶ 帧</span></footer></body></html>`
await writeFile(pageFile,html)
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-networking','--allow-file-access-from-files']})
try{
 const page=await browser.newPage({viewport:{width:W,height:H},offline:true})
 await page.goto(pathToFileURL(resolve(pageFile)).href)
 await page.evaluate(async()=>{await document.fonts.ready;await Promise.all(Array.from(document.images,i=>i.decode()))})
 const meta=await page.evaluate(()=>[document.documentElement.scrollWidth,document.documentElement.scrollHeight,[...document.querySelectorAll('p')].filter(p=>p.scrollWidth>p.clientWidth+1).map(p=>p.innerText)])
 assert(meta[0]===W&&meta[2].length===0,JSON.stringify(meta))
 const bytes=await page.screenshot({type:'jpeg',quality:95,fullPage:true})
 await writeFile(out+'/48镜预览.jpg',bytes)
 await sharp(bytes).resize(1250).jpeg({quality:89}).toFile(dir+'/contacts-review.jpg')
 console.log(meta,'48 shots')
 // A companion print without HUD graphics. Use the same camera takes as the
 // master, with a double-width row for the approach and the crossing.
 const packet=[1,3,6,8,9,10,14,18,20,22,23,26,28,30,32,35,37,39,40,42,43,44,45,46,47,48]
 assert.equal(packet.length,26)
 const crops=dir+'/clean'
 await mkdir(crops,{recursive:true})
 const labels=[]
 for(const [i,key] of packet.entries()){
  const s=shots[key-1],name=stamp(s.pick)+'.jpg',wide=key===43||key===44
  await sharp('build/feature/'+stamp(s.pick)+'.png').resize(wide?1920:1090).jpeg({quality:97,chromaSubsampling:'4:4:4'}).toFile(crops+'/'+name)
  labels.push('<article class="'+(wide?'big':'')+'"><img src="clean/'+name+'"><p><i>'+pad(i+1)+'</i><span>'+s.name+'</span><time>'+tc(s.pick-1)+'</time></p></article>')
 }
 const clean=html.replace('48 SHOTS &nbsp; / &nbsp; 13 CARS','26 STILLS &nbsp; / &nbsp; 13 CARS')
   .replace('</style>','article.big{grid-column:span 2}article.big p{color:#5ffdd5}</style>')
   .replace(/<main>[\s\S]*?<\/main>/,'<main>'+labels.join('')+'</main>')
 const file=dir+'/clean.html'
 await writeFile(file,clean)
 await page.setViewportSize({width:W,height:3100})
 await page.goto(pathToFileURL(resolve(file)).href)
 await page.evaluate(async()=>{await document.fonts.ready;await Promise.all(Array.from(document.images,i=>i.decode()))})
 const measures=await page.evaluate(()=>[document.documentElement.scrollWidth,document.images.length,Array.from(document.querySelectorAll('p')).filter(p=>p.scrollWidth>p.clientWidth+1).length])
 assert.deepEqual(measures,[3840,26,0])
 const frames=await page.screenshot({type:'jpeg',quality:95,fullPage:true})
 await writeFile('build/clean26.jpg',frames)
 await writeFile(out+'/26镜预览.jpg',frames)
 await sharp(frames).resize(1100).jpeg({quality:91}).toFile(dir+'/clean-review.jpg')
 console.log('26 clean frames')
}finally{await browser.close()}
await mkdir(carDir,{recursive:true})
for(const s of shots.filter(s=>s.source.includes('1/36'))){
 const c=roster.find(c=>s.source.startsWith(c.name+' •'))
 const img='build/feature/'+stamp(s.pick)+'.png',plate=stills+'/key_'+stamp(s.pick)+'.png'
 const dst=join(carDir,pad(c.number)+' · '+c.model+'.jpg')
 const {width,height}=await sharp(img).composite([{input:plate}]).jpeg({quality:97,chromaSubsampling:'4:4:4',mozjpeg:false}).toFile(dst)
 assert(width===3840&&height===1728)
 console.log(c.name)
}
