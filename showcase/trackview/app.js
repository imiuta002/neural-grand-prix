(()=>{
'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const pit=$('#pit'),stage=$('#stage'),canvas=$('#race'),audio=$('#score'),cars=raceData.cars;
const {sin,cos,atan2,hypot,PI}=Math,rad=PI/180;
const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v)),plus=(a,b,k=1)=>[a[0]+k*b[0],a[1]+k*b[1],a[2]+k*b[2]];
const sub=(a,b)=>plus(a,b,-1),dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const mul=(a,s)=>[a[0]*s,a[1]*s,a[2]*s],norm=a=>hypot(a[0],a[1],a[2]),unit=a=>mul(a,1/Math.max(1e-9,norm(a)));
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const pad=(v,n=2)=>String(v).padStart(n,'0');
const set=(q,s)=>{let el=$(q);if(el.textContent!==s)el.textContent=s};
const press=(el,b)=>el.setAttribute('aria-pressed',String(!!b));
const lastFrame=2880, fps=60;
let frame=1,follow=12,slot=4,yaw=0,lift=0,zoom=1,token=0,ready=false,still=false;
let running=false,wallTime=0,baseTime=0,optimistic=false;
let stageMesh,wakeMesh,poses,registry={},surfaces=[],marks=[],toastTimer=0;
const poseAt=(id,f)=>{const j=(id*lastFrame+clamp(f,1,lastFrame)-1)*22;return poses.subarray(j,j+22)};
function tip(s){
  set('#toast',s);$('#toast').hidden=false;clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>{$('#toast').hidden=true},1700);
}
function failed(e){
  console.error(e);
  document.body.dataset.state='unavailable';$('#loader').hidden=false;
  set('#title','无法启动实时赛道，请在支持 WebGL 2 的浏览器中开启图形加速后重新打开。');
  $('#percent').style.width='0';
  for(const b of $$('button,input'))b.disabled=true;
}
function center(){
  const rail=$('#cars'),b=rail.children[follow];if(!b||!rail.clientWidth)return;
  rail.scrollLeft+=b.getBoundingClientRect().left-rail.getBoundingClientRect().left-(rail.clientWidth-b.clientWidth)/2;
}
function buildControls(){
  for(const [i,c] of cars.entries()){
    const b=document.createElement('button');b.dataset.no=c.no;b.title=c.model;b.style.setProperty('--c',c.ink);
    b.setAttribute('aria-label','跟随 '+c.no+' 号 '+c.model);
    const img=new Image();img.alt='';img.src=c.img;img.draggable=false;
    const s=document.createElement('span');s.className='card';
    const no=document.createElement('b');no.textContent=c.no;s.append(no,document.createTextNode(c.name));
    b.append(img,s);b.onclick=()=>select(i);$('#cars').append(b);
  }
  const map=$('#map'),ns='http://www.w3.org/2000/svg';
  const svg=(tag,a)=>{let p=document.createElementNS(ns,tag);for(let [k,v] of Object.entries(a))p.setAttribute(k,v);map.append(p);return p};
  const [w,h]=raceData.size;map.setAttribute('viewBox','-8 -8 '+(w+16)+' '+(h+16));
  const line='M'+raceData.route.map(p=>p.join(' ')).join('L')+'Z';
  for(const [stroke,width] of [['#08151bb8',7],['#e7eceb',2.2]])svg('path',{d:line,stroke,'stroke-width':width,fill:'none'});
  const [a,b]=raceData.route[0];svg('path',{d:'M'+a+' '+(b-5)+'v10',stroke:'#e7eceb','stroke-width':2.3});
  for(const c of cars){c.dot=svg('circle',{r:2.2,fill:c.ink,stroke:'#08151b','stroke-width':1.2})}
  for(const [f,i] of raceData.events){
    const tick=document.createElement('span');tick.style.left=(f-1)*100/(lastFrame-1)+'%';tick.dataset.n=i;$('#markers').append(tick);
    marks.push(tick);
  }
  select(follow);lens(slot);
}
function select(n){
  follow=(n+cars.length)%cars.length;
  let c=cars[follow];set('#model',c.no==='41'?'DeepSeek V4.1':c.model);set('#no',c.no);
  pit.style.setProperty('--ink',c.ink);
  for(const [j,b] of $$('#cars button').entries()){press(b,j===follow);cars[j].dot.setAttribute('r',j===follow?5:2.35)}
  $('#map').append(c.dot);center();
  $('#pair').dataset.frame=follow===12?2581:c.match;
  set('#pair',follow===12?'争冠并排':'与 63 并排');
  for(const e of marks)e.classList.toggle('active',+e.dataset.n===(follow===12?0:follow));
  document.body.dataset.car=c.no;
  dirty();
}
function lens(n){
  slot=clamp(n,1,6);yaw=0;lift=0;zoom=1;document.body.dataset.camera=String(slot);
  for(const b of $$('[data-cam]'))press(b,+b.dataset.cam===slot);
  dirty();
}
const startCount=()=>frame<26?3:frame<66?4:frame<121?5:0;
function telem(all){
  const c=cars[follow],v=all[follow];
  const sorted=cars.map((a,i)=>i).sort((i,j)=>all[j][18]-all[i][18]||i-j);
  set('#speed',String(Math.max(0,Math.round(v[20]))));set('#place','P'+(1+sorted.indexOf(follow)));
  set('#serial','F'+pad(frame,4));set('#watch','00:'+pad(Math.floor((frame-1)/fps))+'.'+pad(Math.floor((frame-1)%fps*100/fps)));
  const [ox,oy]=raceData.origin;
  for(const [i,a] of all.entries()){
    cars[i].dot.setAttribute('cx',((a[1]-oy)*raceData.scale).toFixed(2));
    cars[i].dot.setAttribute('cy',((a[0]-ox)*raceData.scale).toFixed(2));
  }
  $('#timeline').value=frame;$('#scrub').style.setProperty('--pos',((frame-1)/(lastFrame-1)*100)+'%');
  $('#prev').disabled=frame===1;$('#next').disabled=frame===lastFrame;
  for(const b of $$('#chapters button'))b.setAttribute('aria-current',String(+b.dataset.frame===frame));
  const signals=$('#signals');
  signals.hidden=frame>136;
  if(!signals.hidden){
    const count=startCount();
    signals.setAttribute('aria-label',count?count+' 盏发车灯亮起':'熄灯发车');
    for(const [i,light] of [...signals.children].entries())light.classList.toggle('lit',i<count);
    signals.style.opacity=String(clamp((137-frame)/9,0,1));
  }
  document.body.dataset.frame=String(frame);
}
const gl=canvas.getContext('webgl2',{alpha:false,antialias:true,preserveDrawingBuffer:true,depth:true,powerPreference:'high-performance'});
if(!gl||typeof DecompressionStream==='undefined'){failed('WebGL2 unavailable');return}
canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();stop();failed('Graphics context lost')});
canvas.addEventListener('webglcontextrestored',()=>location.reload());
const g=gl;
function compile(label,sources){
  const p=g.createProgram(),fields=Object.create(null);
  for(let i=0;i<2;i++){
    const shader=g.createShader(i?g.FRAGMENT_SHADER:g.VERTEX_SHADER);
    g.shaderSource(shader,sources[i].trim());g.compileShader(shader);
    if(!g.getShaderParameter(shader,g.COMPILE_STATUS))throw Error(label+' '+g.getShaderInfoLog(shader));
    g.attachShader(p,shader);g.deleteShader(shader);
  }
  g.linkProgram(p);if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(label+' '+g.getProgramInfoLog(p));
  return {p,u:n=>fields[n]??(fields[n]=g.getUniformLocation(p,n))};
}
function upload(meta,data,stage=false){
  const vao=g.createVertexArray();g.bindVertexArray(vao);
  for(const [target,buf] of [[g.ARRAY_BUFFER,data.subarray(0,meta.offset)],[g.ELEMENT_ARRAY_BUFFER,data.subarray(meta.offset)]]){
    g.bindBuffer(target,g.createBuffer());g.bufferData(target,buf,g.STATIC_DRAW);
  }
  const fields=stage==='wake'?[[0,3,g.FLOAT,false,0],[1,2,g.FLOAT,false,12]]:stage?[[0,3,g.FLOAT,false,0],[1,4,g.UNSIGNED_BYTE,false,12],[2,2,g.FLOAT,false,16]]:
     [[0,3,g.FLOAT,false,0],[1,3,g.SHORT,true,12],[2,4,g.UNSIGNED_BYTE,false,18]];
  for(const [j,n,t,norm,start] of fields){
    g.vertexAttribPointer(j,n,t,norm,stage==='wake'?20:24,start);g.enableVertexAttribArray(j);
  }
  g.bindVertexArray(null);
  return {...meta,vao};
}
let total=0;
function done(){total++;$('#percent').style.width=clamp(total*100/19,0,100)+'%'}
async function unpack(key){
  const el=$('#blob-'+key);const b=el.textContent.trim();el.remove();
  const raw=Uint8Array.fromBase64?Uint8Array.fromBase64(b):Uint8Array.from(atob(b),c=>c.charCodeAt(0));
  const buf=await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const len=new DataView(buf).getUint32(0,true);
  const meta=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,4,len)));
  done();return [meta,new Uint8Array(buf,4+len)];
}
async function loadCar(c){
  const args=await unpack('car-'+c.no);
  const m=c.mesh=upload(...args);
  m.palette=new Float32Array(m.materials.flatMap(x=>x.props));
  m.ink=[1,3,5].map(j=>parseInt(c.ink.slice(j,j+2),16)/255);
  const front=m.actors[1].origin,back=m.actors[7].origin;
  const body=m.actors[0];
  m.contact=[-front[0],(front[1]-back[1])*.5,(body.maxs[1]-body.mins[1])*.5,(body.maxs[1]+body.mins[1])*.5];
}
async function loadTexture(id,slot){
  const im=$('#tex-'+id);await im.decode();
  const tex=g.createTexture();g.activeTexture(g.TEXTURE0+slot);g.bindTexture(g.TEXTURE_2D,tex);
  g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,im);
  g.generateMipmap(g.TEXTURE_2D);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR);
  const ext=g.getExtension('EXT_texture_filter_anisotropic');
  if(ext)g.texParameterf(g.TEXTURE_2D,ext.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(4,g.getParameter(ext.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
  surfaces[slot]=tex;im.remove();done();
}
const rt={w:0,h:0,tex:g.createTexture(),fb:g.createFramebuffer(),depth:g.createRenderbuffer()};
function reflect(w,h){
  g.activeTexture(g.TEXTURE3);g.bindTexture(g.TEXTURE_2D,rt.tex);
  g.bindFramebuffer(g.FRAMEBUFFER,rt.fb);
  if(w!==rt.w||h!==rt.h){
    rt.w=w;rt.h=h;
    g.texImage2D(g.TEXTURE_2D,0,g.RGBA8,w,h,0,g.RGBA,g.UNSIGNED_BYTE,null);
    g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR);
    g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.LINEAR);
    for(const a of [g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,a,g.CLAMP_TO_EDGE);
    g.bindRenderbuffer(g.RENDERBUFFER,rt.depth);g.renderbufferStorage(g.RENDERBUFFER,g.DEPTH_COMPONENT24,w,h);
    g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,rt.tex,0);
    g.framebufferRenderbuffer(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.RENDERBUFFER,rt.depth);
    if(g.checkFramebufferStatus(g.FRAMEBUFFER)!==g.FRAMEBUFFER_COMPLETE)throw Error('Reflection surface unavailable');
  }
  g.bindTexture(g.TEXTURE_2D,null);g.viewport(0,0,w,h);
}
function matches(p,v){
  g.useProgram(p.p);
  for(const a of ['axis','up','rightv','eye'])g.uniform3fv(p.u(a),v[a]);
  g.uniform2fv(p.u('plane'),v.plane);g.uniform2fv(p.u('shift'),v.shift);g.uniform1f(p.u('nearZ'),v.nearZ);
}
const sun=unit([-.52,-.98,.245]);
function environment(v,mirror){
  const {sky,scene,road}=registry;
  g.bindVertexArray(null);g.clear(g.DEPTH_BUFFER_BIT);g.disable(g.DEPTH_TEST);
  matches(sky,v);g.uniform1i(sky.u('sky'),0);g.drawArrays(g.TRIANGLES,0,3);
  g.enable(g.DEPTH_TEST);g.bindVertexArray(stageMesh.vao);matches(scene,v);
  g.uniform1i(scene.u('sky'),0);
  g.uniform3fv(scene.u('focus'),v.focus);
  g.uniform1i(scene.u('lightCount'),startCount());
  g.uniform1f(scene.u('clipAt'),v.clear);
  for(const [kind,start,count,x,y,z,r] of stageMesh.chunks){
    if(kind===1)continue;
    const d=[x-v.eye[0],y-v.eye[1],z-v.eye[2]];
    if(kind===0){
      const a=-dot(d,v.axis);if(a+r<0 || norm(d)-r>(mirror?255:810))continue;
      if(Math.abs(dot(d,v.rightv))>a/v.plane[0]+r*1.6||Math.abs(dot(d,v.up))>a/v.plane[1]+r*1.6)continue;
    }
    if(kind===2&&v.axis[2]>.68)continue;
    g.drawElements(g.TRIANGLES,count,g.UNSIGNED_INT,start*4);
  }
  if(!mirror){
    matches(road,v);g.uniform2f(road.u('viewport'),canvas.width,canvas.height);
    g.uniform1i(road.u('aggregate'),1);g.uniform1i(road.u('patina'),2);g.uniform1i(road.u('reflection'),3);
    for(const [kind,start,count] of stageMesh.chunks)if(kind===1)g.drawElements(g.TRIANGLES,count,g.UNSIGNED_INT,start*4);
  }
  g.bindVertexArray(null);
}
function shadows(all,v){
  const {shadow}=registry;matches(shadow,v);
  g.uniform4fv(shadow.u('origin[0]'),new Float32Array(all.flatMap(a=>[a[0],a[1],cos(a[5]),sin(a[5])])));
  g.uniform4fv(shadow.u('contact[0]'),new Float32Array(cars.flatMap(c=>c.mesh.contact)));
  g.enable(g.BLEND);g.blendFunc(g.ZERO,g.ONE_MINUS_SRC_ALPHA);
  g.depthMask(false);g.drawArraysInstanced(g.TRIANGLES,0,6,13);
  g.depthMask(true);g.disable(g.BLEND);
}
function bodyPoint(a,local){
  const x=a[3],y=a[4],z=a[5],sx=sin(x),cx=cos(x),sy=sin(y),cy=cos(y),sz=sin(z),cz=cos(z);
  const right=[cy*cz,cy*sz,-sy],forward=[cz*sy*sx-sz*cx,sz*sy*sx+cz*cx,cy*sx],up=cross(right,forward);
  return [dot(local,right),dot(local,forward),dot(local,up)];
}
function paddock(all,v,mirror){
  const car=registry.car;g.useProgram(car.p);
  g.uniform2fv(car.u('plane'),v.plane);g.uniform2fv(car.u('offset'),v.shift);g.uniform1f(car.u('nearZ'),v.nearZ);
  for(const [i,c] of cars.entries()){
    const a=all[i],m=c.mesh,rel=sub(v.eye,a),dist=norm(rel),depth=dot(v.axis,rel);
    if(depth< -3||Math.abs(dot(v.rightv,rel))>depth/v.plane[0]+4.1||Math.abs(dot(v.up,rel))>depth/v.plane[1]+4.1)continue;
    if(mirror&&dist>79)continue;
    const lod=mirror?dist>19:i!==follow&&dist>53;
    for(const key of ['eye','axis','rightv','up'])g.uniform3fv(car.u(key),bodyPoint(a,key==='eye'?rel:v[key]));
    g.uniform3fv(car.u('sunLocal'),bodyPoint(a,sun));
    g.uniform3fv(car.u('accent'),m.ink);
    g.uniform4fv(car.u('palette[0]'),m.palette);
    g.uniform1i(car.u('vintage'),c.vintage?1:0);
    g.uniform1f(car.u('hot'),c.no==='14'?wakeMesh.heat[frame-1]:0);
    g.bindVertexArray(m.vao);
    for(const [j,o] of m.actors.entries()){
      const count=lod?o.lCount:o.count;if(!count)continue;
      const k=6+Math.floor((j-1)/3)*3;
      const roll=j&&j%3!==0?a[k]:0;
      g.uniform4f(car.u('pose'),o.origin[0],o.origin[1],j?a[k+2]:0,roll);
      g.uniform1f(car.u('steer'),j?a[k+1]:0);
      g.drawElements(g.TRIANGLES,count,g.UNSIGNED_INT,4*(lod?o.lFirst:o.first));
    }
  }
  g.bindVertexArray(null);
}

