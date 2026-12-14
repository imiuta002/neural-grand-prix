(()=>{
 const msg=(...a)=>window.webkit.messageHandlers.verify.postMessage(a.join(' '));
 const q=s=>document.querySelector(s),c=s=>q(s).click(),sleep=n=>new Promise(r=>setTimeout(r,n));
 const wait=async(f,s,n=180)=>{for(let j=0;j<n;j++){if(f())return;await sleep(65)}throw Error('timeout '+s)};
 async function part(){
   const id=document.documentElement.dataset.room;
   if(id==='director'){
     await wait(()=>q('video').readyState>=2&&!q('video').seeking,'video');
     c('#edit');c('[data-view="3"]');c('#saveCues');
     await sleep(350);
     c('#saveMovie');
     const warn=console.warn;console.warn=(...a)=>{msg('WARN',...a);warn(...a)};
     await wait(()=>!q('#download').hidden||q('#outputTitle').textContent.includes('未能')||q('#outputTitle').textContent.includes('可先'),'export',850);
     msg('RESULT',q('#outputTitle').textContent,q('#status').textContent);
     if(!q('#download').hidden)c('#download');
     parent.postMessage({done:id},'*');
   }else if(id==='garage'||id==='track'){
     await wait(()=>document.body.dataset.state==='ready','garage or track');
     await sleep(500);
     c(id==='garage'?'#save':'#snap');
     parent.postMessage({done:id},'*');
   }
 }
 async function main(){
   let total=0,done='';
   window.addEventListener('verification-saved',()=>total++);
   window.addEventListener('message',e=>{if(e.data?.done)done=e.data.done});
   await wait(()=>done==='director','director',900);
   await wait(()=>total>=2,'movie or cut list');
   window.ngpRoute('garage/52/4');
   await wait(()=>done==='garage'&&total>=3,'garage photo');
   window.ngpRoute('track/52/4/f2581');
   await wait(()=>done==='track'&&total>=4,'on track photo');
   window.ngpRoute('library/s08');
   await wait(()=>q('#still').naturalWidth===3840,'original still');
   c('#original');await wait(()=>total>=5,'saved still');
   msg('PASS');
 }
 (window!==top?part:main)().catch(e=>msg('FAIL',String(e)));
})();
