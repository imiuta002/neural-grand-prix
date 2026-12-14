(()=>{
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const {cars,rows,road,events,rate,length}=telemetry;
const v=$('video'),deck=$('#deck'),stage=$('#monitor'),slider=$('#seek'),rail=$('.rail'),tower=$('#standings'),map=$('#formation');
const label=(node,value)=>{if(node.textContent!==String(value))node.textContent=value};
const pressed=(el,b)=>el.setAttribute('aria-pressed',String(!!b));
const z=(n,b=2)=>String(n).padStart(b,'0');
const cap=n=>Math.min(length,Math.max(1,Math.round(n)));
const timeFrame=t=>cap(Math.floor(t*rate+.0002)+1);
const code=n=>z(Math.floor(n/rate/60))+':'+z(Math.floor(n/rate)%60)+':'+z(n%rate);
const places=$$('[data-at]'),rates=$$('[data-speed]');
const course='M'+road.map(p=>p.join(' ')).join('L')+'Z';
for(const tag of ['#base','#route','#lap'])$(tag).setAttribute('d',course);
const track=$('#lap'),dot=$('#dot'),trackLength=track.getTotalLength();
const corners=[[1,'末排发车'],[121,'直道加速'],[578,'入弯追拍'],[834,'穿过二号桥'],[913,'开始绕车'],[1118,'迎面跟飞'],[1365,'回到车尾'],[1528,'穿过灯拱'],[1622,'尾流追击'],[1725,'重刹入弯'],[1932,'连续变向'],[2110,'追向领跑车'],[2328,'穿过三号桥'],[2405,'侧向接近'],[2547,'轮对轮'],[2621,'拉开车距'],[2756,'冲向终点'],[2821,'率先冲线']];
const seq=events.map(([a])=>a);
let frame=0,pending=0,callback=0,dragging=false,resume=false,failed=false,started=false,painted=false;
const icons=[],items=[],positions=Array(13).fill(-1);
for(const [n,i]of events){
 const e=document.createElement('i');e.style.setProperty('--n',100*(n-1)/(length-1)+'%');e.style.setProperty('--t',cars[i].ink);$('#ticks').append(e);
}
cars.forEach((c,i)=>{
 const img=new Image();img.src=c.src;icons.push(img);
 const b=document.createElement('button');
 b.className='car'+(i===12?' focus':'');b.dataset.no=c.no;b.style.setProperty('--c',c.ink);
 b.innerHTML='<span class="place"></span><span class="no">'+c.no+'</span><span class="team">'+c.name+'<i>'+c.team+'</i></span><span class="distance"></span>';
 b.title=i===12?'回到五灯熄灭':'与 '+c.name+' 并排　'+code(c.match-1);
 b.setAttribute('aria-label',b.title);
 b.addEventListener('click',()=>{hold(c.match);if(window.matchMedia('(max-width:990px)').matches)$('#deck').scrollIntoView({block:'start'})});
 items.push({button:b,rank:b.children[0],gap:b.children[3]});tower.append(b);
});
function standings(row,n){
 const order=items.map((_,i)=>i).sort((a,b)=>row[7+b*3]-row[7+a*3]);
 for(let at=0;at<order.length;at++){
   const i=order[at],p=items[i],d=row[i*3+7];
   if(positions[i]!==at){
     positions[i]=at;
     p.button.style.gridRow=String(at+1);label(p.rank,z(at+1));
   }
   p.button.classList.toggle('same',i!==12&&d===0);
   p.button.toggleAttribute('data-behind',d<0);
   label(p.gap,i===12?'—':d===0?'并排':(d>0?'+':'−')+(Math.abs(d)/1000).toFixed(2));
 }
 label($('#rank'),'P'+(positions[12]+1));
}
let ctx=map.getContext('2d'),cw=0,ch=0,scale=1;
function resize(){
 const rect=map.getBoundingClientRect();
 if(!rect.width||!rect.height)return;
 const ratio=Math.min(devicePixelRatio||1,2.5);
 cw=rect.width;ch=rect.height;scale=ch/23.6;
 map.width=Math.round(cw*ratio);map.height=Math.round(ch*ratio);
 ctx.setTransform(map.width/cw,0,0,map.height/ch,0,0);
 $('.legend').style.setProperty('--grid',(scale*5)+'px');
 if(frame)plan(rows[frame-1],frame);
}
const point=(x,y)=>[cw*.5+x*scale,ch*.5+y*scale];
function line(x1,y1,x2,y2,ink,width=1){
 ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.lineWidth=width;ctx.strokeStyle=ink;ctx.stroke();
}
function plan(data,n){
 if(!cw||!ch||!painted)return;
 const center=cw*.5,s=data[0]/1000;
 const X=d=>center+(d-s)*scale;
 const yTop=ch*.5-9.25*scale,yBase=ch*.5+9.25*scale;
 ctx.fillStyle='#0b1519';ctx.fillRect(0,0,cw,ch);
 ctx.fillStyle='#142328';ctx.fillRect(0,yTop,cw,yBase-yTop);
 const left=s-center/scale,right=s+center/scale;
 const shadow=Math.floor(left/5)*5;
 for(let i=shadow;i<=right;i+=5){
   const x=Math.round(X(i))+.5;
   line(x,yTop,x,yBase,i%20===0?'#273a3f':'#1e3035',.85);
   line(x,yBase,x,yBase+4,'#486065');
 }
 for(const sign of [-1,1])line(0,ch*.5+sign*scale*4.6,cw,ch*.5+sign*scale*4.6,'#1d3035');
 line(0,ch*.5,cw,ch*.5,'#21363b');
 for(const y of [yTop,yBase])line(0,y,cw,y,'#4b5f63',1);
 // Timing stripe each time the car nears the finish. The reference plane
 // is the leading edge of the front wing, not the car's centre.
 for(const station of [0,2700]){
   if(X(station)>-10&&X(station)<cw+10){
     for(let j=0;j<2;j++)for(let k=0;k<26;k++){
       const gap=(yBase-yTop)/26;ctx.fillStyle=(j+k)%2?'#9ba9ac':'#192428';
       ctx.fillRect(X(station)+j*gap,yTop+k*gap,gap+.1,gap+.1);
     }
   }
 }
 // Move the hovering camera's ground projection and heading with its
 // actual 3D keyframes. The tapered wedge indicates direction only.
 const [cx,cy]=point(data[4]/1000,data[5]/1000);
 const rad=data[6]*Math.PI/18000;
 ctx.save();ctx.translate(cx,cy);ctx.rotate(rad);
 ctx.fillStyle='#5bffd21a';ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(scale*14,scale*-6.4);ctx.lineTo(scale*14,scale*6.4);ctx.closePath();ctx.fill();
 for(const y of [-1,1])line(0,0,scale*14,scale*6.4*y,'#5bffd251',1);
 ctx.restore();
 // Paired vehicles share the same ground scale. Measurements are in
 // millimetres. The older cars are correspondingly shorter in plan.
 for(let i=0;i<cars.length;i++){
   const [px,py]=point(data[i*3+7]/1000,data[i*3+8]/1000);
   if(px<-3.4*scale||px>cw+3.4*scale)continue;
   ctx.save();ctx.translate(px,py);ctx.rotate(data[i*3+9]*Math.PI/18000);
   const width=scale*6.4,height=scale*2.6;
   ctx.shadowColor='#000c';ctx.shadowBlur=4;ctx.shadowOffsetY=2;
   ctx.drawImage(icons[i],-width/2,-height/2,width,height);
   ctx.restore();
   const above=data[i*3+8]<=0,side=above?-1:1,ty=py+side*scale*2.66;
   if(i===12){
     line(px+scale*2.948,py-1.4*scale,px+scale*2.948,py+1.4*scale,'#5bffd2',1.3);
   }
   if(px>11&&px<cw-11){
     ctx.textBaseline='middle';ctx.textAlign='center';
     ctx.fillStyle=cars[i].ink;ctx.font='600 '+Math.max(10,Math.min(13,scale*1.75))+'px Numeral,monospace';
     const y=Math.max(7,Math.min(ch-7,ty));ctx.fillText(cars[i].no,px,y);
   }
 }
 ctx.save();ctx.translate(cx,cy);ctx.rotate(rad);
 ctx.beginPath();ctx.moveTo(9,0);ctx.lineTo(-7,-6);ctx.lineTo(-4,0);ctx.lineTo(-7,6);ctx.closePath();
 ctx.fillStyle='#5bffd2';ctx.fill();ctx.lineWidth=1.5;ctx.strokeStyle='#06382f';ctx.stroke();ctx.restore();
}
function draw(n,force=false){
 n=cap(n);if(frame===n&&!force)return;
 frame=n;const row=rows[n-1];
 rail.style.setProperty('--pct',(100*(n-1)/(length-1))+'%');
 slider.value=n;slider.setAttribute('aria-valuetext','第 '+n+' 帧');
 label($('#frame'),'F'+z(n,4));label($('#time'),code(v.ended&&!pending?length:n-1));
 label($('#speed'),row[1]);label($('#height'),(row[2]/100).toFixed(2));label($('#lens'),(row[3]/10).toFixed(1));
 $('#prev').disabled=n===1;$('#next').disabled=n===length;
 for(const p of places)p.setAttribute('aria-current',String(n===+p.dataset.at));
 label($('#shot'),corners.filter(([a])=>n>=a).at(-1)[1]);
 const s=row[0]/1000;
 const m=track.getPointAtLength(((s+2700)%2700)*trackLength/2700);
 dot.setAttribute('cx',m.x);dot.setAttribute('cy',m.y);
 track.setAttribute('stroke-dasharray',Math.min(1,Math.max(0,s/2700))*trackLength+' '+(trackLength+6));
 standings(row,n);plan(row,n);
}
function cancel(){
 if(!callback)return;
 if(v.cancelVideoFrameCallback)v.cancelVideoFrameCallback(callback);else cancelAnimationFrame(callback);
 callback=0;
}
function follow(){
 if(callback||v.paused||v.ended||failed)return;
 const tick=(now,meta)=>{
   callback=0;
   if(!pending&&!v.seeking&&!dragging&&!v.paused&&!v.ended)draw(timeFrame(meta?meta.mediaTime:v.currentTime));
   follow();
 };
 callback=v.requestVideoFrameCallback?v.requestVideoFrameCallback(tick):requestAnimationFrame(tick);
}
function active(){
 const playing=!v.paused&&!v.ended;
 const a=playing?'暂停':v.ended?'从头再看':'播放';
 $('#play use').setAttribute('href',playing?'#stop':'#start');
 $('#play').setAttribute('aria-label',a);$('#glass').setAttribute('aria-label',a);
 if(playing){hide();follow();}else cancel();
}
function hide(){if(!started){started=true;$('#poster').hidden=true;}}
function seek(n){
 hide();cancel();pending=cap(n);
 draw(pending,true);
 if(v.readyState>0)v.currentTime=(pending-1+.18)/rate;
}
function hold(n){v.pause();resume=false;seek(n)}
function toggle(){
 if(failed)return;
 if(!v.paused){v.pause();return;}
 if(v.ended||frame===length&&!pending)seek(1);
 v.play().catch(e=>{if(e.name!=='AbortError')fail()});
}
function nextPass(dir){
 const goal=dir>0?seq.find(k=>k>frame):seq.slice().reverse().find(k=>k<frame);
 hold(goal??(dir>0?(frame<2821?2821:length):(frame>121?121:1)));
}
function rateSet(k){v.playbackRate=k;rates.forEach(el=>pressed(el,+el.dataset.speed===k));}
function fail(){failed=true;cancel();$('#error').hidden=false}
function stretch(){
 const on=!!document.fullscreenElement||deck.classList.contains('cinema');
 $('#fullscreen').setAttribute('aria-label',on?'退出全屏':'全屏');
}
async function full(){
 if(deck.classList.contains('cinema'))deck.classList.remove('cinema');
 else if(document.fullscreenElement)await document.exitFullscreen();
 else{try{await deck.requestFullscreen({navigationUI:'hide'})}catch{deck.classList.add('cinema')}}
 stretch();
}
function loop(){v.loop=!v.loop;pressed($('#repeat'),v.loop)}
function mute(){v.muted=!v.muted;pressed($('#mute'),v.muted)}
v.addEventListener('error',fail);
v.addEventListener('loadedmetadata',()=>{if(pending)seek(pending)});
v.addEventListener('seeked',()=>{
 const d=timeFrame(v.currentTime);
 if(v.seeking||pending&&pending!==d)return;
 pending=0;draw(d,true);follow();
});
v.addEventListener('volumechange',()=>{$('#mute use').setAttribute('href',v.muted?'#nosound':'#sound');pressed($('#mute'),v.muted);});
v.addEventListener('pause',()=>{active();if(!pending&&!v.seeking&&!v.ended)draw(timeFrame(v.currentTime),true)});
v.addEventListener('play',active);v.addEventListener('playing',follow);
v.addEventListener('ended',()=>{pending=0;active();draw(length,true)});
slider.addEventListener('pointerdown',e=>{dragging=true;resume=!v.paused;v.pause();if(slider.setPointerCapture)slider.setPointerCapture(e.pointerId)});
slider.addEventListener('input',()=>{if(!dragging)v.pause();seek(+slider.value)});
function release(){if(!dragging)return;dragging=false;if(resume){resume=false;v.play().catch(()=>{})}}
window.addEventListener('pointerup',release);window.addEventListener('pointercancel',release);
$('#play').addEventListener('click',toggle);$('#glass').addEventListener('click',toggle);
$('#prev').addEventListener('click',()=>hold(frame-1));$('#next').addEventListener('click',()=>hold(frame+1));
$('#repeat').addEventListener('click',loop);$('#mute').addEventListener('click',mute);
$('#fullscreen').addEventListener('click',full);document.addEventListener('fullscreenchange',stretch);
for(const b of places)b.addEventListener('click',()=>hold(+b.dataset.at));
for(const b of rates)b.addEventListener('click',()=>rateSet(+b.dataset.speed));
$('#open').addEventListener('click',()=>v.pause());
$('#save').addEventListener('click',()=>{
 const anchor=document.createElement('a');anchor.href=v.currentSrc||v.src;
 anchor.download='AI大奖赛·一镜到底·高清60.mp4';document.body.append(anchor);anchor.click();anchor.remove();
});
window.addEventListener('keydown',e=>{
 if($('#match').open||e.altKey||e.ctrlKey||e.metaKey||e.isComposing)return;
 const k=e.key.toLowerCase();
 if(e.repeat&&!['arrowleft','arrowright'].includes(k))return;
 if(k===' ')toggle();
 else if(k==='arrowleft'||k==='arrowright')hold(frame+(k==='arrowleft'?-1:1));
 else if(k==='['||k===']')nextPass(k==='['?-1:1);
 else if(k==='home')hold(1);
 else if(k==='end')hold(length);
 else if(k==='m')mute();
 else if(k==='l')loop();
 else if(k==='f')full();
 else if(k==='escape'&&deck.classList.contains('cinema'))full();
 else return;
 e.preventDefault();
});
const observer=new ResizeObserver(resize);observer.observe(map);
Promise.all(icons.map(ic=>ic.decode())).then(()=>document.fonts.ready).then(()=>{
 painted=true;resize();document.body.dataset.plan='ready';
});
draw(1,true);
if(/^#f[0-9]{1,4}$/.test(location.hash))hold(+location.hash.slice(2));
if(v.error)fail();
/* @paired */
})();
