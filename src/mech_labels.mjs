/* 1920 × 864 vector artwork. Projection coordinates come from the actual
   animated lens in Blender. The cinema copy and the switchable reader use
   the same SVG function, without runtime CSS animations. */
export function graphics(r) {
  const n=r.f, ink='#f5f8f6', orange='#ffc46b', muted='#c2cfd2', mono='Numeral,monospace'
  const smooth=(a,b)=>{const x=Math.max(0,Math.min(1,(n-a)/(b-a)));return x*x*(3-2*x)}
  const gate=(a,b,s=8)=>smooth(a,a+s)*smooth(b,b-s)
  const point=p=>[+(p[0]*1920).toFixed(3),+(p[1]*864).toFixed(3)]
  const text=(copy,x,y,sz,weight=650,tint=ink,font='CN',kern=0,anchor='start',ita=false)=>
        '<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" style="font-family:'+font+';font-size:'+sz+'px;font-weight:'+weight+';font-style:'+(ita?'italic':'normal')+';letter-spacing:'+kern+'px;fill:'+tint+'">'+copy+'</text>'
  let out=''
  const group=(alpha,body)=>{if(alpha>.001)out+='<g opacity="'+alpha.toFixed(5)+'">'+body+'</g>'}
  function dot(x,y){
    return '<circle cx="'+x+'" cy="'+y+'" r="8.9" fill="#09131a" fill-opacity=".68" stroke="'+ink+'" stroke-width="1.9"/><circle cx="'+x+'" cy="'+y+'" r="4" fill="'+orange+'"/>'
  }
  function line(points){
    const p=points.map(a=>a.join(',')).join(' ')
    return '<polyline points="'+p+'" fill="none" stroke="#061119" stroke-opacity=".42" stroke-width="4.3" stroke-linejoin="round"/><polyline points="'+p+'" fill="none" stroke="#e3edee" stroke-opacity=".94" stroke-width="1.9" stroke-linejoin="round"/>'
  }
  function label(alpha,index,title,sub,x,y,mark,stem,right=false){
    if(alpha<.001)return
    const tag=point(mark)
    group(alpha,
      line([...stem,tag])+dot(...tag)+
      text(index,x,y-42,24,600,orange,mono,1,right?'end':'start')+
      text(title,x,y,37,700,ink,'CN',1,right?'end':'start')+
      (sub?text(sub,x,y+42,24,550,muted,'CN',.6,right?'end':'start'):''))
  }
  const ttl=smooth(36,26)+smooth(345,360)
  group(ttl,
    '<path fill="'+orange+'" d="M112 279h9l-8 23h-9zm14 0h9l-8 23h-9zm14 0h9l-8 23h-9z"/>'+
    text('OPENAI',164,301,24,600,ink,mono,2.6)+
    text('05',99,436,150,800,orange,'Pit',-1,'start',true)+
    text('GPT-5',267,433,78,800,ink,'Pit',0,'start',true)+
    text('左前轮组',104,529,64,700,ink,'CN',2)+
    text('FRONT  /  LEFT',107,581,24,600,muted,mono,2.1))
  if(n>31&&n<189){
    const lock=point(r.socket)
    label(gate(31,185,9),'01','中央锁母','',91,220,r.socket,[[95,244],[Math.max(163,lock[0]-211),244]])
    label(gate(78,187,9),'02','十辐轮圈','',91,726,r.rim,[[93,752],[297,752]])
    label(gate(102,188,9),'03','通风制动盘','',1122,766,r.band,[[1124,670],[1194,670]])
    label(gate(128,186,9),'04','六活塞卡钳','',1823,178,r.top,[[1823,202],[1633,202]],true)
  }
  if(n>210&&n<249){
    label(gate(210,249,9),'03','通风制动盘','盘径 329 毫米',91,263,r.disc,[[94,331],[309,331]])
  }
  if(n>231&&n<299){
    label(gate(231,299,11),'04','六活塞卡钳','两侧各有三只活塞',1823,422,r.screw,[[1823,499],[1540,499],[1393,646]],true)
  }
  return '<svg xmlns="http://www.w3.org/2000/svg" aria-hidden="true" viewBox="0 0 1920 864" width="100%" height="100%" style="vertical-align:top;text-rendering:geometricPrecision">'+out+'</svg>'
}
