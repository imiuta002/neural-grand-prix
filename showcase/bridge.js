// The app owns the route. A panel never reads another panel's DOM.
(()=>{
  if(window.parent===window)return;
  const id='@@KEY@@', root=document.documentElement;
  const q=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s));
  const tell=(type,extra={})=>window.parent.postMessage({type,id,...extra},'*');
  const main=q('video'), num=(selector)=>Number(q(selector)?.textContent.replace(/\D/g,'')||0);
  function pause(){
    all('video,audio').forEach(v=>{if(!v.paused)v.pause()});
    if(id==='garage'&&q('#rotating')?.getAttribute('aria-pressed')==='true')q('#rotating').click();
  }
  function report(){
    let mainFrame=0,flightFrame=0;
    if(id==='director')mainFrame=Number(q('#seek').value);
    if(id==='race'||id==='board')mainFrame=Math.min(3091,Math.max(1,Math.floor(main.currentTime*24+.0001)+1));
    if(id==='flight'){
      if(q('#match').open){mainFrame=num('#m-master-n');flightFrame=num('#m-fpv-n')}
      else flightFrame=Number(q('#seek').value);
    }
    if(id==='track')flightFrame=Number(document.body.dataset.frame||0);
    tell('ngp-time',{mainFrame,flightFrame});
  }
  function cue(hash){
    if(!hash)return;
    if(id==='track')return; // its own receiver uses the flight time base
    if(typeof window.ngpCue==='function'){window.ngpCue(hash);return}
    if(!hash.match(/^(?:(?:frame=|pair|main|f)?\d{1,4})(?:\/[1-7])?$/))return;
    if(location.hash==='#'+hash)window.dispatchEvent(new Event('hashchange'));
    else location.replace('#'+hash);
  }
  window.addEventListener('message',e=>{
    if(e.source!==window.parent)return;
    const d=e.data||{};
    if(d.type==='ngp-pause')pause();
    if(d.type==='ngp-cue'){pause();cue(d.hash)}
    if(d.type==='ngp-clock'){pause();report()}
    if(d.type==='ngp-focus'){window.focus();if(q('#viewer')?.contentWindow&&q('#orbitLayer[open]'))q('#viewer').contentWindow.focus()}
    if(d.type==='ngp-key')window.dispatchEvent(new KeyboardEvent('keydown',{key:d.key,code:d.key===' '?'Space':d.key,bubbles:true,cancelable:true}));
  });
  document.addEventListener('click',e=>{
    const a=e.target.closest?.('a[href]');
    if(!a||a.hasAttribute('download')||e.button!==0||e.metaKey||e.ctrlKey||e.altKey)return;
    const value=a.getAttribute('href');
    if(!value||value.startsWith('#')||value.includes(':'))return;
    if(!/\.(?:html|jpg|png|mp4)(?:#.*)?$/i.test(value))return;
    e.preventDefault();pause();tell('ngp-navigate',{file:value});
  },true);
  window.addEventListener('keydown',e=>{
    if(e.ctrlKey||e.metaKey||e.altKey||e.target?.matches?.('input:not([type="range"]),textarea'))return;
    if(e.key==='?'||e.key==='F1'){e.preventDefault();tell('ngp-guide')}
  },true);
  if(id==='director'){
    const replay=document.createElement('button');
    replay.type='button';replay.id='runAll';replay.title='从追击开始播放这组镜头';
    replay.innerHTML='<svg viewBox="0 0 24 24"><path d="M3 4v6h6M3 10a9 9 0 1 1 2.5 8"/></svg>从头播放';
    replay.onclick=()=>window.ngpPlayAll();
    q('.identity').append(replay);
  }
  if(id==='director'||id==='garage'||id==='track'){
    const change=document.createElement('button');
    const label=id==='director'?'切到 3D':id==='track'?'进车库':'上赛道';
    change.id='followCar';change.type='button';change.setAttribute('aria-label',label);
    change.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7.1 12 2l9 5.1v10L12 22 3 17.1zM3 7l9 5 9-5m-9 5v10"/></svg><span>'+label+'</span>';
    change.title=id==='director'?'在自由视角中环绕查看这一刻':id==='track'?'进车库查看正在跟拍的赛车':'跳到该车与对手并排的瞬间，开始自由跟拍';
    change.onclick=()=>{
      pause();
      if(id==='track')tell('ngp-garage',{car:document.body.dataset.car});
      else if(id==='director')tell('ngp-follow',{at:+q('#seek').value});
      else tell('ngp-follow',{car:q('#raceNum').textContent});
    };
    if(id==='track')q('#tools').prepend(change);
    else q('.identity').append(change);
  }
  if(id==='bench'&&q('#inspect3d'))q('#inspect3d').title='旋转轮组、拆看零件或模拟制动（D）';
  if(id==='wheel'){
    const back=document.createElement('a');back.href='05号·拆解台.html';back.textContent='返回拆解台';back.className='backbench';q('.identity').append(back);
  }
  if(id==='race'||id==='board'){
    if(id==='race'&&q('.intro h1'))q('.intro h1').textContent='AI 大奖赛';
    if(id==='board'&&q('.intro h1'))q('.intro h1').textContent='有声分镜';
    if(q('.wordmark span'))q('.wordmark span').textContent=id==='race'?'赛道特别版':'48 镜 · 有声分镜';
    const a=document.createElement('a');a.href=id==='race'?'有声分镜.html':'分站回看.html';a.className='filmBridge';a.textContent=id==='race'?'有声分镜':'完整比赛';
    q('header .tools')?.prepend(a);
  }
  if(['race','flight','director','board'].includes(id))main?.addEventListener('loadedmetadata',()=>tell('ngp-video',{length:main.duration}),{once:true});
  document.addEventListener("pointerdown",()=>tell("ngp-touched"),true);
  tell('ngp-ready');
})();
