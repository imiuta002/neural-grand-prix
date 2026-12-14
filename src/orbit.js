const $=q=>document.querySelector(q), $$=q=>[...document.querySelectorAll(q)];
const canvas=$('#model'), wrapped=window.self!==window.top;
const say=(sel,s)=>{const c=$(sel);if(c.textContent!==s)c.textContent=s};
const press=(node,on)=>node.setAttribute('aria-pressed',String(!!on));
const limit=(n,a,b)=>Math.min(b,Math.max(a,n));
const pi=Math.PI, deg=pi/180, sin=Math.sin, cos=Math.cos;
const frames=dataset.poses, units=dataset.actors;
const quiet=matchMedia('(prefers-reduced-motion: reduce)').matches;
const small=matchMedia('(max-width: 770px)');
const parts=[
  ['左前轮组','左前轮','合拢轮组，观察红色卡钳如何藏进金色轮辐后方。'],
  ['轮胎与轮圈','十辐轮圈','转到背面，可以看到内侧凹槽和轮毂安装面。'],
  ['中央锁母','十二角锁母','外侧留有十二角套筒接口，红色锁环位于背面。'],
  ['通风制动盘','碳盘 · 329 毫米','从侧面看，两道摩擦环之间留有冷却风道。'],
  ['六活塞卡钳','对置六活塞','两侧各有三个活塞。旋转模型可看清夹住制动盘的开口。'],
  ['轮架与风道','轮架','轴承座承托轮轴，侧面的进气口把气流引向制动器。'],
  ['制动演示','盘转，钳不转','按下制动，观察盘面减速、发热和冷却。']
];
const screen=canvas.parentElement;
if(wrapped){
  document.documentElement.classList.add('embed');$('#exit').hidden=false;
  $('#exit').onclick=()=>parent.postMessage('ngp-return','*');
}
function lost(){
  $('#loading').hidden=true;$('#unavailable').hidden=false;
  for(const b of $$('button:not(#exit),input'))b.disabled=true;
  document.body.dataset.state='unavailable';
}
canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost()});
canvas.addEventListener('webglcontextrestored',()=>location.reload());
const gl=canvas.getContext('webgl2',{alpha:false,antialias:true,powerPreference:'low-power',depth:true,preserveDrawingBuffer:true});
if(!gl){lost();return;}
function program(name,vs,fs){
  const o=gl.createProgram();
  for(const [kind,code]of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
    const s=gl.createShader(kind);
    gl.shaderSource(s,code.trim());
    gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(name+' '+gl.getShaderInfoLog(s));
    gl.attachShader(o,s);
    gl.deleteShader(s);
  }
  gl.linkProgram(o);
  if(!gl.getProgramParameter(o,gl.LINK_STATUS))throw Error(name+' '+gl.getProgramInfoLog(o));
  const fields={};
  return {o,u:k=>fields[k]||(fields[k]=gl.getUniformLocation(o,k))};
}
try{
const w=program('wheel',@@WHEEL@@),ground=program('stage',@@FLOOR@@);
const floats=new Float32Array(dataset.materials.flatMap(v=>v.props));
gl.useProgram(w.o);gl.uniform4fv(w.u('palette[0]'),floats);
const vao=gl.createVertexArray();gl.bindVertexArray(vao);
const bytes=Uint8Array.from(atob(geometry),c=>c.charCodeAt(0));
if(bytes.length!==dataset.offset+dataset.triangles*12)throw Error('Missing wheel data');
function array(target,buffer){
  const id=gl.createBuffer();gl.bindBuffer(target,id);gl.bufferData(target,buffer,gl.STATIC_DRAW);
}
array(gl.ARRAY_BUFFER,bytes.subarray(0,dataset.offset));
array(gl.ELEMENT_ARRAY_BUFFER,bytes.subarray(dataset.offset));
for(const [i,size,type,unit,start] of [[0,3,gl.SHORT,false,0],[1,3,gl.SHORT,true,6],[2,4,gl.UNSIGNED_BYTE,false,12]]){
  gl.vertexAttribPointer(i,size,type,unit,16,start);
  gl.enableVertexAttribArray(i);
}
gl.bindVertexArray(null);
gl.clearColor(0,0,0,1);
gl.disable(gl.CULL_FACE);gl.disable(gl.BLEND);gl.depthFunc(gl.LEQUAL);
const actorCenters=units.map(m=>m.mins.map((s,j)=>(s+m.maxs[j])*.5));
const defaultAngle=[52,23,35,34,28,207,29];
const defaultPitch=[13,8,12,7,14,12,6];
const width=[2.08,.986,.154,.474,.336,.402,.523];
let mode=0, value=1, yaw=defaultAngle[0], pitch=defaultPitch[0], zoom=1;
let rotate=false, lastTime=0, scheduled=0, transit=null, turn=null, ratio=1;
let heat=0, speed=0, state='ready', duration=0, phase=0, elapsed=0;
const pointers=new Map();
let drag=null;
function ask(){
  if(!scheduled&&!document.hidden)scheduled=requestAnimationFrame(frame);
}
function makeView(){
  const angle=yaw*deg, tilt=pitch*deg;
  const axial=[-cos(angle)*cos(tilt),-sin(angle)*cos(tilt),sin(tilt)];
  const horizon=[sin(angle),-cos(angle),0];
  const vertical=[cos(angle)*sin(tilt),sin(angle)*sin(tilt),cos(tilt)];
  const frame=mode===0?27+value*127:0;
  const A=frames[Math.floor(frame)],B=frames[Math.ceil(frame)];
  const poses=A.map((q,i)=>q.map((a,j)=>a+(B[i][j]-a)*(frame%1)));
  if(mode===6)poses[2][3]+=phase;
  const active=i=>mode===0||i===mode-1||(mode===6&&i>=2);
  const distance=-poses[0][0]/.757;
  let center=[0,0,.004],vspan=width[mode],level=-.3612;
  if(mode===0){
     const stroke=-poses[1][0];
     const open=limit(-poses[3][1]/.332,0.,1.);
     const offset=Math.abs(sin(angle));
     center=[-stroke*.50+.027*distance,-.042*distance-.085*open,.005];
     if(ratio<1.25)center[2]+=.035;
     const extent=.751+offset*(stroke*.92+.155*open);
     vspan=Math.max(1.02,(extent+.28)/ratio);
     vspan*=1.+.083*distance+.1*Math.pow(Math.abs(sin(tilt)),2)*distance;
     if(ratio<1.31)vspan*=1.-.122*distance;
  }else{
     if(mode===6)center=[-.016,-.014,.008];
     else {
       const p=actorCenters[mode-1];center=[...p];
       if(mode===3)center[0]=-.018;
       if(mode===4)center=[-.012,-.127,.044];
     }
     vspan*=Math.max(1.,1.03/ratio);
     level=units[mode===6?2:mode-1].mins[2]-.001;
  }
  const ky=4.6, kx=ky/ratio;
  const r0=ky*vspan*.5/zoom;
  const min=mode===0?.43:mode===1?.21:mode===2?.021:.117;
  const r=Math.max(r0,min);
  const eye=axial.map((x,i)=>center[i]+x*r);
  const spot=[];
  const scales=[.33,.05,.168,.112,.12];
  for(let i=0;i<5;i++){
    const o=poses[i],p=actorCenters[i];
    const strength=mode===0?(i===0?1:i===2?.215:i===4?.185:.11):mode===6?(i===2?.9:.18):.97;
    spot.push(o[0]+p[0],o[1]+p[1],active(i)?strength:0.,scales[i]);
  }
  return {rightv:horizon,axis:axial,up:vertical,eye,plane:[kx,ky],poses,active,anchors:new Float32Array(spot),
    level,foot:Math.max(0,axial[2]),contact:mode===0?1.-limit(distance*3.45,0.,1.):mode===6?.6:0.};
}
function common(pass,view){
  gl.useProgram(pass.o);
  for(const key of ['eye','rightv','axis','up'])gl.uniform3fv(pass.u(key),view[key]);
  gl.uniform2fv(pass.u('plane'),view.plane);
}
function draw(pick=false){
  const view=makeView();
  gl.viewport(0,0,canvas.width,canvas.height);
  gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  if(!pick){
    gl.disable(gl.DEPTH_TEST);gl.bindVertexArray(null);
    common(ground,view);
    gl.uniform1f(ground.u('level'),view.level);gl.uniform1f(ground.u('foot'),view.foot);
    gl.uniform4fv(ground.u('anchors[0]'),view.anchors);
    gl.drawArrays(gl.TRIANGLES,0,3);
  }
  gl.enable(gl.DEPTH_TEST);gl.bindVertexArray(vao);
  common(w,view);gl.uniform1f(w.u('contact'),view.contact);
  gl.uniform1f(w.u('hot'),mode===6?heat:0);
  gl.uniform1f(w.u('spin'),mode===6?speed/9:0);
  for(let i=0;i<units.length;i++){
    if(!view.active(i))continue;
    const a=units[i];
    gl.uniform4fv(w.u('pose'),view.poses[i]);
    gl.uniform1i(w.u('probe'),pick?i+1:0);
    gl.drawElements(gl.TRIANGLES,a.count,gl.UNSIGNED_INT,a.first*4);
  }
}
function refresh(){
  const box=canvas.getBoundingClientRect();
  if(box.width<1||box.height<1)return;
  ratio=box.width/box.height;
  const pixel=Math.min(2.,window.devicePixelRatio||1.,2220/box.width,1360/box.height);
  const w=Math.round(box.width*pixel),h=Math.round(box.height*pixel);
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
  ask();
}
function auto(b){
  rotate=!!b;
  press($('#autorotate'),rotate);
  say('#autoText',b?'停止旋转':'自动旋转');
  if(rotate){turn=null;ask();}
}
function transform(pos,home=false){
  auto(false);
  const endYaw=pos===0?0:pos===2?180:defaultAngle[mode];
  const endPitch=pos===1?defaultPitch[mode]:0;
  const diff=(((endYaw-yaw+540)%360)+360)%360-180;
  if(quiet||home){
    turn=null;yaw=endYaw;pitch=endPitch;zoom=1;
  }else turn={yaw,pitch,diff,endPitch,zoom,t:0};
  for(const node of $$('[data-bearing]'))press(node,Number(node.dataset.bearing)===pos);
  ask();
}
function clearPose(){turn=null;auto(false);for(const node of $$('[data-bearing]'))press(node,false);}
function setAction(){
  const single=mode!==0&&mode!==6;
  $('#sequence').hidden=mode!==0;
  $('#braking').hidden=mode!==6;
  $('#single').hidden=!single;
  $('#resetPart').hidden=!single;
  for(const node of $$('.pick'))press(node,Number(node.dataset.i)===mode);
  const [heading,prop,body]=parts[mode];
  say('#part',heading);say('#property',single?'':prop);
  $('#desc strong').hidden=single;$('#desc i').hidden=single;
  say('#spec',single?prop:'');say('#what',body);
  say('#memo',mode===6?'制动与温升为动态演示，不代表实测性能。':small.matches?'拖动旋转，双指缩放。点部件单独查看。':'05 号　·　左前轮　·　部件间距为展示效果做了调整');
  say('#tip',mode===0?'拖动旋转　·　滚轮缩放　·　点选部件':'拖动旋转　·　滚轮缩放');
}
function choose(i){
  mode=i;
  transit=null;
  state='ready';duration=0;phase=0;heat=0;speed=mode===6?8.75:0;
  if(mode===6)resetBrake();
  setAction();transform(1,true);
  screen.dataset.group=String(i);
  ask();
}
function resetBrake(){
  state='ready';speed=8.75;duration=0;heat=0;
  say('#hit','制动');$('#stop').disabled=false;$('#stop').classList.remove('done');
}
function brake(){
  if(state==='ready'){
    state='braking';duration=0;
    say('#hit','制动中');$('#stop').disabled=true;
  }else if(state==='rest'){
    state='driving';duration=0;
    say('#hit','加速中');$('#stop').disabled=true;
  }
  ask();
}
function dyno(dt){
  const begin=speed;
  duration+=dt;
  if(state==='braking'){
    const u=limit(duration/1.5,0,1);
    speed=8.75*(1.-u)*(1.-u*.37);
    heat=limit(Math.max(heat,Math.pow(1.-Math.pow(speed/8.75,2),.84)),0,1);
    if(u>=1.){
      state='rest';duration=0;speed=0;
      say('#hit','再加速');$('#stop').disabled=false;$('#stop').classList.add('done');
    }
  }else if(state==='driving'){
    const v=limit(duration/1.15,0,1);
    speed=8.75*v*v*(3.-2.*v);
    if(v>=1.){
      state='ready';duration=0;$('#stop').disabled=false;
      say('#hit','制动');$('#stop').classList.remove('done');
    }
  }
  if(state!=='braking'&&(state!=='rest'||duration>.33)){
    heat*=Math.exp(-(speed>0?.87:.48)*dt);
    if(heat<.009)heat=0;
  }
  phase=(phase-(begin+speed)*.5*dt)%(2*pi);
  $('.heat').style.setProperty('--value',(100*heat).toFixed(2)+'%');
  say('#temp',heat>.72?'高温':heat>.235?'温热':'冷态');
  screen.dataset.dyno=state;
  screen.dataset.rpm=speed.toFixed(3);
  screen.dataset.heat=heat.toFixed(3);
}
function action(){
  if(mode===6){brake();return;}
  if(mode!==0){auto(!rotate);return;}
  const end=transit?1-transit.to:value>.5?0:1;
  transit={from:value,to:end,dt:0,length:Math.max(.32,Math.abs(end-value)*2.62)};
  ask();
}
function frame(now){
  scheduled=0;
  const dt=lastTime?limit((now-lastTime)*.001,0,.095):0;
  lastTime=now;elapsed+=dt;
  if(turn){
    turn.t=limit(turn.t+dt/.53,0,1);const t=turn.t*turn.t*(3-2*turn.t);
    yaw=turn.yaw+t*turn.diff;
    pitch=turn.pitch*(1.-t)+t*turn.endPitch;
    zoom=turn.zoom*(1.-t)+t;
    if(turn.t>=1)turn=null;
  }
  if(transit){
    transit.dt+=dt;const u=limit(transit.dt/transit.length,0,1);
    value=transit.from+(transit.to-transit.from)*u;
    if(u>=1.)transit=null;
  }
  if(rotate)yaw=(yaw+dt*19.5)%360;
  if(mode===6)dyno(dt);
  if(mode===0){
    $('#bar').style.setProperty('--value',(100*value).toFixed(2)+'%');
    $('#explode').value=String(Math.round(1000*value));
    const readable=Math.round(value*100)+'%';
    $('#explode').setAttribute('aria-valuetext','分解进度 '+readable);
    say('#percentage',readable);
    const open=transit?transit.to===0:value<=.5;
    say('#move',open?'展开轮组':'合拢轮组');
    if(value<=.01)say('#what','金色轮辐与制动盘装在同一根轴上。');
    else if(value>=.99)say('#what',parts[0][2]);
    else say('#what','锁母与轮圈沿轴线移动，红色卡钳沿盘面向外分离。');
  }
  say('#angle',String((Math.round(yaw)%360+360)%360)+'°');
  say('#scale',zoom.toFixed(1)+' ×');
  draw();
  if(rotate||turn||transit||(mode===6&&(speed>.0001||heat>.0001||state==='driving')))ask();
  else lastTime=0;
}
function pick(x,y){
  if(mode!==0)return;
  const b=canvas.getBoundingClientRect();
  const a=limit(Math.floor((x-b.left)/b.width*canvas.width),0,canvas.width-1);
  const v=limit(Math.floor((b.bottom-y)/b.height*canvas.height),0,canvas.height-1);
  const pixel=new Uint8Array(4);
  gl.enable(gl.SCISSOR_TEST);gl.scissor(a,v,1,1);
  draw(true);
  gl.readPixels(a,v,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
  gl.disable(gl.SCISSOR_TEST);
  if(pixel[0]>=1&&pixel[0]<=5)choose(pixel[0]);
  draw();
}
function zoomTo(z){zoom=limit(z,.63,3.4);turn=null;ask();}
const separation=()=>{
  const [a,b]=[...pointers.values()];
  return Math.max(1,Math.hypot(a.x-b.x,a.y-b.y));
};
function gesture(e){
  if(e.button!==0||pointers.size>=2)return;
  canvas.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
  auto(false);turn=null;
  if(pointers.size===1){
    drag={x:e.clientX,y:e.clientY,yaw,pitch,held:false};
  }else drag={zoom,dist:separation(),held:true};
  canvas.classList.add('moving');
}
canvas.addEventListener('pointerdown',gesture);
canvas.addEventListener('pointermove',e=>{
  if(!pointers.has(e.pointerId))return;
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
  if(pointers.size===2){zoomTo(drag.zoom*separation()/drag.dist);return;}
  let dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(!drag.held&&Math.hypot(dx,dy)<3)return;
  drag.held=true;
  clearPose();
  const factor=300/Math.max(330,Math.min(1000,canvas.clientWidth));
  yaw=drag.yaw+dx*factor;pitch=limit(drag.pitch+dy*factor,-82,82);
  ask();
});
function release(e){
  if(!pointers.has(e.pointerId))return;
  pointers.delete(e.pointerId);
  if(pointers.size===1){drag={...[...pointers.values()][0],yaw,pitch,held:true};return;}
  if(!drag.held&&e.type==='pointerup')pick(e.clientX,e.clientY);
  drag=null;canvas.classList.remove('moving');
}
for(const k of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(k,release);
canvas.addEventListener('wheel',e=>{
  e.preventDefault();
  zoomTo(zoom*Math.exp(-limit(e.deltaY*(e.deltaMode?16:1),-260,260)*.0019));
},{passive:false});
for(const b of $$('.pick'))b.onclick=()=>choose(+b.dataset.i);
for(const b of $$('[data-bearing]'))b.onclick=()=>transform(+b.dataset.bearing);
$('#explode').addEventListener('input',e=>{transit=null;value=Number(e.target.value)/1000;ask();});
$('#autorotate').onclick=()=>{if(!rotate)clearPose();auto(!rotate);};
$('#plus').onclick=()=>zoomTo(zoom*1.21);
$('#minus').onclick=()=>zoomTo(zoom/1.21);
$('#collapse').onclick=action;
$('#stop').onclick=brake;
$('#home').onclick=()=>{value=1;choose(0);};
$('#resetPart').onclick=()=>choose(0);
window.addEventListener('keydown',e=>{
  if(e.metaKey||e.ctrlKey||e.altKey||e.isComposing)return;
  const k=e.key.toLowerCase();
  if(e.repeat&&!k.startsWith('arrow'))return;
  if((k==='arrowleft'||k==='arrowright')&&e.target===$('#explode'))return;
  if(k==='escape'&&wrapped){$('#exit').click();}
  else if(k==='escape'||k==='home')$('#home').click();
  else if(k==='r')$('#autorotate').click();
  else if(k===' ')action();
  else if(k==='+'||k==='=')$('#plus').click();
  else if(k==='-')$('#minus').click();
  else if(k==='arrowleft'||k==='arrowright'){clearPose();yaw+=k==='arrowleft'?-10:10;ask();}
  else if(k==='arrowup'||k==='arrowdown'){clearPose();pitch=limit(pitch+(k==='arrowup'?8:-8),-82,82);ask();}
  else if(/^[0-6]$/.test(k))choose(Number(k));
  else return;
  e.preventDefault();
});
document.addEventListener('visibilitychange',()=>{
  if(document.hidden){cancelAnimationFrame(scheduled);scheduled=lastTime=0;}
  else ask();
});
small.addEventListener('change',setAction);
new ResizeObserver(refresh).observe(screen);
const startPart=wrapped?Number((window.name.match(/^ngp-([0-5])$/)||[])[1]||0):0;
choose(startPart);refresh();draw();
const err=gl.getError();if(err!==gl.NO_ERROR)throw Error('GL '+err);
$('#loading').hidden=true;
document.body.dataset.state='ready';
document.body.dataset.triangles=String(dataset.triangles);
}catch(e){lost();console.error('Wheel display:',e.stack);}
