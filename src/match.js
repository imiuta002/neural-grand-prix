// One player for the full flight, two silent, on-demand decoders for the
// paired stills. The first video keeps its audio stream and flight settings.
const pairDialog=$('#match'),pairs=telemetry.match;
function installMatch(){
 const open=$('#compare'),scrub=$('#m-scrub'),alert=$('#m-alert');
 const previous=$('#m-back'),next=$('#m-step'),fp=$('#m-fback'),fn=$('#m-fstep');
 const mainLink=$('#m-main-link'),fast=$$('#match [data-dual],#match [data-main]');
 const levels=[],clips=[],modes=['正片','穿越机'];
 let a=0,b=0,local='',checked=false,revision=0,loading=false;
 const valid=(x,n,fps)=>x&&x.readyState>=2&&!x.error&&!x.seeking&&Math.floor(x.currentTime*fps+.001)+1===n;
 function busy(on){
  pairDialog.toggleAttribute('data-busy',on);
  pairDialog.setAttribute('aria-busy',String(on));
 }
 function update(){
  if(!pairDialog.open)return;
  const r=revision;
  let ok=true;
  for(const [j,x] of clips.entries()){
   if(x.error||!x.readyState){ok=false;continue}
   if(!j&&!checked){
    if(x.videoWidth!==1920||x.videoHeight!==864||Math.abs(x.duration-3091/24)>.003){
     missing();ok=false;continue;
    }
    checked=true;alert.hidden=true;pairDialog.removeAttribute('data-error');
    mainLink.hidden=!!local;$('#m-alt').hidden=!local;
   }
   const rate=j?60:24,n=j?b:a;
   if(!valid(x,n,rate)){
    const t=(n-.5)/rate;
    if(Math.abs(x.currentTime-t)>.0001)x.currentTime=t;
    ok=false;
   }
  }
  // Media events can arrive while a local WebKit view is occluded.
  // Do not wait for a visible animation frame to release the transport.
  if(ok&&r===revision&&pairDialog.open&&valid(clips[0],a,24)&&valid(clips[1],b,60)){
   busy(false);pairDialog.dataset.shown=a+','+b;
  }
 }
 function missing(){
  if(!pairDialog.open)return;
  mainLink.hidden=true;
  $('#m-alt').hidden=true;
  alert.hidden=false;pairDialog.setAttribute('data-error','');
  busy(false);
 }
 function setup(){
  if(clips.length)return;
  for(let i=0;i<2;i++){
   const x=document.createElement('video');
   x.muted=true;x.playsInline=true;x.preload='auto';
   x.disablePictureInPicture=true;x.setAttribute('aria-label',modes[i]+'定格画面');
   $(i?'#m-fpv':'#m-main').append(x);
   for(const e of ['loadedmetadata','loadeddata','canplay','seeked'])x.addEventListener(e,update);
   x.addEventListener('error',missing);clips.push(x);
  }
  clips[0].src='AI大奖赛·高清.mp4';clips[1].src=v.currentSrc||v.src;
 }
 function pick(n,master=false){
  if(!pairDialog.open)return;
  if(master){
   a=Math.min(pairs.last,Math.max(pairs.first,Math.round(n)));
   b=pairs.flight[a-pairs.first];
  }else{
   b=cap(n);a=pairs.main[b-1];
  }
  revision++;
  busy(true);delete pairDialog.dataset.shown;
  const row=rows[b-1];
  const race=pairs.stamp[a-pairs.first],offset=Math.abs(race/1000-(b-1)*1000/60);
  const i=events.reduce((best,now)=>Math.abs(now[0]-b)<Math.abs(best[0]-b)?now:best)[1];
  const rival=cars[i],gap=row[7+3*i]/1000;
  const rank=13-seq.filter(t=>t<b).length;
  const desc=b<136?(b<121?'发车格就位':b===121?'五灯同时熄灭':'起步反应'):
    b>=2821?'63 号率先冲线':!gap?'与 '+rival.no+' 号并排':(gap<0?'领先 ':'落后 ')+rival.no+' 号 '+Math.abs(gap).toFixed(2)+' 米';
  label($('#m-main-name'),pairs.scenes.filter(([k])=>a>=k).at(-1)[1]);
  label($('#m-fpv-name'),corners.filter(([k])=>b>=k).at(-1)[1]);
  label($('#m-master-n'),'F'+z(a,4));label($('#m-fpv-n'),'F'+z(b,4));
  label($('#m-rank'),'P'+rank);label($('#m-rival'),desc);
  label($('#m-offset'),offset<.0006?'同一时刻':('取样相差 '+(offset<.05?'<0.1':String(+offset.toFixed(1)))+' ms'));
  mainLink.href='分站回看.html#frame='+a;
  scrub.value=String(b);scrub.setAttribute('aria-valuetext','穿越机第 '+b+' 帧，正片第 '+a+' 帧');
  scrub.parentNode.style.setProperty('--pct',(b-1)/(length-1)*100+'%');
  for(const el of levels)el.setAttribute('aria-current',String(+el.dataset.encounter===b));
  for(const el of fast)el.setAttribute('aria-current',String(el.dataset.main?+el.dataset.main===a:+el.dataset.dual===b));
  previous.disabled=a<=pairs.first;next.disabled=a>=pairs.last;fp.disabled=b===1;fn.disabled=b===length;
  $('#m-left').disabled=b<=1;$('#m-right').disabled=b>=length;
  if(pairDialog.hasAttribute('data-error'))busy(false);
  if(!loading){
   loading=true;
   queueMicrotask(()=>{loading=false;update()});
  }
 }
 function jump(d){
  const marks=[1,121,...seq,2821,length];
  if(d<0)marks.reverse();
  pick(marks.find(k=>(k-b)*d>0)??b);
 }
 function enter(n,master=false){
  if(!pairDialog.open){
   v.pause();resume=false;dragging=false;
   pairDialog.showModal();
   pairDialog.scrollTop=0;
   setup();
  }
  pick(n,master);
 }
 function leave(play=false){
  if(!pairDialog.open)return;
  pairDialog.close();
  hold(b);
  if(play)toggle();
 }
 open.addEventListener('click',()=>enter(started?frame:2581));
 $('#m-close').addEventListener('click',()=>leave());
 $('#m-play').addEventListener('click',()=>leave(true));
 previous.addEventListener('click',()=>pick(a-1,true));next.addEventListener('click',()=>pick(a+1,true));
 fp.addEventListener('click',()=>pick(b-1));fn.addEventListener('click',()=>pick(b+1));
 $('#m-left').addEventListener('click',()=>jump(-1));$('#m-right').addEventListener('click',()=>jump(1));
 scrub.addEventListener('input',()=>pick(+scrub.value));
 pairDialog.addEventListener('cancel',e=>{e.preventDefault();leave()});
 for(const k of ['#m-select','#m-alt'])$(k).addEventListener('click',()=>$('#m-file').click());
 $('#m-file').addEventListener('change',e=>{
  const file=e.target.files[0];if(!file)return;
  e.target.value='';if(local)URL.revokeObjectURL(local);
  local=URL.createObjectURL(file);checked=false;busy(true);
  clips[0].src=local;
 });
 window.addEventListener('pagehide',e=>{if(local&&!e.persisted)URL.revokeObjectURL(local)});
 for(const [n,i] of events){
  const car=cars[i],chip=document.createElement('button'),bib=document.createElement('b'),word=document.createElement('small');
  chip.style.setProperty('--tone',car.ink);chip.dataset.encounter=n;
  chip.title='63 号与 '+car.name+' 并排';bib.textContent=car.no;word.textContent=car.name;
  chip.append(bib,word);$('#m-opponents').append(chip);levels.push(chip);
  chip.addEventListener('click',()=>pick(n));
  const tick=document.createElement('i');tick.style.setProperty('--n',(n-1)/(length-1)*100+'%');
  tick.style.setProperty('--t',car.ink);$('#m-ticks').append(tick);
 }
 for(const el of fast)el.addEventListener('click',()=>el.dataset.main?pick(+el.dataset.main,true):pick(+el.dataset.dual));
 window.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.isComposing)return;
  const key=e.key.toLowerCase();
  if(key==='c'&&!e.repeat){
   if(pairDialog.open)leave();
   else if(!document.fullscreenElement&&!deck.classList.contains('cinema'))enter(started?frame:2581);
   e.preventDefault();return;
  }
  if(!pairDialog.open)return;
  if(key==='escape')leave();
  else if(key===' '&&!e.repeat)leave(true);
  else if(key==='arrowleft'||key==='arrowright')pick(b+(key==='arrowleft'?-1:1));
  else if(e.code==='Comma'||e.code==='Period')pick(a+(e.code==='Comma'?-1:1),true);
  else if(key==='['||key===']')jump(key==='['?-1:1);
  else if(key==='home'||key==='end')pick(key==='home'?1:length);
  else return;
  e.preventDefault();
 });
 function hash(){
  const m=location.hash.match(/^#(pair|main)(\d{1,4})$/);
  if(!m)return;
  const n=Number(m[2]),master=m[1]==='main';
  if(master?n<pairs.first||n>pairs.last:n<1||n>length)return;
  enter(n,master);
 }
 window.addEventListener('hashchange',hash);hash();
}
installMatch();
