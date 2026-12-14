const gallery=(()=>{
  const viewport=$('#viewer'),plate=$('#plate'),picture=$('#still'),video=$('#movie'),strip=$('#strip');
  const images=new Map(library.map(o=>[o.key,o]));
  const chosen={still:'s08',car:'c63',print:'p1',film:'hd'};
  const substitutes={'hd':'AI大奖赛·高清.mp4','clean':'预览·4K无字幕.mp4','fpv':'AI大奖赛·一镜到底·高清60.mp4','angle':'AI大奖赛·新机位25秒.mp4','recut':'预览·22秒导播剪辑4K.mp4'};
  const format=t=>pad(Math.floor(t/60))+':'+pad(Math.floor(t%60));
  const local=file=>'资源/'+file;
  const thumb=x=>local('索引/'+x.key+'.jpg');
  const clamp=(v,l,h)=>Math.max(l,Math.min(v,h));
  let active=null,list=[],seq=0,zoom=1,x=0,y=0,down=null,usedProxy=false;
  function transform(){
    const rect=plate.getBoundingClientRect();if(!active||!rect.width||!rect.height)return;
    const scale=Math.min(rect.width/active.w,rect.height/active.h);
    const maxX=Math.max(0,(active.w*scale*zoom-rect.width)/2),maxY=Math.max(0,(active.h*scale*zoom-rect.height)/2);
    x=clamp(x,-maxX,maxX);y=clamp(y,-maxY,maxY);
    picture.style.transform='translate3d('+x+'px,'+y+'px,0) scale('+zoom+')';
    plate.toggleAttribute('data-zoom',zoom>1);
    $('#scale').setAttribute('aria-pressed',String(zoom>1));
    $('#scale').setAttribute('aria-label',zoom>1?'还原尺寸':'放大两倍');
    $('#scale span').textContent=zoom>1?'1×':'2×';
  }
  function zoomTo(level,clientX,clientY){
    if(video.hidden===false)return;
    const next=clamp(level,1,8),delta=next/zoom,rect=plate.getBoundingClientRect();
    const px=clientX==null?0:clientX-rect.x-rect.width/2,py=clientY==null?0:clientY-rect.y-rect.height/2;
    x=px-(px-x)*delta;y=py-(py-y)*delta;zoom=next;
    if(zoom===1)x=y=0;transform();
  }
  function describe(){
    const o=active,fields=[o.w+' × '+o.h];
    if(o.type==='film')fields.push(o.hz+' FPS',format(o.duration),usedProxy?'高清预览 · 保存原片可查看 4K':o.codec==='hevc'?'HEVC 10-bit':'H.264');
    if(o.type==='car')fields.unshift('车号 '+o.no);
    if(o.frame)fields.push('F'+pad(o.frame,4));
    if(o.type!=='film')fields.push('双击放大 · 拖动查看');
    $('#metadata').textContent=fields.join('　/　');
  }
  function film(o){
    usedProxy=false;$('#missing').hidden=true;
    const source=local(o.file);
    const proxy=substitutes[o.key];
    function load(f,t){
      video.onerror=()=>{
        if(active!==o)return;
        if(!usedProxy&&proxy){usedProxy=true;describe();load(local(proxy),t)}
        else $('#missing').hidden=false;
      };
      video.onloadedmetadata=()=>{if(active===o&&t>0)video.currentTime=Math.min(t,video.duration-.04)};
      video.poster=local('索引/'+o.key+'-large.jpg');video.src=f;video.load();
    }
    if(proxy&&!video.canPlayType('video/mp4; codecs="hvc1.2.4.L153.B0"'))usedProxy=true;
    load(usedProxy?local(proxy):source,0);
  }
  function renderStrip(){
    strip.replaceChildren();
    for(const [i,o] of list.entries()){
      const b=document.createElement('button');b.type='button';b.title=o.name;b.setAttribute('aria-label',o.name);
      const im=new Image();im.alt='';im.draggable=false;im.src=thumb(o);b.append(im);
      const index=document.createElement('b');index.textContent=o.no?'#'+o.no:o.duration?format(o.duration):pad(i+1);
      b.append(index);b.dataset.key=o.key;
      b.onclick=()=>select(o);strip.append(b);
    }
  }
  function mark(){
    $$('#filters button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.group===active.type)));
    for(const b of strip.children){
      const on=b.dataset.key===active.key;b.setAttribute('aria-current',String(on));
      if(on){
        const a=b.getBoundingClientRect(),r=strip.getBoundingClientRect();
        if(a.left<r.left||a.right>r.right)strip.scrollLeft+=a.left-r.left-r.width/2+a.width/2;
      }
    }
  }
  function select(o,track=true){
    if(!o)return;
    if(active===o){mark();return}
    video.pause();video.onerror=video.onloadedmetadata=null;
    if(video.hasAttribute('src')){video.removeAttribute('src');video.load()}
    const changed=active?.type!==o.type;
    active=o;chosen[o.type]=o.key;
    if(changed){list=library.filter(x=>x.type===o.type);renderStrip()}
    seq=list.indexOf(o);
    const isFilm=o.type==='film';
    picture.hidden=isFilm;video.hidden=!isFilm;$('#scale').hidden=isFilm;$('#missing').hidden=true;
    $('#title').textContent=o.name;$('#index').textContent=pad(seq+1);
    if(isFilm)film(o);
    else{picture.alt=o.name;picture.src=local(o.file);zoom=1;x=0;y=0;transform()}
    describe();
    const save=$('#original');save.href=local(o.file);save.download=o.file.split('/').at(-1);
    $('#original span').textContent=isFilm?'保存原片':'保存原图';
    const to=$('#into'),room=o.route.split('/')[0];
    to.href='#'+o.route;
    $('#into span').textContent=({director:'进入四机位',race:o.frame?'定位到正片':'完整比赛',flight:'穿越机视角',garage:'进入 3D 车库',bench:'进入拆解台',board:'看有声分镜'})[room];
    mark();
    if(track){
      const path='library/'+o.key;
      try{history.replaceState({path},'','#'+path);lastPath=path}catch{}
    }
  }
  function open(key){select(images.get(key)||active||images.get('s08'),false);mark();transform()}
  function move(dir){select(list[(seq+dir+list.length)%list.length])}
  async function full(){
    if(document.fullscreenElement){await document.exitFullscreen();return}
    if(viewport.classList.contains('big')){viewport.classList.remove('big');syncFull();return}
    try{await viewport.requestFullscreen()}catch{viewport.classList.add('big');syncFull()}
  }
  function syncFull(){
    const f=!!document.fullscreenElement||viewport.classList.contains('big');
    $('.leave').hidden=!f;
    transform();
  }
  function key(e){
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
      if(e.target===video&&video===document.activeElement)return;
      move(e.key==='ArrowLeft'?-1:1);
    }else if(e.key==='Escape'&&viewport.classList.contains('big'))full();
    else if(e.key==='Escape'&&zoom>1)zoomTo(1);
    else if(e.key.toLowerCase()==='f')full();
    else if(e.key==='+'||e.key==='=')zoomTo(zoom*1.5);
    else if(e.key==='-')zoomTo(zoom/1.5);
    else if(e.key===' '&&active?.type==='film'&&!e.target.closest('a,button,video')){
      if(video.paused)video.play().catch(()=>{});else video.pause();
    }else return;
    e.preventDefault();
  }
  for(const b of $$('#filters button'))b.onclick=()=>select(images.get(chosen[b.dataset.group]));
  $('.before').onclick=()=>move(-1);$('.after').onclick=()=>move(1);
  $('#big').onclick=full;$('.leave').onclick=full;
  document.addEventListener('fullscreenchange',syncFull);
  $('#scale').onclick=()=>zoomTo(zoom>1?1:2);
  picture.ondblclick=e=>zoomTo(zoom>1?1:2.5,e.clientX,e.clientY);
  picture.onpointerdown=e=>{
    if(e.button!==0)return;
    down={x,y,px:e.clientX,py:e.clientY,id:e.pointerId};picture.setPointerCapture(e.pointerId);
    if(zoom>1)plate.setAttribute('data-move','');
  };
  picture.onpointermove=e=>{
    if(!down||down.id!==e.pointerId||zoom<=1)return;
    x=down.x+e.clientX-down.px;y=down.y+e.clientY-down.py;transform();
  };
  picture.onpointerup=e=>{
    if(!down||down.id!==e.pointerId)return;
    const dx=e.clientX-down.px,dy=e.clientY-down.py;
    if(zoom===1&&Math.abs(dx)>Math.max(42,Math.abs(dy)*1.4))move(dx>0?-1:1);
    down=null;plate.removeAttribute('data-move');
  };
  picture.onpointercancel=()=>{down=null;plate.removeAttribute('data-move')};
  picture.addEventListener('wheel',e=>{
    if(Math.abs(e.deltaY)<Math.abs(e.deltaX)||e.deltaY===0)return;
    e.preventDefault();zoomTo(zoom*Math.exp(-e.deltaY*(e.ctrlKey?.012:.0026)),e.clientX,e.clientY);
  },{passive:false});
  new ResizeObserver(transform).observe(plate);
  picture.onload=transform;
  return {open,key,pause(){video.pause();viewport.classList.remove('big');syncFull()}};
})();