function wake(all,v){
  if(frame<=120)return;
  const fx=registry.wake;matches(fx,v);
  g.uniform1f(fx.u('clock'),8+(frame-1)/60);
  g.bindVertexArray(wakeMesh.vao);g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE);g.depthMask(false);
  for(const [i,flame,start,count] of wakeMesh.parts){
    const a=all[i],rel=sub(v.eye,a);
    if(norm(rel)>98||dot(v.axis,rel)<-12)continue;
    const strength=(flame?wakeMesh.flame:wakeMesh.spray)[frame-1];
    if(strength<.01)continue;
    g.uniform1f(fx.u('power'),strength);g.uniform1f(fx.u('flame'),flame);
    for(const key of ['eye','axis','rightv','up'])g.uniform3fv(fx.u(key),bodyPoint(a,key==='eye'?rel:v[key]));
    g.drawElements(g.TRIANGLES,count,g.UNSIGNED_INT,start*4);
  }
  g.bindVertexArray(null);g.depthMask(true);g.disable(g.BLEND);
}
function camera(all){
  const a=all[follow],aspect=canvas.width/canvas.height;
  const theta=-a[5],front=[sin(theta),cos(theta),0],right=[cos(theta),-sin(theta),0];
  const focus=[a[0],a[1],.478];
  const narrow=aspect<1.66;
  const [az,el,range,tanX,lead]=[
    [0,12.8,9.2,.57,.64],
    [-108,11.4,8.1,.49,.21],
    [0,10.95,.5,.88,0],
    [-36,21.6,14.7,.50,.58],
    [-81,32,25.5,.423,.32],
    [0,89.9,36.2,.56,.65]
  ][slot-1];
  let center=plus(focus,front,lead),gain=1;
  if(slot===4||slot===6||slot===5||slot===2){
    // Dolly toward a nearby rival only at the apex of an overtake.
    // Distances come from the master lap, independent of the playback rate.
    const pair=follow===12?all.slice(0,12):[all[12]];
    for(const nearest of pair){
      const gap=Math.abs(nearest[18]-a[18]);if(gap>=8.0)continue;
      const u=clamp(1-gap/8.0,0,1),smooth=u*u*(3-2*u);
      const delta=[nearest[0]-a[0],nearest[1]-a[1],0];
      const lateral=dot(delta,right);
      center=plus(center,right,lateral*smooth*.5);
      center=plus(center,front,dot(delta,front)*smooth*.27);
      if(slot===4)gain+=smooth*(.10+.033*Math.abs(lateral));
      if(slot===2)gain+=smooth*(.45+.068*Math.abs(lateral));
    }
  }
  const angle=rad*(yaw+az),elevation=rad*clamp(el+lift+(slot===2?8.2*(gain-1):0),slot===3?-65:2,89.9);

  const cosA=cos(angle),sinA=sin(angle),ce=cos(elevation),se=sin(elevation);
  let axis=plus(mul(front,-cosA*ce),right,sinA*ce);axis[2]=se;
  const rightv=plus(mul(right,cosA),front,sinA),up=cross(axis,rightv);
  let eye=plus(center,axis,range*gain);
  if(slot===3){
    const vintage=cars[follow].no==='03';
    eye=plus(focus,front,vintage?-.318:-.223);eye[2]=vintage?.902:1.259;
  }
  const tx=tanX/zoom*Math.max(1,aspect/(slot===2?3.5:slot===4?2.62:2.71))*(narrow&&slot===1?.88:narrow&&slot===4?.75:1);
  const plane=[1/tx,aspect/tx],shift=[0,slot===3?-.07:slot===6?0:slot===4?.056:slot===1?.035:slot===2?.043:-.048];
  const nearZ=slot===3?.044:.179;
  return {eye,rightv,axis,up,plane,shift,focus,nearZ,clear:slot===3?0:Math.max(0,norm(sub(eye,focus))-1.18)};
}
function queue(){
  if(!ready||token||document.hidden||still)return;
  token=requestAnimationFrame(render);
}
function resize(){
  if(still)return;
  const dpr=Math.min(1.65,devicePixelRatio||1);
  const w=Math.max(280,Math.min(2580,Math.round(stage.clientWidth*dpr)));
  const h=Math.max(160,Math.round(stage.clientHeight*w/Math.max(1,stage.clientWidth)));
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
  dirty();
}
function paint(){
  const all=cars.map((c,i)=>poseAt(i,frame)),v=camera(all);
  const reflected={...v};
  for(const key of ['eye','axis','rightv','up'])reflected[key]=[v[key][0],v[key][1],-v[key][2]];
  const k=still?.68:.44;
  reflect(Math.ceil(canvas.width*k),Math.ceil(canvas.height*k));
  environment(reflected,true);paddock(all,reflected,true);
  g.bindFramebuffer(g.FRAMEBUFFER,null);
  g.activeTexture(g.TEXTURE3);g.bindTexture(g.TEXTURE_2D,rt.tex);g.generateMipmap(g.TEXTURE_2D);
  g.viewport(0,0,canvas.width,canvas.height);
  environment(v,false);shadows(all,v);paddock(all,v,false);wake(all,v);
  telem(all);
}
let lastPaint=-1;
function render(now){
  token=0;if(!ready||still||document.hidden)return;
  if(running){
    let t=optimistic?(now-wallTime)*audio.playbackRate/1000+baseTime:audio.currentTime;
    if(t>=48&&!audio.loop){stop();frame=lastFrame}
    else frame=clamp(1+Math.floor((t%48)*fps+.00001),1,lastFrame);
    if(frame===lastPaint){queue();return}
  }
  paint();lastPaint=frame;
  if(running)queue();
}
function dirty(){lastPaint=-1;queue()}
function stop(){
  running=false;audio.pause();$('#play').setAttribute('aria-label','播放');
}
function hold(next){
  stop();frame=clamp(Math.round(next),1,lastFrame);dirty();
}
function play(){
  if(!ready||still)return;
  if(frame>=lastFrame)frame=1;
  baseTime=(frame-1)/fps;
  wallTime=performance.now();optimistic=false;
  try{
    audio.currentTime=baseTime;
    const promise=audio.play();
    if(promise)promise.catch(e=>{if(e.name!=='AbortError'&&running){optimistic=true;tip('音轨不可用，继续无声回放')}});
  }catch{optimistic=true}
  running=true;$('#play').setAttribute('aria-label','暂停');dirty();
}
function toggle(){running?stop():play()}
audio.addEventListener('ended',()=>{if(!audio.loop&&running){hold(lastFrame)}});
audio.addEventListener('pause',()=>{if(!audio.ended&&!optimistic&&running&&audio.paused)stop()});
function full(){
  const el=pit;
  if(document.fullscreenElement){document.exitFullscreen().catch(()=>{});return}
  if(el.classList.contains('cinema')){el.classList.remove('cinema');return}
  try{el.requestFullscreen({navigationUI:'hide'}).catch(()=>el.classList.add('cinema'))}
  catch{el.classList.add('cinema')}
}
function snapshot(){
  if(!ready||still)return;
  stop();still=true;
  const width=3840,height=1728;
  canvas.width=width;canvas.height=height;paint();
  const file='AI大奖赛·'+cars[follow].no+'号·机位'+slot+'·F'+pad(frame,4)+'.png';
  canvas.toBlob(data=>{
    if(!data){tip('照片未能保存，请重试');return}
    const a=document.createElement('a');a.download=file;a.href=URL.createObjectURL(data);a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),15000);tip('4K 照片已生成');
  },'image/png');
  still=false;resize();dirty();
}
function zoomBy(power){
  zoom=clamp(zoom*power,.62,slot===3?1.88:2.85);dirty();
}
const pointers=new Map();
function span(){const p=[...pointers.values()];return p.length===2?hypot(p[0].x-p[1].x,p[0].y-p[1].y):0}
canvas.addEventListener('pointerdown',e=>{
  if(e.button!==0||!ready)return;
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
  canvas.setPointerCapture(e.pointerId);canvas.focus({preventScroll:true});
});
canvas.addEventListener('pointermove',e=>{
  if(!pointers.has(e.pointerId))return;
  const a=pointers.get(e.pointerId),d=span(),dx=e.clientX-a.x,dy=e.clientY-a.y;
  a.x=e.clientX;a.y=e.clientY;
  if(pointers.size===2){const next=span();if(next>5&&d>5)zoomBy(next/d);return}
  const speed=clamp(276/canvas.clientWidth,.17,.49);
  yaw=(yaw-dx*speed)%360;
  const initial=[12.8,11.4,10.95,21.6,32,89.9][slot-1];
  lift=clamp(lift+dy*speed*.68,(slot===3?-65:2)-initial,89.9-initial);
  dirty();
});
for(const event of ['pointerup','lostpointercapture','pointercancel'])canvas.addEventListener(event,e=>pointers.delete(e.pointerId));
canvas.addEventListener('wheel',e=>{
  e.preventDefault();zoomBy(Math.exp(-clamp(e.deltaY,-120,120)*(e.ctrlKey?.011:.0028)))
},{passive:false});
canvas.addEventListener('dblclick',()=>lens(slot));
for(const btn of $$('[data-cam]'))btn.onclick=()=>lens(+btn.dataset.cam);
for(const btn of $$('#chapters button'))btn.onclick=()=>hold(+btn.dataset.frame);
for(const btn of $$('[data-rate]'))btn.onclick=()=>{
  audio.playbackRate=+btn.dataset.rate;
  for(const b of $$('[data-rate]'))press(b,b===btn);
  if(optimistic&&running){baseTime=(frame-1)/fps;wallTime=performance.now()}
};
$('#play').onclick=toggle;$('#prev').onclick=()=>hold(frame-1);$('#next').onclick=()=>hold(frame+1);
$('#timeline').addEventListener('input',e=>hold(+e.target.value));
$('#mute').onclick=()=>{audio.muted=!audio.muted;press($('#mute'),audio.muted)};
$('#loop').onclick=()=>{audio.loop=!audio.loop;press($('#loop'),audio.loop)};
$('#reset').onclick=()=>lens(slot);$('#osd').onclick=()=>{$('#telemetry').hidden=!$('#telemetry').hidden;press($('#osd'),!$('#telemetry').hidden)};
$('#snap').onclick=snapshot;$('#full').onclick=full;
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();else dirty()});
window.addEventListener('pagehide',stop);
window.addEventListener('keydown',e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||e.isComposing)return;
  const k=e.key.toLowerCase();
  if(e.repeat&&!['arrowleft','arrowright','=','-'].includes(k))return;
  if(/^[1-6]$/.test(k))lens(+k);
  else if(k===' ')toggle();
  else if(k==='arrowleft'||k==='arrowright')hold(frame+(k==='arrowleft'?-1:1)*(e.shiftKey?60:1));
  else if(k==='a'||k==='d')select(follow+(k==='a'?-1:1));
  else if(k==='home')hold(1);
  else if(k==='end')hold(lastFrame);
  else if(k==='-'||k==='='||k==='+')zoomBy(k==='-'?.89:1/.89);
  else if(k==='escape'&&pit.classList.contains('cinema'))full();
  else if(k==='escape'||k==='r')lens(slot);
  else if(k==='f')full();
  else if(k==='p')snapshot();
  else if(k==='['||k===']'){
    const a=[1,121,...raceData.events.map(q=>q[0]),2821,lastFrame].sort((a,b)=>a-b);
    hold(k==='['?a.reverse().find(n=>n<frame)||1:a.find(n=>n>frame)||lastFrame);
  }
  else if(['m','l','h'].includes(k))$({m:'#mute',l:'#loop',h:'#osd'}[k]).click();
  else return;e.preventDefault();
});
function cue(hash){
  hash=String(hash||'').replace(/^#/,'');let m;
  if((m=hash.match(/^f(\d{1,4})$/)))hold(+m[1]);
  else if((m=hash.match(/^(\d\d?)(?:\/([1-6]))?(?:\/f(\d{1,4}))?$/))){
    const id=cars.findIndex(c=>c.no===pad(+m[1]));if(id<0)return;
    select(id);if(m[2])lens(+m[2]);hold(m[3]?+m[3]:frame);
  }
}
window.addEventListener('message',e=>{
  if(e.source!==parent)return;
  if(e.data?.type==='ngp-pause')stop();
  if(e.data?.type==='ngp-cue')cue(e.data.hash);
});
window.addEventListener('hashchange',()=>cue(location.hash));
new ResizeObserver(()=>{resize();center()}).observe(stage);
async function boot(){
  buildControls();cue(location.hash);
  g.disable(g.CULL_FACE);g.disable(g.BLEND);g.depthFunc(g.LEQUAL);g.disable(g.DITHER);
  for(const [name,source] of Object.entries(programs))registry[name]=compile(name,source);
  const tasks=[...['sky','aggregate','patina'].map(loadTexture),
    unpack('poses').then(([meta,data])=>{poses=new Float32Array(data.buffer,data.byteOffset,data.byteLength/4)}),
    unpack('wake').then(([meta,data])=>{wakeMesh=upload(meta,data,'wake')}),
    unpack('stage').then(([meta,data])=>{stageMesh=upload(meta,data,true)})];
  for(const c of cars)tasks.push(loadCar(c));
  await Promise.all(tasks);
  resize();paint();
  if(g.getError()!==g.NO_ERROR)throw Error('Renderer initialization failed');
  ready=true;$('#loader').hidden=true;document.body.dataset.state='ready';center();dirty();
}
boot().catch(failed);
})();
