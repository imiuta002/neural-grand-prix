'use strict';
const $=s=>document.querySelector(s),$$=s=>Array.from(document.querySelectorAll(s));
const icons=id=>'<svg aria-hidden="true"><use href="#'+id+'"/></svg>';
const pageNames=BOOTH.pages,roomInfo=BOOTH.info, library=BOOTH.media, clocks=BOOTH.map;
const roomByFile=new Map(Object.entries(pageNames).map(([k,v])=>[v,k]));
const artByFile=new Map(library.map(x=>[x.file,x.key]));
const rooms=new Map(),loaded=new Set(),pending=new Map();
let current='',lastPath='',waitTimer=0,needClock=false;
const guide=$('#guide'),syncButton=$('#syncButton'),choices=$('#choices');
const available=(id)=>Object.hasOwn(roomInfo,id);
const titleFor=id=>roomInfo[id]?.[0]||'AI 大奖赛';
const pad=(n,l=2)=>String(n).padStart(l,'0');
const tellPanel=(id,type,extra={})=>rooms.get(id)?.contentWindow?.postMessage({type,...extra},'*');
const hideWait=()=>{clearTimeout(waitTimer);$('#waiting').hidden=true};
const focusNow=()=>{
  if(!guide.open&&choices.hidden&&current!=='library'){
    const stage=rooms.get(current);
    stage?.focus({preventScroll:true});tellPanel(current,'ngp-focus');
  }
};
function stop(){
  if(current==='library')gallery.pause();
  else if(current)tellPanel(current,'ngp-pause');
}
function cue(id,hash){
  if(!hash)return;
  if(!loaded.has(id)){pending.set(id,hash);return}
  tellPanel(id,'ngp-cue',{hash});
}
function dismiss(){
  choices.hidden=true;syncButton.setAttribute('aria-expanded','false');needClock=false;
}
function showGuide(){
  if(guide.open){guide.close();return}
  stop();dismiss();guide.showModal();guide.scrollTop=0;
}
function showPanel(id,hash){
  let el=rooms.get(id);
  if(!el){
    el=document.createElement('iframe');el.title=titleFor(id);el.className='room';el.id='room-'+id;
    el.setAttribute('allow','autoplay; fullscreen; picture-in-picture');el.allowFullscreen=true;
    el.src='资源/'+pageNames[id]+(hash?'#'+hash:'');
    rooms.set(id,el);$('#screens').appendChild(el);
  }else {el.hidden=false;cue(id,hash)}
  if(!loaded.has(id)){
    $('#waitLabel').textContent='正在载入'+titleFor(id);
    waitTimer=setTimeout(()=>{if(current===id&&!loaded.has(id))$('#waiting').hidden=false},110);
  }else focusNow();
}
function cleanPath(s){
  let path=String(s||'director').replace(/^#/,'');
  try{path=decodeURIComponent(path)}catch{return 'director'}
  const [id,...rest]=path.split('/');
  if(!available(id))return 'director';
  const h=rest.join('/');
  if(!h)return id;
  if(id==='library')return library.some(x=>x.key===h)?path:id;
  if(id==='track'&&/^\d{1,2}\/[1-6]\/f\d{1,4}$/.test(h))return path;
  return /^(?:(?:frame=|main|pair|f)?\d{1,4})(?:\/[1-7])?$/.test(h)?path:id;
}
function route(s,record=true){
  let path=cleanPath(s),[id,...rest]=path.split('/'),hash=rest.join('/');
  hideWait();dismiss();if(guide.open)guide.close();
  if(current&&current!==id)stop();
  const changed=current!==id;
  for(const [key,el] of rooms)el.hidden=key!==id;
  current=id;
  document.body.dataset.room=id;
  document.title='AI 大奖赛 · '+titleFor(id)+' | 互动完整版';
  if(record&&lastPath!==path){
    try{history.pushState({path},'','#'+path)}catch{location.hash=path}
  }
  lastPath=path;
  const primary=id==='wheel'?'bench':id==='board'?'library':id;
  for(const a of $$('#rooms a')){
    if(a.dataset.room===primary){
      a.setAttribute('aria-current','page');
      const holder=$('#rooms'),r=a.getBoundingClientRect(),b=holder.getBoundingClientRect();
      if(r.right>b.right-2||r.left<b.left)holder.scrollLeft+=r.left-b.left-b.width/2+r.width/2;
    }else a.removeAttribute('aria-current');
  }
  syncButton.hidden=!['director','flight','track','race','board'].includes(id);
  $('#archive').hidden=id!=='library';
  if(id==='library'){gallery.open(hash);return}
  if(!changed&&!hash&&loaded.has(id))return focusNow();
  showPanel(id,hash);
}
function clockMenu(d){
  if(!needClock||choices.hidden)return;
  const a=d.mainFrame||clocks.main[d.flightFrame-1],b=d.flightFrame||clocks.flight[a-clocks.first];
  const area=$('#targets');area.replaceChildren();
  if(!a&& !b){$('#hint').textContent='赛道载入中，请稍后再试。';return}
  $('#source').textContent=titleFor(current)+' · F'+pad(d.mainFrame||b,4);
  $('#hint').textContent=!b?'穿越机和自由视角从发车格跟到冲线，片头与片尾没有这一机位。':'已暂停。按赛道时间定位到另一视角，慢镜头也能对应。';
  const options=[
    ['race','完整比赛','frame=',a],['track','自由视角','f',b],['flight','穿越机','f',b],
    ['director','四机位导播','frame=',a>=2710&&a<=2983?a:0],
    ['flight','双机位定格','main',b?a:0]
  ];
  for(const [dest,label,prefix,n] of options){
    if(!available(dest)||dest===current&&prefix!=='main')continue;
    const item=document.createElement('button');item.type='button';
    const no=document.createElement('b');
    no.textContent=n?'F'+pad(n,4):dest==='director'?'仅决胜弯':'仅比赛中';
    item.append(label,no);item.insertAdjacentHTML('beforeend',icons('forward'));
    item.disabled=!n;
    item.onclick=()=>route(dest+'/'+prefix+n);
    area.append(item);
  }
}
function openClock(){
  if(choices.hidden===false){dismiss();focusNow();return}
  needClock=true;choices.hidden=false;syncButton.setAttribute('aria-expanded','true');
  $('#source').textContent='同一时刻';$('#hint').textContent='正在读取比赛时钟…';$('#targets').replaceChildren();
  tellPanel(current,'ngp-clock');
}
function activate(file){
  const [raw,anchor]=file.split('#');let name;
  try{name=decodeURIComponent(raw)}catch{return}
  if(roomByFile.has(name))route(roomByFile.get(name)+(anchor?'/'+anchor:''));
  else if(artByFile.has(name))route('library/'+artByFile.get(name));
}
window.addEventListener('message',e=>{
  const d=e.data;
  if(!d||typeof d!=='object'||!rooms.has(d.id)||rooms.get(d.id).contentWindow!==e.source)return;
  if(d.type==='ngp-ready'){
    loaded.add(d.id);rooms.get(d.id).dataset.ready='yes';
    if(pending.has(d.id)){cue(d.id,pending.get(d.id));pending.delete(d.id)}
    if(current===d.id){hideWait();focusNow();if(needClock)tellPanel(current,'ngp-clock')}
    else tellPanel(d.id,'ngp-pause');
  }
  if(current!==d.id)return;
  if(d.type==='ngp-navigate'&&typeof d.file==='string')activate(d.file);
  if(d.type==='ngp-guide')showGuide();
  if(d.type==='ngp-time')clockMenu(d);
  if(d.type==='ngp-follow'&&available('track')){
    if(d.id==='garage'&&Object.hasOwn(BOOTH.battles,d.car))route('track/'+d.car+'/4/f'+BOOTH.battles[d.car]);
    if(d.id==='director'&&d.at>=2710&&d.at<=2983)route('track/63/4/f'+clocks.flight[d.at-clocks.first]);
  }
  if(d.type==='ngp-garage'&&d.id==='track'&&Object.hasOwn(BOOTH.battles,d.car))route('garage/'+d.car+'/1');
  if(d.type==='ngp-touched')dismiss();
});
function resolveAddress(){const p=cleanPath(location.hash);if(p!==lastPath)route(p,false)}
window.addEventListener('popstate',resolveAddress);
window.addEventListener('hashchange',resolveAddress);
window.addEventListener('pagehide',stop);
window.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey)return;
  if(e.key==='?'||e.key==='F1'){e.preventDefault();showGuide();return}
  if(guide.open)return;
  if(e.key==='Escape'&&!choices.hidden){dismiss();focusNow();return}
  if(current==='library'){gallery.key(e);return}
  if(e.target!==document.body||!choices.hidden)return;
  if(/^([ 0-9]|ArrowLeft|ArrowRight|Home|End|[a-z])$/.test(e.key)){
    tellPanel(current,'ngp-key',{key:e.key});e.preventDefault();
  }
});
document.addEventListener('click',e=>{
  if(!e.target.closest('#choices,#syncButton'))dismiss();
  const a=e.target.closest('a[href^="#"]');
  if(!a||e.button!==0||e.altKey||e.ctrlKey||e.metaKey)return;
  e.preventDefault();route(a.getAttribute('href'));
});
for(const [id,[title,desc]] of Object.entries(roomInfo)){
  const link=document.createElement('a');link.href='#'+id;
  const text=document.createElement('span');text.textContent=desc;
  link.append(title,text);link.insertAdjacentHTML('beforeend',icons('forward'));$('#directory').append(link);
}
$('#dismiss').onclick=()=>guide.close();$('#helpButton').onclick=showGuide;syncButton.onclick=openClock;
guide.addEventListener('close',focusNow);
guide.addEventListener('click',e=>{if(e.target!==guide)return;const r=guide.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)guide.close()});
window.ngpRoute=route;window.ngpGuide=showGuide;window.ngpStop=stop;
window.addEventListener('DOMContentLoaded',()=>route(location.hash,false),{once:true});
