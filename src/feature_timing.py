"""Foreground track graphics and negative-space, masked 13-car high-speed titles."""
from html import escape
import json,re,shutil,os
from film import *
DST=HOME/'broadcastfinal';DST.mkdir(exist_ok=True)
for f in ['gsap.min.js','hyperframes.json','package.json']:
    shutil.copy2(HOME/'broadcast'/f,DST/f)
shutil.copytree(HOME/'broadcast/fonts',DST/'fonts',dirs_exist_ok=True,ignore=shutil.ignore_patterns('cn.woff2'))
content=(HOME/'broadcast/index.html').read_text()
content=content.replace('data-duration="60"',f'data-duration="{DURATION}"')
content=content.replace('id="signature" data-start="0" data-duration="6"','id="signature" data-start="0" data-duration="3.916667"')
content=content.replace('id="warm" data-start="6"',f'id="warm" data-start="{outtime(6)}"')
content=content.replace('id="tower" data-start="10" data-duration="44"',f'id="tower" data-start="{outtime(10)}" data-duration="{outtime(54)-outtime(10)}"')
content=content.replace('id="win" data-start="58"',f'id="win" data-start="{outtime(58)}"').replace('data-start="59.75"',f'data-start="{outtime(59.75)}"')
for a,b in [('5.64',3.57),('6.08',outtime(6.08)),('8.2',outtime(8.2)),('10.22',outtime(10.22)),('10.39',outtime(10.39)),('53.69',outtime(53.69)),('58',outtime(58)),('59.748',outtime(59.748))]:
    content=content.replace('},'+a+')','},'+str(b)+')')
content=content.replace('const at=58+','const at='+str(outtime(58))+'+')
content=re.sub(r'const cuts=\[.*?\]','const cuts='+json.dumps([(n-2)/FPS for n in POSITION_CHANGES]),content)
# Put the discrete change between the last trailing exposure and the first
# leading exposure. Every paused frame shows a complete numeral and name.
content=content.replace("cuts.forEach((t,i)=>tl.to(gains[i],{phase:1,duration:.34,ease:'back.out(1.15)',onUpdate:updateRows},t-.045))",
    "cuts.forEach((t,i)=>tl.set(gains[i],{phase:1,onUpdate:updateRows},t+1/48))")
assert "t+1/48" in content
css="""
.profile{position:absolute;inset:0;overflow:hidden;isolation:isolate}
.profile .veil{position:absolute;inset:0;background:linear-gradient(90deg,#030b14ee 0%,#030b14ce 19%,#041220ac 30%,#05142342 51%,#06152524 100%),linear-gradient(0deg,#0408105c,transparent 22%,#01101e59 57%,#0109135e 85%,#01091377)}
.profile.right .veil{transform:scaleX(-1)}
#car11 .veil:after{content:"";position:absolute;inset:0;background:radial-gradient(ellipse 57% 47% at 50% 43%,#020a15ab,transparent)}
.film-no{position:absolute;top:0;left:36%;width:58%;height:87%;display:flex;align-items:center;justify-content:center;isolation:isolate;mask-image:linear-gradient(180deg,#fff 8%,#ffffffe3 39%,#ffffff66 65%,transparent 90%)}
.right .film-no{left:6%}
.film-no strong{font:italic 800 1620px/.85 Race;letter-spacing:-52px;display:block;position:relative;padding:0 190px 72px 95px;
color:transparent;background:linear-gradient(165deg,var(--tint) 2%,var(--paint) 48%,var(--paint) 90%);background-clip:text;-webkit-text-stroke:6px var(--tint);opacity:.72;filter:drop-shadow(24px 10px 0 #0005)}
.ink{position:absolute;left:4.45%;width:29.2%;height:78%;top:11%;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;filter:drop-shadow(1px 6px 10px #01090f9c)}
.profile.right .ink{left:auto;right:3.8%;align-items:flex-end;text-align:right}
.marque{display:flex;align-items:center;gap:23px;color:white;white-space:nowrap}
.marque b{font:700 65px/1 Body;letter-spacing:.2px}
.marque .when{display:inline-flex;align-items:center;gap:12px;color:#f5faff;font:600 52px/1 Lap;margin-left:9px;padding-left:30px;border-left:4px solid #b7c3c6a0}
.when small{font:750 44px/1 Hans}
.metalline{height:51px;width:90px;display:block;transform:skewX(-16deg);background:linear-gradient(90deg,var(--tint) 0 25%,transparent 25% 34%,var(--tint) 34% 59%, transparent 59% 68%,var(--paint) 68% 100%)}
.model{font:italic 800 var(--size)/.91 Race;letter-spacing:-.018em;color:white;white-space:nowrap;padding:.035em .12em .075em .04em;margin:26px -.08em 0 -.035em}
.series{font:italic 800 118px/.98 Race;letter-spacing:.049em;white-space:nowrap;color:var(--tint);margin:2px 0 0 7px}
.lineart{height:9px;width:100%;background:linear-gradient(90deg,var(--paint) 0 20%,var(--tint) 20% 25%,#ffffff65 25% 40%,transparent 100%);transform-origin:left center;margin:48px 0 43px 0}
.right .lineart{background:linear-gradient(-90deg,var(--paint) 0 20%,var(--tint) 20% 25%,#ffffff65 25% 40%,transparent 100%);transform-origin:right center}
.statement{color:white;font:750 80px/1.43 Hans;letter-spacing:2.1px;white-space:nowrap;margin-left:6px}
#signature em{font-size:43px}
"""
styles=json.loads((HOME/'assets/portraits.json').read_text())
poses=json.loads((HOME/'build'/(os.getenv('REPORT','profile-poses')+'.json')).read_text())
layers=[];windows=[]
for j,p in enumerate(PORTRAITS):
    i=p.car;c=CARS[i];name=c['name'];n,tag,color,chroma,size,a,b=styles[name]
    side=poses[str(p.first+1)]['side']
    brand={'Moonshot':'Moonshot AI','Google':'Google','Z.ai':'Z.ai'}.get(c['brand'],c['brand'])
    number=c['number'];date=PROFILES[name]['release']
    shift='left' if side==1 else 'right'
    ed=f'<div class="series">{tag}</div>' if tag else ''
    layers.append(f'''<section class="clip profile {shift}" id="car{i}" style="--tint:{color};--paint:{chroma};--size:{size}px" data-start="{p.start}" data-duration="{p.length/FPS}" data-track-index="3">
 <div class="veil"></div>
 <div class="film-no" data-layout-allow-occlusion="true" data-layout-allow-overflow="true" aria-hidden="true"><strong>{number}</strong></div>
 <div class="ink">
  <div class="marque"><span class="metalline"></span><b>{escape(brand)}</b><span class="when">{date}<small>发布</small></span></div>
  <div class="model">{escape(n)}</div>{ed}
  <div class="lineart"></div>
  <p class="statement">{escape(a)}<br>{escape(b)}</p>
 </div>
</section>''')
    windows.append([i,p.start,p.end,side,bool(tag)])
