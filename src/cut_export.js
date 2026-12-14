// Local 24 fps H.264 export for the four-camera file packaged by fourway.py.
// Use the original source timestamps, never requestAnimationFrame or a
// screen recording. No fetches, microphone, system sound or network access.
const recordedFilm=(()=>{
  const index=@@MEDIA_INDEX@@;
  const count=274, w=1920, h=864, fps=24;
  const available=()=>!!(index&&window.isSecureContext&&window.VideoDecoder&&window.VideoFrame&&window.VideoEncoder);
  const time=i=>Math.round(i*1000000/fps);
  const bytes=n=>new Uint8Array(n);
  const u32=x=>new Uint8Array([x>>>24,x>>>16,x>>>8,x]);
  const u16=x=>new Uint8Array([x>>>8,x]);
  const chars=s=>new TextEncoder().encode(s);
  const objects=(...a)=>{
    const out=bytes(a.reduce((n,b)=>n+b.byteLength,0));
    let i=0;
    for(const u of a){out.set(u,i);i+=u.byteLength;}
    return out;
  };
  const multiples=a=>objects(...a.map(u32));
  const atom=(tag,...data)=>objects(u32(8+data.reduce((n,b)=>n+b.length,0)),chars(tag),...data);
  const base=(tag,...data)=>atom(tag,u32(0),...data);
  const ensure=(value,why)=>{if(!value)throw new Error(why);};
  // WebKit may return full-range NV12 for an explicitly video-range input.
  // The hardware compressor reads the actual samples, not our JS label.
  const luma=Uint8Array.from({length:256},(_,i)=>Math.round(16+i*219/255));
  const chroma=Uint8Array.from({length:256},(_,i)=>Math.round(128+(i-128)*224/255));
  function toVideoRange(data,layout){
    layout.forEach(({offset,stride},p)=>{
      const table=p?chroma:luma;
      const width=p&&layout.length===3?w/2:w;
      for(let y=0;y<(p?h/2:h);y++){
        for(let x=offset+y*stride,end=x+width;x<end;x++)data[x]=table[data[x]];
      }
    });
  }
  // Some VideoToolbox paths set colour_description_present_flag then
  // leave all three VUI values at 2 (unspecified). Set only that case to
  // BT.709, matching both the packed source and our MP4 nclx box.
  function colourAVC(desc){
    if(desc[0]!==1||(desc[5]&31)!==1)return desc;
    const size=(desc[6]<<8)|desc[7],nal=desc.subarray(8,8+size);
    if((nal[0]&31)!==7)return desc;
    const buffer=[];
    for(let i=1;i<nal.length;i++){
      if(i>=3&&nal[i-2]===0&&nal[i-1]===0&&nal[i]===3)continue;
      buffer.push(nal[i]);
    }
    let pos=0;
    function read(n=1){
      ensure(pos+n<=8*buffer.length&&n<32,'Bad AVC parameter set');
      let x=0;
      for(let j=0;j<n;j++,pos++)x=2*x+((buffer[pos>>3]>>(7-(pos&7)))&1);
      return x;
    }
    const ue=()=>{let n=0;while(!read())n++;return 2**n-1+read(n);};
    const profile=read(8);read(16);ue();
    if(profile===100){
      if(ue()!==1)return desc;
      ue();ue();read();
      if(read())return desc;
    }else if(profile!==66&&profile!==77)return desc;
    ue();
    const poc=ue();if(!poc)ue();else if(poc!==2)return desc;
    ue();read();ue();ue();if(!read())read();read();
    if(read()){ue();ue();ue();ue();}
    if(!read())return desc;
    if(read()&&read(8)===255){read(16);read(16);}
    if(read())read();
    if(!read())return desc;
    read(3);
    if(read()||!read())return desc;
    const at=pos;
    if(read(24)!==0x020202)return desc;
    for(let i=at;i<at+24;i++){
      const mask=1<<(7-(i&7));
      if((i-at)%8===7)buffer[i>>3]|=mask;
      else buffer[i>>3]&=~mask;
    }
    const packed=[nal[0]];
    for(const b of buffer){
      if(b<=3&&packed.at(-1)===0&&packed.at(-2)===0)packed.push(3);
      packed.push(b);
    }
    return objects(desc.subarray(0,6),u16(packed.length),Uint8Array.from(packed),desc.subarray(8+size));
  }
  function packageMovie(src,frames,config) {
    const get=k=>{const [p,n]=index.parts[k];return src.slice(p,p+n);};
    const patch=(u,o,v)=>new DataView(u.buffer,u.byteOffset,u.byteLength).setUint32(o,v);
    const ftyp=get('ftyp'),tkhd=get('tkhd'),sample=get('sample'),audio=get('audio');
    patch(tkhd,tkhd.length-8,w<<16);patch(tkhd,tkhd.length-4,h<<16);
    patch(sample,24,(w<<16)|h);
    const colr=atom('colr',chars('nclx'),u16(1),u16(1),u16(1),bytes(1));
    const avc1=atom('avc1',sample,atom('avcC',colourAVC(config)),colr,atom('pasp',u32(1),u32(1)));
    const stsd=base('stsd',u32(1),avc1);
    const stts=base('stts',u32(1),u32(count),u32(index.delta));
    const keys=frames.flatMap((c,i)=>c.key?[i+1]:[]);
    ensure(keys.length&&keys[0]===1,'No opening key frame');
    const stss=base('stss',u32(keys.length),multiples(keys));
    const stsc=base('stsc',u32(1),u32(1),u32(count),u32(1));
    const stsz=base('stsz',u32(0),u32(count),multiples(frames.map(f=>f.data.length)));
    const pictureBytes=frames.reduce((n,f)=>n+f.data.length,0);
    const audioBytes=index.chunks.reduce((n,a)=>n+a[1],0);
    function movie(start){
      // One picture chunk. Retain the original AAC channel layout, priming
      // edit, padding and every audio packet, rewriting only chunk offsets.
      const stco=base('stco',u32(1),u32(start));
      const stbl=atom('stbl',stsd,stts,stss,stsc,stsz,stco);
      const minf=atom('minf',get('vmhd'),get('dinf'),stbl);
      const track=atom('trak',tkhd,atom('mdia',get('mdhd'),get('hdlr'),minf));
      let off=start+pictureBytes;
      for(let i=0;i<index.chunks.length;i++){patch(audio,index.table+4*i,off);off+=index.chunks[i][1];}
      return atom('moov',get('mvhd'),track,audio);
    }
    const start=ftyp.length+movie(0).length+8,moov=movie(start);
    const head=objects(u32(8+pictureBytes+audioBytes),chars('mdat'));
    const out=new Blob([ftyp,moov,head,...frames.map(p=>p.data),...index.chunks.map(([a,n])=>src.subarray(a,a+n))],{type:'video/mp4'});
    ensure(out.size===start+pictureBytes+audioBytes,'Unexpected file length');
    return out;
  }
  async function render(file,cues,signal,progress){
    ensure(available(),'WebCodecs unavailable');
    const src=new Uint8Array(await file.arrayBuffer());
    signal.throwIfAborted();
    const [p,length]=index.parts.desc;
    const dec={codec:index.codec,codedWidth:w*2,codedHeight:h*2,description:src.slice(p,p+length)};
    ensure((await VideoDecoder.isConfigSupported(dec)).supported,'No AVC decoder');
    let enc=null;
    for(const codec of ['avc1.64002A','avc1.4D402A','avc1.42E02A']){
      const candidate={codec,width:w,height:h,bitrate:28000000,framerate:fps,latencyMode:'realtime',avc:{format:'avc'}};
      if((await VideoEncoder.isConfigSupported(candidate)).supported){enc=candidate;break;}
    }
    ensure(enc,'No AVC encoder');
    const cuts=new Set(cues.map(c=>c[0]-2710));
    const shots=Array.from({length:count},(_,i)=>{
      let k=1;for(const [n,c]of cues){if(n>2710+i)break;k=c;}
      return k;
    });
    let error=null,sequence=Promise.resolve(),config=null,submitted=0,canvas=null,ctx=null;
    const frames=[];
    const fail=e=>{if(!error)error=e;};
    const check=()=>{signal.throwIfAborted();if(error)throw error;};
    const encoder=new VideoEncoder({
      output(chunk,meta){
        try{
          const i=frames.length;
          ensure(Math.round(chunk.timestamp*fps/1000000)===i,'Non-sequential frames');
          const desc=meta?.decoderConfig?.description;
          if(desc){
            const next=new Uint8Array(desc);
            ensure(!config||next.length===config.length&&config.every((v,i)=>v===next[i]),'AVC stream changed');
            config=next.slice();
          }
          const buf=bytes(chunk.byteLength);chunk.copyTo(buf);
          frames.push({data:buf,key:chunk.type==='key'});
          progress(frames.length,count);
        }catch(e){fail(e);}
      },error:fail});
    async function crop(frame){
      check();
      const i=Math.round(frame.timestamp*fps/1000000);
      ensure(i===submitted,'Decoder presentation order changed');
      const track=shots[i]-1;
      const rect={x:w*(track%2),y:h*(track>>1),width:w,height:h};
      const stamp={timestamp:time(i),duration:time(i+1)-time(i)};
      let piece;
      if(['I420','NV12'].includes(frame.format)){
        // Stay in BT.709 4:2:0, even on systems with a wide-gamut display.
        const data=bytes(frame.allocationSize({rect}));
        const layout=await frame.copyTo(data,{rect});
        check();
        if(frame.colorSpace.fullRange===true)toVideoRange(data,layout);
        piece=new VideoFrame(data,{format:frame.format,codedWidth:w,codedHeight:h,layout,
          colorSpace:{primaries:'bt709',transfer:'bt709',matrix:'bt709',fullRange:false},...stamp});
      }else{
        if(!canvas){
          canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
          ctx=canvas.getContext('2d',{alpha:false,colorSpace:'srgb'});
        }
        ctx.drawImage(frame,rect.x,rect.y,w,h,0,0,w,h);
        piece=new VideoFrame(canvas,stamp);
      }
      try{encoder.encode(piece,{keyFrame:cuts.has(i)||i%48===0});}finally{piece.close();}
      submitted++;
    }
    const decoder=new VideoDecoder({
      output(f){
        sequence=sequence.then(async()=>{try{await crop(f);}catch(e){fail(e);}finally{f.close();}});
      },error:fail});
    function close(){
      if(decoder.state!=='closed')decoder.close();
      if(encoder.state!=='closed')encoder.close();
    }
    signal.addEventListener('abort',close,{once:true});
    try{
      encoder.configure(enc);decoder.configure(dec);
      for(let j=0;j<count;j++){
        check();
        const start=performance.now();
        while(j-frames.length>20||decoder.decodeQueueSize>7||encoder.encodeQueueSize>8){
          await new Promise(r=>setTimeout(r,6));check();
          ensure(performance.now()-start<45000,'Timed out waiting for H.264');
        }
        const [i,off,n,sync]=index.frames[j];
        decoder.decode(new EncodedVideoChunk({type:sync?'key':'delta',timestamp:time(i),duration:time(i+1)-time(i),data:src.subarray(off,off+n)}));
      }
      await decoder.flush();await sequence;check();
      await encoder.flush();check();
      ensure(frames.length===count&&submitted===count&&config?.[0]===1,'Missing frames or AVC configuration');
      return packageMovie(src,frames,config);
    }finally{
      signal.removeEventListener('abort',close);
      close();
    }
  }
  const matches=hash=>!!index && typeof hash==='string' && (index.hash===hash || (index.compatible||[]).includes(hash));
  return {available,render,matches,hash:index?.hash||''};
})();
