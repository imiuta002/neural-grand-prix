import {chromium} from "playwright-core"
import {pathToFileURL} from "node:url"
import {readFile,writeFile} from 'node:fs/promises'
import sharp from 'sharp'
const grid=JSON.parse(await readFile('assets/grid.json'))
const hero=grid.find(c=>c.number==='63')
const group=grid.filter(c=>c!==hero).sort((a,b)=>Number(a.number)-Number(b.number))
const imgs=c=>`<img alt="${c.name}" src="cartest_grid/${c.name}.png"/>`
const entries=group.map((car,i)=>{
 const dark=['Claude','GLM','Kimi'].includes(car.name)
 return `<section style="--color:${car.color};--detail:${car.accent};--ink:${dark?'#081419':'white'}">
   <div class=machine>${imgs(car)}</div>
   <div class=details><div class=number>${car.number}</div>
   <div class=entry><b>${car.model}</b><span>${car.name==='Kimi'?'Moonshot AI':car.brand}</span></div></div>
 </section>`
}).join('')
const html=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>NEURAL GRAND PRIX | AI 大奖赛车队图鉴</title>
<style>
@font-face{font-family:Race;src:url(../node_modules/@fontsource/barlow-condensed/files/barlow-condensed-latin-900-italic.woff2)}
@font-face{font-family:Bold;src:url(../broadcast/fonts/body.woff2)}
@font-face{font-family:Mono;src:url(../broadcast/fonts/num.woff2)}
*{box-sizing:border-box}body{margin:0;display:block;background:#f5f5f1;color:#09191f;font-family:Bold,'PingFang SC',sans-serif;width:3840px;height:2160px;overflow:hidden}
header{position:relative;height:623px;overflow:hidden;background:radial-gradient(ellipse at 76% 52%,#365058 0,#142c33 30%,transparent 57%),linear-gradient(119deg,#09151c,#061519);color:white;border-bottom:9px solid #57ebce}
header:before{content:"";position:absolute;inset:0 0 0 1530px;background:repeating-linear-gradient(115deg,transparent 0, transparent 113px,#d5faef06 114px,#d5faef06 116px)}
.heading{position:absolute;left:153px;top:87px;display:flex;align-items:center;gap:42px;color:#c0d1d4;font-family:'PingFang SC',sans-serif;font-weight:600;letter-spacing:10px;font-size:50px}
.heading:before{content:'';display:block;width:125px;height:32px;transform:skewX(-25deg);background:linear-gradient(90deg,#47f9d1 0 35%,transparent 35% 43%,#47f9d1 43% 71%,transparent 71% 79%,#47f9d1 79%)}
h1{position:absolute;left:140px;top:168px;margin:0;font:178px/1 Race;letter-spacing:-4px}
.lead{position:absolute;top:418px;left:152px;display:flex;align-items:center;gap:40px}
.lead .number{--color:#49FAD3;--ink:#08191d;--detail:#f7faf8;width:184px;font-size:94px}
.lead strong{font:76px/1 Bold}
.lead .brand{padding-left:37px;line-height:1;border-left:2px solid #567479;font:50px/1.05 Bold;color:#c6dadd}
.hero{position:absolute;width:2170px;right:52px;top:40px;height:557px}
img{width:100%;display:block;position:relative}
.machine:before,.hero:before,.machine:after,.hero:after{content:"";position:absolute;border-radius:100%;filter:blur(9px);background:#0e1e248a;left:7%;right:7%;bottom:11%;height:6%}
.machine:after,.hero:after{height:3%;filter:blur(4px);bottom:11.1%;left:14%;right:14%;opacity:.32}
.hero:before,.hero:after{bottom:10%;height:9%;filter:blur(27px);background:#000c}
.hero:after{height:2%;bottom:11.7%;filter:blur(9px);opacity:.81}
main{display:grid;width:3660px;margin:0 auto;padding-top:21px;grid-template-columns:repeat(4,1fr);grid-template-rows:repeat(3,465px)}
section{position:relative;height:465px;display:flex;flex-flow:column;justify-content:flex-start;align-items:center}
section:not(:nth-child(4n)):after{content:'';display:block;position:absolute;right:0;top:57px;bottom:51px;width:2px;background:#cdd5d2}
section:nth-child(n+5):before{content:'';display:block;position:absolute;left:45px;right:45px;top:0;height:2px;background:#cdd5d2}
.machine{width:851px;height:217px;position:relative;margin-top:38px}
section:first-child .machine:before{left:17%;right:17%}
section:nth-child(2) .machine:before{left:14%;right:14%}
.details{width:787px;display:flex;align-items:center;gap:37px;margin-top:30px}
.number{background:var(--color);position:relative;width:127px;height:98px;color:var(--ink);font:78px/.96 Race;text-align:center;display:flex;justify-content:center;align-items:center;padding-right:9px;clip-path:polygon(15% 0,100% 0,85% 100%,0 100%)}
.number:after{content:'';display:block;position:absolute;inset:0;clip-path:polygon(94% 0,100% 0,85% 100%,79% 100%);background:var(--detail)}
.entry{display:flex;flex-flow:column;line-height:1.1;gap:13px}
.entry b{font:58px/1 Bold;letter-spacing:-1.5px;white-space:nowrap}
.entry span{color:#526068;font:35px/1 Bold;letter-spacing:.4px}
footer{height:121px;margin:0 132px;border-top:3px solid #173238;display:flex;align-items:center;justify-content:space-between}
footer .caption{font:500 31px/1 'PingFang SC',sans-serif;color:#44565e;letter-spacing:2px}
footer .total{font:30px/1 Mono;letter-spacing:3px;color:#30454c}
</style>
<header><div class=heading>AI 大奖赛<span>车队图鉴</span></div><h1>NEURAL GRAND PRIX</h1><div class=lead><div class=number>63</div><strong>GPT-6.3 Astra</strong><div class=brand>OpenAI</div></div><div class=hero>${imgs(hero)}</div></header>
<main>${entries}</main>
<footer><span class=caption>车身数字为赛车编号，参赛与赞助关系均属虚构。</span><span class=total>13 DRIVERLESS CARS &nbsp; / &nbsp; 04 GENERATIONS</span></footer>
</html>`
await writeFile('build/cartest_team.html',html)
const app=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-networking']})
try{
 const page=await app.newPage({viewport:{width:3840,height:2160},offline:true})
 await page.goto(pathToFileURL('build/cartest_team.html').href)
 const report=await page.evaluate(async()=>{
   await document.fonts.ready
   await Promise.all([...document.images].map(im=>im.decode()))
   for(let l of document.querySelectorAll('.entry b')){
    let size=58
    while(l.getBoundingClientRect().width>624 && size>22){size--;l.style.fontSize=size+'px'}
   }
   const title=document.querySelector('h1').getBoundingClientRect()
   const hero=document.querySelector('.hero').getBoundingClientRect()
   const entries=[...document.querySelectorAll('section')].map(s=>({name:s.querySelector('b').textContent,fontsize:getComputedStyle(s.querySelector('b')).fontSize,room:Math.round(s.getBoundingClientRect().right-s.querySelector('b').getBoundingClientRect().right)}))
   return {images:document.images.length,overlap:title.right-hero.left,entries,width:document.body.scrollWidth,height:document.body.scrollHeight}
 })
 console.log(report)
 const img=await page.screenshot({type:'png',path:'build/cartest_team.png',animations:'disabled'})
 await sharp(img).resize(1680).jpeg({quality:94,chromaSubsampling:'4:4:4'}).toFile('build/cartest_team.jpg')
}finally{await app.close()}
