// WebGL 2 studio. Units are metres in the film's chassis space.
(()=>{
'use strict';
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const canvas=$('canvas'),stage=$('figure'),rail=$('#rail');
const setText=(q,t)=>{let n=$(q);if(n.textContent!==t)n.textContent=t;};
const toggle=(q,t)=>q.setAttribute('aria-pressed',String(!!t));
const clamp=(x,l,h)=>Math.max(l,Math.min(h,x));
const mod=x=>((x%360)+360)%360;
const plus=(a,b,k=1)=>a.map((x,i)=>x+b[i]*k);
const sub=(a,b)=>plus(a,b,-1);
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const unit=a=>{let s=Math.max(1e-8,Math.hypot(...a));return a.map(v=>v/s);};
const mix=(a,b,u)=>a*(1-u)+b*u;
const lerp=(a,b,u)=>a.map((v,i)=>mix(v,b[i],u));
const ease=x=>{x=clamp(x,0,1);return x*x*(3-2*x);};
const rad=Math.PI/180;
const reduce=matchMedia('(prefers-reduced-motion:reduce)');
const info=Object.fromEntries(grid.map((c,i)=>[c.id,{...c,index:i}]));
const color=s=>[1,3,5].map(i=>parseInt(s.slice(i,i+2),16)/255);
const pad=n=>String(n).padStart(2,'0');
const eras={vintage:'复古方程式',classic:'宽胎时代',modern:'现代方程式',hero:'未来方程式'};
const tint={'03':'#ffe1ab','04':'#ff7259','05':'#ffcb6e','09':'#59cbff','14':'#ff6885','24':'#72b7ff','31':'#63b9ff','40':'#c691ff','41':'#8db7ff','47':'#d4dee4','52':'#ff974f','54':'#c4f31e','63':'#65ffcf'};
function fatal(reason){
  $('#loading').hidden=false;
  $('#loading').classList.add('error');
  setText('#loading span',reason);
  document.body.dataset.state='unavailable';
  for(const q of $$('.marks button,.lens button,.magnify button,.tools button'))q.disabled=true;
}
let notice=0;
function toast(t,ms=1600){
  clearTimeout(notice);setText('#toast',t);
  $('#toast').hidden=false;
  notice=setTimeout(()=>{$('#toast').hidden=true;},ms);
}
const hashid=()=>location.hash.match(/^#(?:car=)?([0-9]{1,2})(?:[/-]([1-7]))?$/);
let current=info[pad(Number(hashid()?.[1]))]||info['63'], slot=Number(hashid()?.[2]||1)-1;
for(const v of grid){
  const b=document.createElement('button');
  b.type='button';b.className='choice';b.dataset.no=v.id;b.title=v.model;b.disabled=!v.ready;
  b.style.setProperty('--ink',tint[v.id]);
  b.setAttribute('aria-label',v.id+' 号 '+v.model);
  const line=document.createElement('span');line.className='carline';
  const no=document.createElement('b'),name=document.createElement('span');
  no.textContent=v.id;name.textContent=v.title;
  const picture=new Image();picture.src=v.img;picture.alt='';
  line.append(no,name);b.append(picture,line);b.onclick=()=>loadCar(info[v.id]);
  rail.append(b);
}
function centerSelected(){
  if(!rail.offsetWidth)return;
  const b=rail.children[current.index];
  const delta=b.getBoundingClientRect().left-rail.getBoundingClientRect().left;
  rail.scrollTo({left:rail.scrollLeft+delta-(rail.clientWidth-b.offsetWidth)/2,behavior:'instant'});
}
function header(){
  const c=current;
  document.title=c.model+'  ·  围场车库';
  setText('#raceNum',c.id);setText('#parent',c.brand);setText('#era',eras[c.era]);
  setText('#name',c.id==='41'?'DeepSeek V4.1':c.model);
  setText('#index',pad(c.index+1));
  document.documentElement.style.setProperty('--tint',tint[c.id]);
  $$('.choice').forEach(node=>toggle(node,node.dataset.no===c.id));
  centerSelected();
  const image=$('#loading img');
  image.src=c.img;image.hidden=false;
  stage.dataset.no=c.id;
}
header();
const gl=canvas.getContext('webgl2',{alpha:false,antialias:true,powerPreference:'low-power',depth:true,preserveDrawingBuffer:true});
if(!gl||typeof DecompressionStream==='undefined'){
  fatal('请用支持 WebGL 2 和解压缩的新版浏览器查看整车。');
  for(const b of $$('.choice'))b.onclick=()=>{current=info[b.dataset.no];header();};
  return;
}
function compile(stageName,vert,frag){
  let p=gl.createProgram();
  for(const [t,src]of [[gl.VERTEX_SHADER,vert],[gl.FRAGMENT_SHADER,frag]]){
    let s=gl.createShader(t);gl.shaderSource(s,src.trim());gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(stageName+' '+gl.getShaderInfoLog(s));
    gl.attachShader(p,s);gl.deleteShader(s);
  }
  gl.linkProgram(p);
  if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(stageName+' '+gl.getProgramInfoLog(p));
  const fields=Object.create(null);
  return {p,u:n=>fields[n]??(fields[n]=gl.getUniformLocation(p,n))};
}
let car,deck,shadow;
try{
  car=compile('paint',@@CAR@@);deck=compile('floor',@@FLOOR@@);shadow=compile('contacts',@@SHADOW@@);
}catch(e){console.error(e);fatal('车库着色器无法启动，请更新浏览器后重试。');return;}
canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();fatal('图形设备已断开，浏览器恢复后会重新打开车库。');});
canvas.addEventListener('webglcontextrestored',()=>location.reload());
gl.disable(gl.CULL_FACE);gl.disable(gl.BLEND);gl.depthFunc(gl.LEQUAL);gl.disable(gl.DITHER);
const atlas=makeTarget(),reflex=makeTarget(),probe=makeTarget();
function makeTarget(){return {w:0,h:0,texture:gl.createTexture(),depth:gl.createRenderbuffer(),fb:gl.createFramebuffer()};}
function target(b,w,h,fill=true){
  if(!b){gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,canvas.width,canvas.height);return;}
  gl.bindFramebuffer(gl.FRAMEBUFFER,b.fb);
  gl.viewport(0,0,w,h);
  if(b.w!==w||b.h!==h){
    gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,b.texture);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,fill?gl.LINEAR_MIPMAP_LINEAR:gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    gl.bindRenderbuffer(gl.RENDERBUFFER,b.depth);
    gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT24,w,h);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,b.texture,0);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,b.depth);
    gl.bindTexture(gl.TEXTURE_2D,null);gl.bindRenderbuffer(gl.RENDERBUFFER,null);
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('Incomplete render surface');
    b.w=w;b.h=h;
  }
  gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
}
function bind(b,tex,gen=false){
  gl.activeTexture(gl.TEXTURE0+tex);
  gl.bindTexture(gl.TEXTURE_2D,b.texture);
  if(gen)gl.generateMipmap(gl.TEXTURE_2D);
}
let model=null,vao=null,vtx=null,ind=null;
let lift=0,latch=0,shadeLift=-2,night=0,shade=0;
let shot=null,tween=null,turn=false,token=0,last=0,ref=null;
let photo=false,serial=0,active=false;
const widthHint=()=>Math.min(4096,Math.max(360,Math.round(stage.clientWidth*Math.min(devicePixelRatio||1,2))));
const invalidate=()=>{if(!token&&active&&!document.hidden)token=requestAnimationFrame(tick);};
const fixRatio=()=>{
  if(photo)return;
  const w=widthHint(),h=Math.max(180,Math.round(w*stage.clientHeight/Math.max(1,stage.clientWidth)));
  if(w!==canvas.width||h!==canvas.height){canvas.width=w;canvas.height=h;}
  invalidate();
};
function upload(meta,data){
  if(data.length!==meta.offset+meta.triangles*12||meta.totalVertices*24!==meta.offset)throw Error('Missing geometry');
  if(vao){gl.deleteVertexArray(vao);gl.deleteBuffer(vtx);gl.deleteBuffer(ind);}
  vao=gl.createVertexArray();gl.bindVertexArray(vao);
  vtx=gl.createBuffer();ind=gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER,vtx);gl.bufferData(gl.ARRAY_BUFFER,data.subarray(0,meta.offset),gl.STATIC_DRAW);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ind);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,data.subarray(meta.offset),gl.STATIC_DRAW);
  for(const [i,n,t,norm,start]of [[0,3,gl.FLOAT,false,0],[1,3,gl.SHORT,true,12],[2,4,gl.UNSIGNED_BYTE,false,18]]){
    gl.vertexAttribPointer(i,n,t,norm,24,start);gl.enableVertexAttribArray(i);
  }
  gl.bindVertexArray(null);
  gl.useProgram(car.p);
  gl.uniform1i(car.u('vintage'),current.era==='vintage'?1:0);
  gl.uniform4fv(car.u('palette[0]'),new Float32Array(meta.materials.flatMap(m=>m.props)));
  meta.parts=Object.fromEntries(meta.actors.map(a=>[a.code,a]));
  meta.wheel=meta.parts['LF-wheel'];meta.center=meta.wheel.origin;
  meta.length=meta.parts.body.maxs[1]-meta.parts.body.mins[1];
  meta.floor=(meta.parts.body.maxs[1]+meta.parts.body.mins[1])*.5;
  meta.hue=color(tint[current.id]);
  // Support points of the whole car keep the nose and endplates inside the
  // composition even at a 35 mm focal length and a very wide viewport.
  const points=[];
  const view=new DataView(data.buffer,data.byteOffset,meta.offset);
  let start=0;
  for(const g of meta.actors){
    const stride=g.code==='body'?31:19;
    for(let i=0;i<g.vertices;i+=stride){
      const base=(start+i)*24;
      points.push(g.origin.map((o,j)=>o+view.getFloat32(base+j*4,true)));
    }
    start+=g.vertices;
  }
  meta.samples3D=points;
  return meta;
}
function wheelPose(actor){
  let [x,y,z]=actor.origin,spin=0;
  if(actor.code==='LF-wheel'&&lift){
    // Pull straight off the axle before rolling clear. Travel and angular
    // rotation agree at the tyre's contact patch, including on the old car.
    const roll=ease((lift-.48)/.52)*2.12;
    x-=.65*ease(lift/.48);
    y+=roll;spin=-roll/(actor.origin[2]+.0005);
  }
  return [x,y,z,spin];
}
function parts(pass){
  gl.bindVertexArray(vao);
  for(const actor of model.actors){
    let [x,y,z,spin]=wheelPose(actor);
    const side=actor.code.startsWith('LF-');
    gl.uniform4f(pass.u('pose'),x,y,z,spin);
    if(pass===car)gl.uniform1f(pass.u('lift'),side?ease(lift*3):0);
    gl.drawElements(gl.TRIANGLES,actor.count,gl.UNSIGNED_INT,actor.first*4);
  }
  gl.bindVertexArray(null);
}
function shared(pass,v){
  gl.useProgram(pass.p);
  for(let key of ['eye','rightv','axis','up'])gl.uniform3fv(pass.u(key),v[key]);
  gl.uniform2fv(pass.u('plane'),v.plane);gl.uniform2fv(pass.u('offset'),v.offset);
  gl.uniform3fv(pass.u('accent'),model.hue);
  gl.uniform1f(pass.u('night'),night);
}
function draw(){
  if(!active)return;
  const v=makeView();
  ref=v;
  gl.enable(gl.DEPTH_TEST);
  if(shadeLift!==lift){
    target(atlas,1024,1024);
    gl.useProgram(shadow.p);parts(shadow);shadeLift=lift;
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    bind(atlas,0,true);
  }
  const w=canvas.width,h=canvas.height,k=photo ? .80 : .49;
  target(reflex,Math.ceil(w*k),Math.ceil(h*k));
  shared(car,v);gl.uniform1f(car.u('nearZ'),v.nearZ);
  gl.uniform1i(car.u('mirror'),1);gl.uniform1i(car.u('probe'),0);
  if(v.eye[2]>0)parts(car);
  target(null);
  gl.clearColor(.02,.035,.05,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  bind(atlas,0);bind(reflex,1,true);
  shared(deck,v);gl.uniform1i(deck.u('contacts'),0);gl.uniform1i(deck.u('reflection'),1);
  gl.disable(gl.DEPTH_TEST);gl.drawArrays(gl.TRIANGLES,0,3);
  gl.enable(gl.DEPTH_TEST);
  gl.useProgram(car.p);
  gl.uniform1i(car.u('mirror'),0);
  parts(car);
}

// The camera slides on a physical dolly. Lens changes preserve the scale at
// the focal plane. Automatic full views keep both endplates inside the frame.
const axisAt=(yaw,pitch)=>{
  const c=Math.cos(yaw*rad),s=Math.sin(yaw*rad),cp=Math.cos(pitch*rad),sp=Math.sin(pitch*rad);
  return {rightv:[-c,-s,0],up:[s*sp,-c*sp,cp],axis:[-s*cp,c*cp,sp]};
};
function preset(n,mm=58){
  const [x,y,z]=model.center;
  const old=current.era==='vintage',wide=current.era==='classic';
  const h=old?.415:wide?.47:.48;
  const mid=model.floor;
  const l=model.length;
  const deckZ=.72;
  const rear=model.parts.body.mins[1];
  // x, y, z, azimuth, elevation, focus width, focus height, framing weight.
  const rows=[
    [0,mid,h,old?60:56,old?14:12.3,l*1.22,2.3,1],
    [0,mid,h,90,4.1,l*1.22,2.2,1],
    [x*.56,y+.16,z*.99,old?30:28,old?18:13.5,old?1.57:1.71,old?.86:1.,0],
    [x-.108,y-.019,z,old?78:73,old?9:8,old?.688:.845,old?.442:.519,0],
    [0,old?-.392:wide?.157:.22,old?.596:wide?.567:deckZ,old?111:136,old?42:wide?55:47,
     old?2.46:wide?1.32:1.7,old?1.21:wide?.92:1.12,0],
    [0,rear+.33,old?.47:wide?.47:.52,old?202:199,old?15:9,old?1.93:1.81,old?.96:1.07,0],
    [0,mid,h,90,89.95,1.2*l,2.84,1]
  ];
  const a=rows[n];
  if(n===3&&latch===0){a[5]=old?1.06:1.26;a[6]=old?.72:.865;}
  return {center:a.slice(0,3),yaw:a[3],pitch:a[4],width:a[5],height:a[6],fit:a[7],mm,zoom:1,slide:[0,0]};
}
function makeView(){
  const a=canvas.width/canvas.height;
  const s=shot;
  const basis=axisAt(s.yaw,s.pitch),{rightv,up,axis}=basis;
  const tanX=18/s.mm,tanY=tanX/a;
  const plane=[1/tanX,1/tanY];
  const narrow=stage.clientWidth<560;
  const shallow=stage.clientHeight<320;
  const hpad=narrow?.90:.84,vpad=shallow?.525:narrow?.57:.681;
  const nominal=Math.max(s.width*(narrow?.936:1),s.height*a)/(2*tanX);
  let distance=nominal,bx=0,by=narrow?-.047:-.033;
  // The sampled hull is evaluated in camera space. Support distances are
  // unique to the camera bearing, including the yaw of a full orbit.
  if(s.fit>.00001){
    let radius=0;
    const q=s.center;
    for(const p of model.samples3D){
      const x=p[0]-q[0],y=p[1]-q[1],z=p[2]-q[2];
      const l=axis[0]*x+axis[1]*y+axis[2]*z;
      const u=Math.abs(rightv[0]*x+rightv[1]*y);
      const v=Math.abs(up[0]*x+up[1]*y+up[2]*z);
      radius=Math.max(radius,l+Math.max(u/(tanX*hpad),v/(tanY*vpad)));
    }
    distance=mix(nominal,Math.max(radius,nominal*.786),s.fit);
    let left=5,right=-5,top=-5,bot=5;
    for(const p of model.samples3D){
      const x=p[0]-q[0],y=p[1]-q[1],z=p[2]-q[2];
      const range=distance-axis[0]*x-axis[1]*y-axis[2]*z;
      if(range<=.001)continue;
      const u=(rightv[0]*x+rightv[1]*y)/(tanX*range);
      const v=(up[0]*x+up[1]*y+up[2]*z)/(tanY*range);
      left=Math.min(u,left);right=Math.max(u,right);top=Math.max(v,top);bot=Math.min(v,bot);
    }
    bx-=s.fit*clamp(.5*(right+left),-.24,.24);
    by-=s.fit*clamp(.5*(top+bot),-.35,.35);
  }
  const halfX=distance*tanX;
  let center=plus(plus(s.center,rightv,s.slide[0]*halfX),up,s.slide[1]*halfX);
  const eye=plus(center,axis,distance);
  let nearZ=clamp(distance*.005,.008,.205);
  return {...basis,eye,center,plane:plane.map(x=>x*s.zoom),offset:[bx,by],nearZ,distance,halfX};
}
function stopMotion(){
  turn=false;toggle($('#rotating'),false);
}
function transition(dest,time=665){
  const q=shot;
  tween=null;
  if(!q||!time||reduce.matches){shot=dest;lift=latch;}
  else tween={q,dest,diff:mod(dest.yaw-q.yaw+180)-180,t:0,time,start:lift,unload:latch};
  invalidate();legend();
}
function legend(){
  const s=current.era==='vintage',c=current.era==='classic';
  const text=[
    s?'低矮的车鼻后方，八个进气喇叭口成对排开。':c?'前后宽胎配上短轴距底盘，车尾升起独立尾翼。':'绕车查看涂装和悬挂，双击零件可直接拉近。',
    s?'从侧面能看到外露的排气管和直立的进气喇叭口。':'从前翼沿底板看到扩散器，留意前后轮的宽度差。',
    s?'窄胎内侧是外露的悬挂连杆和转向机构。':'上、下叉臂之间能看到转向拉杆，接头处有金属套环。',
    latch?(s?'左前轮已移开，观察制动盘边缘的对置卡钳。':'左前轮已移开。卡钳固定在轮架上，制动盘跟着轮轴转。'):'制动器藏在轮辐后方。再按一次按钮，移开左前轮。',
    s?'沿防滚架向后看，八个进气口各有一层金属滤网。':c?'低头看舱底的计算模块、接线和状态灯。':'驾驶舱里没有车手，前方的小仪表保留了一排状态灯。',
    s?'从发动机后方能看到分列车身两侧的排气管。':c?'后轮之间是排气口和尾翼支架。':'看看排气管的热变色、中央雨灯和尾翼调节机构。',
    s?'从正上方看，前轮较窄，发动机和排气管向外展开。':'从车顶看前翼、收窄的侧箱与尾翼如何排布。'
  ];
  setText('#detail',text[slot]);
  setText('#readout',['整车','侧面','前悬挂','左前制动器','座舱','车尾','俯视'][slot]);
  setText('#hub span',latch?'装回前轮':'移开前轮');
  stage.toggleAttribute('data-macro',slot===3);
  $('#hub').hidden=slot!==3;
  $$('.marks button').forEach((b,i)=>toggle(b,i===slot));
  $$('.lens button').forEach(b=>toggle(b,+b.dataset.mm===(tween?.dest||shot).mm));
  stage.dataset.slot=String(slot);
  stage.setAttribute('aria-label',current.model+'　'+text[slot]);
}
function recordHash(){
  try{history.replaceState(null,'','#'+current.id+(slot?'/'+(slot+1):''));}catch{}
}
function gotoView(n,animate=true,reset=false){
  if(!active)return;
  stopMotion();
  slot=n;latch=n===3?1:0;
  delete stage.dataset.focus;
  const mm=reset?58:(tween?.dest||shot)?.mm||58;
  const dest=preset(n,mm);
  transition(dest,animate?((latch!==lift)?1180:696):0);
  recordHash();
}
function wheel(){
  if(!active||slot!==3)return;
  stopMotion();
  latch=1-latch;
  transition(preset(3,(tween?.dest||shot).mm),1040);
}
function cancelTween(){
  if(tween){tween=null;legend();}
  stopMotion();invalidate();
}
function magnify(f){
  if(!active)return;
  cancelTween();
  shot.zoom=clamp(shot.zoom*f,.52,6.5);invalidate();
}
function spin(){
  if(!active)return;
  if(turn){stopMotion();return;}
  cancelTween();
  if(!shot.fit){
    // Orbit a close-up from the outside. A full turn through an occupied
    // chassis would put the point of view inside a wheel or the sidepod.
    shot.baseYaw=shot.yaw;shot.shift=0;
  }
  turn=true;toggle($('#rotating'),true);invalidate();
}
function advanceLens(dt){
  if(tween){
    const {q,dest,diff,time,start,unload}=tween;
    const t=tween.t=clamp(tween.t+dt/time,0,1),r=ease(t);
    // Pulling the tyre clear precedes the final approach of the lens.
    // Reverse this order while rolling the same tyre back into place.
    const f=unload>start?ease((t-.17)/.83):unload<start?ease(t/.83):r;
    lift=mix(start,unload,clamp((t-(unload>start?0:.26))/.74,0,1));
    if(start===unload)lift=unload;
    const vals={};for(const k of ['pitch','width','height','fit','zoom','mm'])vals[k]=mix(q[k],dest[k],f);
    // A cross-car cut arcs above the bodywork before settling at the
    // new detail. A concentric dolly (wheel in/out) has no added lift.
    const span=Math.hypot(...sub(dest.center,q.center));
    const travel=4*f*(1-f)*(1-dest.fit)*(1-q.fit)*ease((span-.16)/.63);
    const liftAngle=travel*Math.min(26,(89.95-vals.pitch)*.66);
    vals.pitch+=liftAngle;
    vals.width+=travel*Math.max(.55,1.41*36/vals.mm);
    shot={...vals,center:lerp(q.center,dest.center,f),yaw:q.yaw+diff*f,slide:lerp(q.slide,dest.slide,f)};
    if(t===1){shot=dest;tween=null;lift=latch;}
  }else if(lift!==latch){
    // Manual input releases the dolly, but never skips an installation step.
    lift=lift<latch?Math.min(lift+dt/820,latch):Math.max(lift-dt/820,latch);
  }
}
function tick(ms){
  token=0;
  if(!active||photo||document.hidden){last=0;return;}
  const dt=last?clamp(ms-last,1,85):16.67;last=ms;
  advanceLens(dt);
  if(turn){
    if(shot.fit)shot.yaw=mod(shot.yaw+.0145*dt);
    else{shot.shift+=dt*.00066;shot.yaw=shot.baseYaw+28*Math.sin(shot.shift);}
  }
  night=shade>night?Math.min(night+dt*.0031,shade):Math.max(night-dt*.0031,shade);
  draw();
  setText('#yaw',Math.round(mod(shot.yaw))%360+'°');
  setText('#zoom',shot.zoom.toFixed(1)+' ×');
  stage.dataset.lift=lift.toFixed(3);
  stage.dataset.light=night.toFixed(2);
  stage.dataset.motion=tween?'transition':turn?'turntable':'still';
  if(tween||turn||night!==shade||lift!==latch)invalidate();else last=0;
}
function changeLens(b){
  if(!active)return;
  const dest=tween?.dest||shot;
  stopMotion();transition({...dest,mm:+b.dataset.mm},390);
}
function lights(){
  shade=1-shade;
  if(reduce.matches)night=shade;
  toggle($('#lights'),shade);
  toast(shade?'夜场灯':'摄影棚灯',980);
  invalidate();
}
function pick(x,y){
  if(!active||!ref)return;
  const b=canvas.getBoundingClientRect();
  const s=(x-b.left)/b.width,t=1-(y-b.top)/b.height;
  const v=ref;
  const u=(s*2-1-v.offset[0])/v.plane[0],w=(t*2-1-v.offset[1])/v.plane[1];
  // A narrow off-axis frustum resolves just the tapped pixel, without a
  // full-size readback or a second CPU copy of the triangle buffers.
  const k=2048;
  target(probe,1,1,false);shared(car,{...v,plane:[k,k],offset:[-u*k,-w*k]});
  gl.enable(gl.DEPTH_TEST);
  gl.uniform1f(car.u('nearZ'),v.nearZ);
  gl.uniform1i(car.u('mirror'),0);gl.uniform1i(car.u('probe'),1);
  parts(car);
  let hit=new Uint8Array(4);gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,hit);
  target(null);gl.uniform1i(car.u('probe'),0);
  if(!hit[3]){gotoView(slot);return;}
  const z=128*(hit[0]/255+hit[1]/65025+hit[2]/16581375);
  const point=plus(plus(plus(v.eye,v.axis,-z),v.rightv,u*z),v.up,w*z);
  const width=clamp(Math.min(z*1.02,v.halfX*.804/shot.zoom),.27,2.9);
  const dest={...shot,center:point,width,height:width*.59,fit:0,zoom:1,slide:[0,0]};
  stopMotion();transition(dest,540);stage.dataset.focus='point';
}
const held=new Map();
let anchor=null,doubleTap=null;
const pair=()=>{
  const [a,b]=[...held.values()];
  return {dist:Math.max(3,Math.hypot(a.x-b.x,a.y-b.y)),x:(a.x+b.x)/2,y:(a.y+b.y)/2};
};
function start(e){
  if(!active||e.button>2||held.size>=2)return;
  if(!e.isPrimary&&e.pointerType!=='touch')return;
  cancelTween();
  canvas.setPointerCapture(e.pointerId);
  held.set(e.pointerId,{x:e.clientX,y:e.clientY});
  anchor={...shot,x:e.clientX,y:e.clientY,shift:e.shiftKey||e.button!==0,moved:false};
  if(held.size===2)Object.assign(anchor,pair(),{moved:true});
}
function update(e){
  if(!held.has(e.pointerId)||!anchor||!active)return;
  held.set(e.pointerId,{x:e.clientX,y:e.clientY});
  const two=held.size===2;
  const point=two?pair():{x:e.clientX,y:e.clientY};
  const dx=point.x-anchor.x,dy=point.y-anchor.y;
  if(!anchor.moved&&Math.hypot(dx,dy)<3)return;
  anchor.moved=true;
  if(two)shot.zoom=clamp(anchor.zoom*point.dist/anchor.dist,.52,6.5);
  if(two||anchor.shift){
    const k=2/(canvas.clientWidth*anchor.zoom);
    shot.slide=[clamp(anchor.slide[0]-dx*k,-1.55,1.55),clamp(anchor.slide[1]+dy*k,-1.55,1.55)];
  }else{
    const factor=294/(clamp(canvas.clientWidth,368,1055)*Math.sqrt(Math.max(1,shot.zoom)));
    shot.yaw=mod(anchor.yaw+dx*factor);
    shot.pitch=clamp(anchor.pitch+dy*factor,slot===3?-24:.3,89.95);
  }
  invalidate();
}
function release(e){
  if(!held.has(e.pointerId))return;
  held.delete(e.pointerId);
  if(!active||!anchor){anchor=null;return;}
  if(held.size===1){anchor={...shot,...Array.from(held.values())[0],moved:true};return;}
  if(e.type==='pointerup'&&!anchor.moved&&e.pointerType==='touch'){
    const a=performance.now();
    if(doubleTap&&a-doubleTap.when<360&&Math.hypot(e.clientX-doubleTap.x,e.clientY-doubleTap.y)<32){
      pick(e.clientX,e.clientY);doubleTap=null;
    }else doubleTap={when:a,x:e.clientX,y:e.clientY};
  }
  anchor=null;
}
async function loadCar(c,requested=slot,explicit=false){
  if(!c?.ready)return;
  const seq=++serial;
  if(c===current&&model&&active){gotoView(requested);return;}
  const id=c.id,saved=shot?.mm||58;
  const old=shot;
  // The wheel study remains selected when comparing different generations.
  const restore=slot===requested&&slot===3&&active&&!explicit;
  const restoreLift=latch;
  active=false;stopMotion();tween=null;anchor=null;held.clear();
  document.body.dataset.state='loading';
  current=c;slot=requested;header();
  $('#loading').hidden=false;$('#loading').classList.remove('error');
  setText('#loading span',id+' 号　'+c.model);
  try{
    const b64=$('#car-'+id).textContent;
    const packed=typeof Uint8Array.fromBase64==='function'?Uint8Array.fromBase64(b64):Uint8Array.from(atob(b64),ch=>ch.charCodeAt(0));
    const stream=new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'));
    const raw=new Uint8Array(await new Response(stream).arrayBuffer());
    if(seq!==serial)return;
    const size=new DataView(raw.buffer).getUint32(0,true);
    const meta=JSON.parse(new TextDecoder().decode(raw.subarray(4,4+size)));
    model=upload(meta,raw.subarray(4+size));
    shadeLift=-2;latch=requested===3?(restore?restoreLift:1):0;
    lift=latch;
    active=true;shot=preset(requested,saved);
    if(old&&old.fit===1&&shot.fit===1&&!explicit){
      shot.pitch=old.pitch;shot.yaw=old.yaw;shot.zoom=old.zoom;
    }
    fixRatio();legend();draw();invalidate();
    const err=gl.getError();if(err!==gl.NO_ERROR)throw Error('GL '+err);
    $('#loading').hidden=true;document.body.dataset.state='ready';
    stage.dataset.triangles=String(model.triangles);
    recordHash();
  }catch(e){
    if(seq!==serial)return;
    console.error(e);active=false;
    fatal('读取赛车失败，请重新打开完整的车库文件。');
  }
}
function neighbor(step){
  if(!grid.some(v=>v.ready))return;
  let n=current.index;
  do{n=(n+step+grid.length)%grid.length;}while(!grid[n].ready);
  loadCar(info[grid[n].id]);
}
async function full(){
  if(document.fullscreenElement){await document.exitFullscreen();return;}
  if(document.body.classList.contains('full')){document.body.classList.remove('full');return;}
  try{await document.documentElement.requestFullscreen();}catch{document.body.classList.add('full');}
}
function expose(){
  if(!active||photo)return;
  photo=true;
  const ratio=stage.clientWidth/Math.max(1,stage.clientHeight);
  const max=Math.min(3840,gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),Math.floor(Math.sqrt(10800000*Math.max(ratio,1/ratio))));
  const w=Math.round(max*Math.min(1,ratio)),h=Math.round(max/Math.max(1,ratio));
  const num=current.id,s=slot;
  $('#save').disabled=true;
  try{
    canvas.width=w;canvas.height=h;draw();
    if(gl.getError()||gl.drawingBufferWidth!==w||gl.drawingBufferHeight!==h)throw Error('Render surface could not be created');
    canvas.toBlob(file=>{
      $('#save').disabled=false;
      if(!file){toast('照片未生成，请重试。');return;}
      const a=document.createElement('a');a.download='NGP-'+num+'-'+(s+1)+'-'+(shade?'Night':'Studio')+'-'+Date.now()+'.png';
      a.href=URL.createObjectURL(file);a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),30000);
      toast('已拍摄　'+w+' × '+h,2000);
    },'image/png');
  }catch(e){console.error(e);$('#save').disabled=false;toast('请缩小浏览器窗口再试。');}
  finally{photo=false;fixRatio();draw();}
}
function clean(t){
  document.body.classList.toggle('clean',t);
  if(t)toast('按 H 或 Esc 返回',1300);
}
const cmds={home:()=>gotoView(0,true,true),rotating:spin,lights,save:expose,full,next:()=>neighbor(1),previous:()=>neighbor(-1),minus:()=>magnify(1/1.22),plus:()=>magnify(1.22),hub:wheel};
for(const [id,fn]of Object.entries(cmds))$('#'+id).onclick=fn;
for(const b of $$('[data-slot]'))b.onclick=()=>gotoView(+b.dataset.slot);
for(const b of $$('[data-mm]'))b.onclick=()=>changeLens(b);
canvas.addEventListener('pointerdown',start);
canvas.addEventListener('pointermove',update);
for(const e of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(e,release);
canvas.addEventListener('dblclick',e=>{if(!e.sourceCapabilities?.firesTouchEvents)pick(e.clientX,e.clientY);});
canvas.addEventListener('contextmenu',e=>e.preventDefault());
canvas.addEventListener('wheel',e=>{
  if(!active)return;
  e.preventDefault();magnify(Math.exp(-clamp(e.deltaY*(e.deltaMode?16:1),-255,255)*.00167));
},{passive:false});
rail.addEventListener('wheel',e=>{
  if(Math.abs(e.deltaY)>Math.abs(e.deltaX)&&rail.scrollWidth>rail.clientWidth){
    const limit=rail.scrollWidth-rail.clientWidth;
    if((rail.scrollLeft<=2&&e.deltaY<0)||(rail.scrollLeft>=limit-2&&e.deltaY>0))return;
    e.preventDefault();rail.scrollLeft+=e.deltaY;
  }
},{passive:false});
const coarse=matchMedia('(any-pointer:coarse)');
function inputNote(){
  $('#note').innerHTML=coarse.matches?'<b>拖动</b> 旋转　双指缩放和平移　双击看细节':'<b>拖动</b> 旋转　滚轮缩放　双击细看　右键平移';
}
coarse.addEventListener('change',inputNote);inputNote();
window.addEventListener('keydown',e=>{
  if(e.altKey||e.metaKey||e.ctrlKey||e.isComposing)return;
  const k=e.key.toLowerCase();
  if(e.repeat&&!k.startsWith('arrow'))return;
  if(k==='a'||k==='[')neighbor(-1);
  else if(k==='d'||k===']')neighbor(1);
  else if(k==='home'||k==='0')cmds.home();
  else if(k==='escape'){
    if(document.body.classList.contains('clean'))clean(false);
    else if(document.body.classList.contains('full'))full();
    else cmds.home();
  }
  else if(k==='p')expose();
  else if(k==='h')clean(!document.body.classList.contains('clean'));
  else if(k==='f')full();
  else if(k==='r')spin();
  else if(k==='l')lights();
  else if(k==='w')wheel();
  else if(k==='-'||k==='_')cmds.minus();
  else if(k==='+'||k==='=')cmds.plus();
  else if(/^[1-7]$/.test(k))gotoView(Number(k)-1);
  else if(k.startsWith('arrow')&&active){
    cancelTween();
    if(k==='arrowleft'||k==='arrowright')shot.yaw=mod(shot.yaw+(k==='arrowleft'?-8:8));
    else shot.pitch=clamp(shot.pitch+(k==='arrowup'?6:-6),.3,89.95);
    invalidate();
  }else return;
  e.preventDefault();
});
document.addEventListener('visibilitychange',()=>{
  if(document.hidden){cancelAnimationFrame(token);token=last=0;}
  else invalidate();
});
document.addEventListener('fullscreenchange',()=>document.body.classList.toggle('full',!!document.fullscreenElement));
window.addEventListener('hashchange',()=>{
  const hit=hashid();const c=info[pad(+(hit?.[1]||'63'))];
  if(c)loadCar(c,Number(hit?.[2]||1)-1,true);
});
new ResizeObserver(fixRatio).observe(stage);
new ResizeObserver(centerSelected).observe(rail);
fixRatio();
if(!current.ready&&grid.some(c=>c.ready))current=info[grid.find(c=>c.ready).id];
if(current.ready)loadCar(current,slot,true);
else fatal('文件中缺少车身数据。');
})();
