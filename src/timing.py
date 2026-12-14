"""Generate an offline HyperFrames timing graphic from race and benchmark records."""
from pathlib import Path
from race import *
from html import escape
from itertools import chain
HERE=Path(__file__).resolve().parents[1]
dst=HERE/'broadcast'
names=['Claude Fable 5.2','Gemini 4 Neon','MiniMax M4','Kimi K3.1 Pro','Muse Wonder','Qwen4 Max','GLM-5.4','Grok 4.7','DeepSeek V4.1 Flash','GPT-5','GPT-4','GPT-3']
pos=''.join(f'<div class="slot">P{k}</div>' for k in range(13,0,-1))
rows=''
for i in reversed(range(12)):
    c=CARS[i]
    value=f"{c['score']:.1f}" if c['score'] else '经典组'
    rows+=f'<div class="entry"><span class="oppo">前车</span><span class="swatch" style="background:{c["color"]}"></span><b>{names[i]}</b><span class="rating">{value}</span></div>'
rows+='<div class="entry top"><span class="stripe"></span><b>领跑全场</b><i>LEADER</i></div>'
times=json.dumps([round(t*24)/24 for t in reversed(PASS)])
content='''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=3840,height=1728">
<title>NEURAL GRAND PRIX • 63</title>
<script src="gsap.min.js"></script>
<style>
@font-face{font-family:Race;src:url(fonts/race.woff2);font-style:italic;font-weight:800}
@font-face{font-family:Body;src:url(fonts/body.woff2);font-weight:700}
@font-face{font-family:Lap;src:url(fonts/num.woff2);font-weight:600}
@font-face{font-family:Hans;src:url(fonts/cn.woff2);font-weight:750}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:3840px;height:1728px;background:transparent;overflow:hidden}
#root{width:100%;height:100%;position:relative;overflow:hidden;--mint:#59FFD7;--carbon:#071316;color:#fff;font:700 48px/1 Body,Hans,sans-serif}
.clip{position:absolute}
#signature,#warm,#tower{top:80px;left:104px}
#signature{filter:drop-shadow(0 3px 13px #030f19bb);isolation:isolate}
#signature>div{display:flex;align-items:center;gap:28px}
#signature strong{font:750 78px/1.12 Hans;letter-spacing:-2px;transform:skew(-9deg)}
#signature em{font:italic 800 40px/.86 Race;letter-spacing:1px;color:var(--mint)}
#signature p{margin-top:18px;font:750 32px/1.4 Hans;letter-spacing:6px}
#signature .hair{height:68px;width:4px;background:#fff;transform:skew(-12deg)}
#signature:before,#win:before{content:"";position:absolute;inset:-110px -340px -120px -116px;background:radial-gradient(ellipse at left 35%,#040c15aa 20%,#02071100 70%);z-index:0}
#signature>*,#win>*{position:relative;z-index:1}
#warm{top:78px;filter:drop-shadow(0 2px 4px #07111a66)}
#warm #grid{display:flex;align-items:center;gap:25px;width:410px;height:100px;background:#071316ed;clip-path:polygon(0 0,100% 0,95.5% 100%,0 100%)}
#grid i{background:var(--mint);color:var(--carbon);padding:7px 33px 10px 22px;display:block;font:italic 800 76px/1.15 Race;clip-path:polygon(0 0,100% 0,89% 100%,0 100%)}
#grid b{font:750 46px/1 Hans}
#tower{width:670px;filter:drop-shadow(0 3px 12px #0610184d)}
#legend{background:rgba(6,17,23,.89);color:#e0e7ec;font:750 30px/1 Hans;letter-spacing:1px;height:58px;display:flex;align-items:center;padding:0 24px;justify-content:space-between}
#legend small{font:600 27px/1 Lap;color:#c2d2da}
#hero{display:flex;align-items:center;gap:16px;background:#071316f2;height:94px;margin-top:3px}
#place{width:156px;overflow:hidden;height:94px;background:var(--mint);color:#06181a;clip-path:polygon(0 0,100% 0,88% 100%,0 100%)}
.slot{height:94px;font:italic 800 76px/90px Race;text-align:center;padding-right:15px;font-variant-numeric:tabular-nums}
#no{font:italic 800 46px/1 Race;color:var(--mint)}
#hero strong{font:700 52px/1 Body;letter-spacing:-.9px}
#hero .rating{color:var(--mint);font-size:43px}
.rating{margin-left:auto;padding-right:23px;font:600 37px/1 Lap,Hans;font-variant-numeric:tabular-nums}
#deck{height:76px;overflow:hidden;margin-top:3px;background:#071316e8}
.entry{display:flex;align-items:center;gap:20px;height:76px;white-space:nowrap}
.oppo{display:inline-block;text-align:center;width:114px;font:750 32px/1 Hans;color:#d0d9dc}
.swatch{height:38px;width:12px;transform:skew(-10deg);border:1px solid #f7fcff55}
.entry b{font:700 39px/1 Body,Hans;letter-spacing:-.44px}
.top{background:var(--mint);color:var(--carbon);padding:0 26px}
.top b{font-size:38px}
.top i{margin-left:auto;font:italic 800 43px/1 Race}
.stripe{display:inline-block;width:98px;height:38px;background:repeating-linear-gradient(111deg,currentColor 0 9px,transparent 10px 17px)}
#win{bottom:318px;left:165px;width:1320px;color:white;isolation:isolate;filter:drop-shadow(0px 6px 16px #02080999)}
#win:before{inset:-650px -500px -590px -180px;background:radial-gradient(ellipse at left,#01080ee8 0%,#06101cc7 32%,transparent 73%)}
#cheq{width:285px;height:74px;background:repeating-conic-gradient(#fff 0 25%,transparent 0 50%) 50%/74px 74px;transform:skew(-13deg);margin:0 0 21px 31px}
#win #big{font:italic 800 481px/.89 Race;letter-spacing:-15px;color:var(--mint)}
#win #champ{font:italic 800 148px/1.11 Race;letter-spacing:-2px;margin:11px 0 22px}
#win #sub{display:flex;gap:26px;align-items:center;font:750 51px/1.32 Hans;letter-spacing:3px}
#sub i{color:var(--mint);font:italic 800 59px/1 Race}
#end{inset:0;background:#010304}
</style></head>
<body><div id="root" data-composition-id="neural" data-start="0" data-duration="60" data-width="3840" data-height="1728">
<section class="clip" id="signature" data-start="0" data-duration="6" data-track-index="1">
<div><strong>AI 大奖赛</strong><span class="hair"></span><em>NEURAL<br>GRAND PRIX</em></div>
<p>无人驾驶　虚构赛事</p></section>
<section class="clip" id="warm" data-start="6" data-duration="2.5" data-track-index="1">
<div id="grid"><i>P13</i><b>末位起跑</b></div></section>
<section class="clip" id="tower" data-start="10" data-duration="44" data-track-index="1">
<div id="legend"><span>即时名次</span><small>2026.12.12</small><span>片中综合分</span></div>
<div id="hero"><div id="place"><div id="positions" data-layout-allow-overflow="true" data-layout-allow-occlusion="true">__POSITIONS__</div></div><i id="no">63</i><strong>GPT-6.3</strong><span class="rating">__HERO_RATING__</span></div>
<div id="deck"><div id="lineup" data-layout-allow-overflow="true" data-layout-allow-occlusion="true">__ROWS__</div></div>
</section>
<section class="clip" id="win" data-start="58" data-duration="2" data-track-index="1">
<div id="cheq"></div><div id="big">P1</div><div id="champ">GPT-6.3 ASTRA</div><div id="sub">末位发车<i>/</i>超越 12 辆</div>
</section>
<div class="clip" id="end" data-track-index="2" data-start="59.75" data-duration="0.25"></div>
</div>
<script>
window.__timelines=window.__timelines||{};
const tl=gsap.timeline({paused:true})
const cuts=__PASSES__
const gains=cuts.map(()=>({phase:0}))
const move=(id,y)=>gsap.quickSetter(id,"y","px")
const moveRank=move("#positions"), moveRival=move("#lineup")
function updateRows(){
  const n=gains.reduce((a,b)=>a+b.phase,0)
  moveRank(-94*n)
  moveRival(-76*n)
  for(const id of ["positions","lineup"]){
    Array.from(document.getElementById(id).children).forEach((el,j)=>{
      el.style.visibility=Math.abs(j-n)<.99999?"inherit":"hidden"
    })
  }
}
tl.fromTo('#signature',{opacity:0,y:25},{opacity:1,y:0,duration:.36,ease:'power3.out'},.07)
  .fromTo('#signature p',{y:21,opacity:0},{y:0,opacity:1,duration:.28,ease:'power4.out'},.3)
  .to('#signature',{opacity:0,duration:.22},5.64)
  .fromTo('#warm',{x:-77,opacity:0},{x:0,opacity:1,duration:.23,ease:'power4.out'},6.08)
  .to('#warm',{opacity:0,duration:.2},8.2)
  .fromTo('#tower',{opacity:0,x:-50},{opacity:1,x:0,duration:.3,ease:'power4.out'},10.22)
  .fromTo('#deck',{opacity:0},{opacity:1,duration:.22},10.39)
cuts.forEach((t,i)=>tl.to(gains[i],{phase:1,duration:.34,ease:'back.out(1.15)',onUpdate:updateRows},t-.045))
tl.to('#tower',{opacity:0,duration:.24},53.69)
tl.fromTo('#win',{opacity:0},{duration:.01,opacity:1},58)
;['#big','#cheq','#champ','#sub'].forEach((key,j)=>{
 const at=58+[0,.085,.145,.19][j]
 tl.set(key,{opacity:0},0)
 tl.set(key,{opacity:1},at)
 tl.fromTo(key,{y:[68,38,49,33][j]},{y:0,duration:[.21,.13,.17,.14][j],ease:'power4.out'},at)
})
tl.fromTo('#end',{opacity:0},{opacity:1,duration:.212,ease:'sine.inOut'},59.748)
window.__timelines.neural=tl
tl.seek(0)
updateRows()
</script></body></html>'''
content=content.replace('__ROWS__',rows).replace('__POSITIONS__',pos).replace('__PASSES__',times).replace('__HERO_RATING__',f"{CARS[H]['score']:.1f}")
(HERE/'build'/'timing-standalone.html').write_text(content.replace('src="gsap.min.js"', 'src="../broadcast/gsap.min.js"').replace('url(fonts/', 'url(../broadcast/fonts/'))
(dst/'index.html').write_text(content)
if os.path.isfile('build/SC.ttf'):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    f=TTFont('build/SC.ttf')
    chars=''.join(set(q for q in content if ord(q)>127))
    sub=subset.Subsetter();sub.populate(text=chars);sub.subset(f)
    instantiateVariableFont(f,{'wght':750},inplace=True)
    f.flavor='woff2';f.save(dst/'fonts/cn.woff2')
