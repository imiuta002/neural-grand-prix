// A large base64 data URL can exceed WebKit's media URL limits. Decode
// in aligned chunks, then let the native demuxer seek in a local Blob.
(()=>{
  const bin=document.getElementById('local-picture-data');
  const v=document.querySelector('video');
  const data=bin.textContent.trim(),blocks=[];
  const size=524288;
  for(let i=0;i<data.length;i+=size){
    const part=data.slice(i,i+size);
    if(typeof Uint8Array.fromBase64==='function')blocks.push(Uint8Array.fromBase64(part));
    else{
      const decoded=atob(part),bytes=new Uint8Array(decoded.length);
      for(let j=0;j<decoded.length;j++)bytes[j]=decoded.charCodeAt(j);
      blocks.push(bytes);
    }
  }
  const file=new Blob(blocks,{type:'video/mp4'});
  if(file.size!==Number(bin.dataset.length))throw new Error('Embedded movie is incomplete');
  const source=URL.createObjectURL(file);
  bin.remove();
  v.src=source;
  window.addEventListener('pagehide',event=>{if(!event.persisted)URL.revokeObjectURL(source);});
})();
