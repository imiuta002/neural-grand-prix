(()=>{
const log=(...data)=>window.webkit.messageHandlers.verify.postMessage(data.join(' '));
const q=s=>document.querySelector(s), delay=n=>new Promise(r=>setTimeout(r,n));
const until=async(f,label)=>{for(let i=0;i<150;i++){if(f())return;await delay(80)}throw Error('Time limit '+label)};
const click=s=>{if(!q(s))throw Error('Missing '+s);q(s).click()};
const ok=(pass,label)=>{if(!pass)throw Error(label)};
const file=decodeURIComponent(location.pathname.split('/').at(-1));
const video=q('video');
window.addEventListener('error',e=>log('error',file,e.message||e.target?.id));
if(window!==top){
  const k=document.documentElement.dataset.room||(q('#pit')?'track':'inside');
  if(k==='inside')return;
  (async()=>{
    try{
      log('LOAD',k,video?.preload,video?.readyState,video?.error?.message);
      if(k==='board') {click('#launch');await until(()=>video.currentTime>.04,'board playback');video.pause()}
      if(video)await until(()=>video.readyState>=2&&!video.seeking,'video '+(video.error?.message||file));
      if(['garage','wheel','track'].includes(k))await until(()=>document.body.dataset.state==='ready','webgl '+file);
      await delay(180);
      log('PANEL',file,document.body.dataset.state||'',video?.videoWidth,video?.currentTime,q('canvas')?.width);
      if(k==='director'){
        ok(q('#serial').textContent==='F2858','cue');
        click('[data-tile="2"]');ok(q('#screen').dataset.cam==='2','heli');click('#one');
        click('#next');await until(()=>q('#serial').textContent==='F2859'&&!video.seeking,'p1');
        ok(q('#white').textContent==='P1','lead');
        click('[data-f="2858"]');await until(()=>!video.seeking,'duel');log('SNAP director');await delay(570);
        click('#runAll');await until(()=>!video.paused&&video.currentTime>.15&&video.currentTime<3,'play');
        video.pause();click('[data-f="2858"]');
        log('CODECS',typeof VideoDecoder,typeof VideoEncoder,window.isSecureContext);
      }
      if(k==='race'){ok(q('#counter').textContent==='F2858','race time');log('SNAP race');await delay(440)}
      if(k==='flight'){
        await until(()=>q('#match').dataset.shown==='2858,2581','plate pair');
        log('SNAP flight');await delay(410);click('#m-close');
      }
      if(k==='track'){
        await until(()=>document.body.dataset.frame==='2581','track start');
        log('SNAP track');await delay(550);click('[data-cam="3"]');click('#play');
        await until(()=>document.body.dataset.frame>2585,'track live');click('#play');
        log('FREE',document.body.dataset.frame,document.body.dataset.camera)
      }
      if(k==='garage'){await delay(530);log('SNAP garage');await delay(480)}
      if(k==='bench'){
        await until(()=>q('#serial').textContent==='F153','bench');click('#inspect3d');
        await until(()=>q('#viewer')&&q('#orbitLayer').open,'nested viewer');
        await delay(750);log('SNAP wheel-in-bench');await delay(510)
      }
      if(k==='wheel'){click('#dyno');ok(q('#dyno').getAttribute('aria-pressed')==='true','dyno')}
      parent.postMessage({type:'PROBE',id:k},'*');
    }catch(e){log('FAIL CHILD',k,String(e),video?.error?.message||'',q('#unavailable')?.textContent?.slice(0,120)||'')}
  })();
  return;
}
const completed=new Set();
window.addEventListener('message',e=>{if(e.data?.type==='PROBE')completed.add(e.data.id)});
(async()=>{
  try{
    await until(()=>typeof window.ngpRoute==='function','app entry');log('START',document.title);
    for(const path of ['director','race/frame=2858','flight/main2858','garage/63/4','bench/frame=153','wheel','board','track/f2581']){
      const k=path.split('/')[0];
      if(k!=='director')window.ngpRoute(path);
      for(let n=0;n<210&&!completed.has(k);n++)await delay(80);
      ok(completed.has(k),'missing '+k);
      log('OK',k);
    }
    window.ngpRoute('library/s08');await until(()=>q('#still').naturalWidth===3840,'large still');
    click('#scale');log('SNAP library');await delay(520);
    for(const name of ['hd','clean','fpv','angle','recut','quad','master']){
      window.ngpRoute('library/'+name);
      await until(()=>q('#movie').readyState>0&&!q('#movie').error,'archive '+name);
      q('#movie').currentTime=1.24;await until(()=>!q('#movie').seeking&&q('#movie').readyState>1,'archive frame '+name);
      log('MOVIE',name,q('#movie').videoWidth,q('#movie').duration);
    }
    log('PASS');
  }catch(e){log('FAIL APP',String(e))}
})();
})();