content=content.replace('</style>',css+'</style>')
content=content.replace('<div class="clip" id="end"', '\n'.join(layers)+'\n<div class="clip" id="end"')
js="""
const windows=%%WINDOWS%%
for(const [i,a,b,side,flag] of windows){
 const root='#car'+i
 const dur=b-a
 tl.to('#tower',{opacity:0,duration:.15,ease:'power1.in'},a-.15)
 tl.fromTo('#tower',{opacity:0},{opacity:1,duration:.14,ease:'power1.out',immediateRender:false},b)
 tl.fromTo(root,{opacity:0},{opacity:1,duration:.19,ease:'sine.out'},a)
 tl.fromTo(root+' .film-no',{x:138*side,scale:.98},{x:-80*side,scale:1.046,duration:dur,ease:'none'},a)
 tl.fromTo(root+' .film-no strong',{y:340,opacity:0},{y:0,opacity:.72,duration:.38,ease:'expo.out'},a+.015)
 tl.fromTo(root+' .ink',{x:-8*side},{x:23*side,duration:dur,ease:'none'},a)
 tl.fromTo(root+' .model',{x:-190*side,opacity:0},{x:0,opacity:1,duration:.34,ease:'expo.out'},a+.055)
 tl.fromTo(root+' .marque',{x:-110*side,opacity:0},{x:0,opacity:1,duration:.32,ease:'power3.out'},a+.105)
 if(flag)tl.fromTo(root+' .series',{x:110*side,opacity:0},{x:0,opacity:1,duration:.32,ease:'power3.out'},a+.13)
 tl.fromTo(root+' .lineart',{scaleX:0},{scaleX:1,duration:.34,ease:'power3.out'},a+.12)
 tl.fromTo(root+' .statement',{y:51,opacity:0},{y:0,opacity:1,duration:.25,ease:'power3.out'},a+.18)
 tl.to(root,{opacity:0,duration:.2,ease:'sine.in'},b-.2)
}
tl.eventCallback('onUpdate',updateRows)
""".replace('%%WINDOWS%%',json.dumps(windows))
content=content.replace('window.__timelines.neural=tl',js+'window.__timelines.neural=tl')
content=content.replace('NEURAL GRAND PRIX • 63','NEURAL GRAND PRIX • HIGH SPEED UNIT')
font=HOME/'build/SC.ttf'
if font.is_file():
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    f=TTFont(font);chars=''.join(sorted(set(c for c in content if ord(c)>127)))
    missing={c for c in chars if ord(c) not in f.getBestCmap() and ord(c)>0x3000};assert not missing,missing
    sub=subset.Subsetter();sub.populate(text=chars);sub.subset(f)
    instantiateVariableFont(f,{'wght':750},inplace=True);f.flavor='woff2';f.save(DST/'fonts/cn.woff2')
assert (DST/'fonts/cn.woff2').exists()
(DST/'index.html').write_text(content)
(HOME/'build'/'timing-final.html').write_text(content.replace('src="gsap.min.js"', 'src="../broadcastfinal/gsap.min.js"').replace('url(fonts/', 'url(../broadcastfinal/fonts/'))
(DST/'meta.json').write_text(json.dumps(dict(id='broadcastfinal',name='NEURAL GRAND PRIX — 13 portraits')))
(HOME/'build'/'win-final.json').write_text(json.dumps(dict(windows=windows,poses=poses,frames=N,shots=CUTS),ensure_ascii=False))
print('Profiles',len(layers),'timeline',N,'frames')
