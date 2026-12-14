// A cut is the first frame of its new shot. The reel always has one
// valid camera, no matter which corners of the UI the user visits.
let editing=false,own=null,priorView=0,activeClip=-1,job=null,downloadURL='';
const undoList=[],redoList=[],transfer=$('#transfer'),strip=$('#clips');
const compact=matchMedia('(max-width:482px)');
function placeGauge(){
  const parent=compact.matches?$('.timebar'):$('.row');
  parent.append($('.info'));
}
placeGauge();compact.addEventListener('change',placeGauge);
const validList=list=>Array.isArray(list)&&list.length>0&&list.length<=last-first+1&&
  list.every((x,i)=>Array.isArray(x)&&x.length===2&&x.every(Number.isInteger)&&
    (i?x[0]>list[i-1][0]&&x[1]!==list[i-1][1]:x[0]===first)&&x[0]<=last&&x[1]>=1&&x[1]<=4);
function showClip(n){
  let at=0;
  for(let i=1;i<own.length&&own[i][0]<=n;i++)at=i;
  if(at===activeClip)return;
  if(activeClip>=0)strip.children[activeClip]?.classList.remove('current');
  strip.children[at].classList.add('current');activeClip=at;
  const end=own[at+1]?.[0]||last+1;
  const tag='镜头 '+(at+1)+' / '+own.length+'　'+titles[own[at][1]]+'　F'+own[at][0]+'–'+(end-1);
  slider.title=tag;
  label($('#whichCut'),num(at+1)+' / '+num(own.length));
  $('#whichCut').title=tag;
  $('#liftClip').disabled=at===0;
  $('#review').title=tag+'　从头播放全部剪辑';
}
function paintList(){
  strip.replaceChildren();
  own.forEach(([n,k],i)=>{
    const span=document.createElement('i');
    span.dataset.film=n;span.dataset.feed=k;
    span.style.setProperty('--frames',(own[i+1]?.[0]||last+1)-n);
    span.style.setProperty('--ink',getComputedStyle(buttons[k]).getPropertyValue('--ink'));
    strip.append(span);
  });
  $('#undo').disabled=undoList.length===0;
  $('#resetList').disabled=own.length===1&&own[0][1]===1;
  activeClip=-1;
  showClip(frame);
}
function setList(next){
  const list=next.filter((x,i)=>!i||next[i-1][1]!==x[1]);
  if(!validList(list))throw Error('Invalid edit decision list');
  if(JSON.stringify(list)===JSON.stringify(own))return;
  undoList.push(own);if(undoList.length>512)undoList.shift();
  redoList.length=0;
  own=list;
  paintList();
}
function newShot(k){
  const next=own.filter(([n])=>n!==frame);
  next.push([frame,k]);next.sort((a,b)=>a[0]-b[0]);
  setList(next);
}
function undo(again=false){
  const src=again?redoList:undoList,dst=again?undoList:redoList;
  if(!src.length)return;
  dst.push(own);own=src.pop();
  paintList();select(5);
}
function turnEdit(){
  editing=!editing;
  suite.classList.toggle('cutting',editing);pressed($('#edit'),editing);
  for(const node of [strip,$('.cutTools'),$('#footage')])node.hidden=!editing;
  const auto=buttons[5];
  auto.lastChild.nodeValue=editing?'预览':'导播';
  auto.setAttribute('aria-label',editing?'自剪预览':'自动导播');
  auto.title=editing?'从这里预览我的剪辑（5）':'自动导播 · 跟随超车切换镜头（5）';
  if(editing){
    priorView=view;
    if(!own)own=view===5?cuts.slice():[[first,view||1]];
    paintList();
    select(priorView===0?0:5);
  }else{
    slider.removeAttribute('title');
    select(priorView);
  }
}
function adjacent(dir){
  const point=dir>0?own.find(p=>p[0]>frame):own.slice().reverse().find(p=>p[0]<frame);
  hold(point?.[0]??(dir>0?last:first));select(5);
}
function lift(){
  if(activeClip<=0)return;
  setList(own.filter((_,i)=>i!==activeClip));select(5);
}
function editKeys(e){
  const k=e.key.toLowerCase();
  if(e.altKey||e.isComposing)return false;
  if(k==='z'&&(e.metaKey||e.ctrlKey)&&editing){undo(e.shiftKey);e.preventDefault();return true;}
  if(e.metaKey||e.ctrlKey)return false;
  if(k==='e'&&!e.repeat)turnEdit();
  else if(editing&&(k==='['||k===']'))adjacent(k==='['?-1:1);
  else if(editing&&k==='backspace'){if(!e.repeat)lift();}
  else return false;
  e.preventDefault();return true;
}
function saveList(){
  const spec={version:1,source:recordedFilm.hash,fps,first,last,cuts:own};
  const url=URL.createObjectURL(new Blob([JSON.stringify(spec,null,2)],{type:'application/json'}));
  const a=document.createElement('a');
  a.href=url;a.download='AI大奖赛·机位剪辑表.json';
  (transfer.open?transfer:suite).append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
async function readList(file){
  if(!file)return;
  v.pause();
  try{
    if(file.size>32768)throw Error('File too large');
    const d=JSON.parse(await file.text());
    if(!d||d.version!==1||!recordedFilm.matches(d.source)||d.fps!==fps||d.first!==first||d.last!==last||!validList(d.cuts))throw Error('Incompatible list');
    if(!editing||transfer.open)return;
    setList(d.cuts);hold(first);select(5);
  }catch{
    if(transfer.open)return;
    notice('没有读入剪辑表','请选择本版导播台存下的 JSON 文件。现有剪辑已保留。',false);
  }
}
function notice(title,text,backup=true){
  label($('#outputTitle'),title);label($('#status'),text);
  label($('#dismiss'),'返回');
  $('#bar').hidden=true;$('#backup').hidden=!backup;$('#download').hidden=true;
  if(!transfer.open)transfer.showModal();
}
function cleanup(){
  if(job){job.abort();job=null;}
  if(downloadURL){
    const url=downloadURL;downloadURL='';$('#download').removeAttribute('href');
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
}
async function output(){
  if(transfer.open||job)return;
  v.pause();
  if(!recordedFilm.available()){
    notice('可先存下剪辑表','这里无法编码 H.264。用 Mac 版 Chrome 打开同一文件，按 E 进入自剪，读入剪辑表后导出 MP4。');return;
  }
  const task=new AbortController();
  job=task;
  const bar=$('#bar'),text=$('#status');
  notice('正在导出 '+own.length+' 段镜头','1920 × 864　·　24 帧/秒　·　保留原声',false);
  label($('#dismiss'),'取消');bar.hidden=false;bar.value=0;
  try{
    const out=await recordedFilm.render(v.ngpMovie,own,task.signal,(n,total)=>{
      if(task.signal.aborted)return;
      bar.value=n;
      if(n%6===0||n===total)label(text,'第 '+n+' / '+total+' 帧　·　立体声　·　原速');
    });
    if(job!==task)return;
    downloadURL=URL.createObjectURL(out);
    $('#download').href=downloadURL;
    notice('剪辑已生成','原速 11.42 秒　·　'+(out.size/1048576).toFixed(1)+' MB　·　含原声，画面无控件。');
    $('#download').hidden=false;$('#download').focus();
  }catch(e){
    if(job!==task||task.signal.aborted)return;
    console.warn('Offline AVC export',String(e));
    notice('未能完成视频编码','剪辑仍在这里。可以存下剪辑表，用 Mac 版 Chrome 重新打开并导入，或用制作工程里的 local_cut.py 导出。');
  }finally{if(job===task)job=null;}
}
$('#download').addEventListener('click',()=>setTimeout(()=>{if(transfer.open&&!job)transfer.close();},120));
$('#dismiss').addEventListener('click',()=>transfer.close());
transfer.addEventListener('close',cleanup);
$('#edit').addEventListener('click',turnEdit);
$('#earlyClip').addEventListener('click',()=>adjacent(-1));
$('#lateClip').addEventListener('click',()=>adjacent(1));
$('#liftClip').addEventListener('click',lift);
$('#undo').addEventListener('click',()=>undo());
$('#useEDL').addEventListener('click',()=>{setList(cuts);select(5);});
$('#resetList').addEventListener('click',()=>{setList([[first,1]]);select(5);});
$('#review').addEventListener('click',()=>{select(5);seek(first);play();});
$('#saveMovie').addEventListener('click',output);
$('#backup').addEventListener('click',saveList);
$('#saveCues').addEventListener('click',saveList);
$('#openCues').addEventListener('click',()=>{$('#sourceList').click();});
$('#sourceList').addEventListener('change',e=>{const f=e.target.files[0];e.target.value='';readList(f);});
