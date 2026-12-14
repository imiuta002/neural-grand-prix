/** Reproduce every directed transition of the offline showroom at preset
 * focal lengths. No animation timings, paths or lens equations duplicated.
 * Only pure function bodies from our local renderer run in this test. */
import {readFileSync as read,writeFileSync as write,mkdirSync} from 'node:fs'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const root='build/garage-data',out='build/garage'
mkdirSync(out,{recursive:true})
const src=read('src/garage.js','utf8')
function segment(a,b){
 const i=src.indexOf(a),j=src.indexOf(b,i)
 assert(i>=0&&j>i);return src.slice(i,j)
}
const optics=new Function('canvas','stage','model','current',[
  '"use strict";',
  'const invalidate=()=>{},legend=()=>{},reduce={matches:false};',
  'let shot=null,tween=null,lift=0,latch=0;',
  segment('const clamp=', 'const reduce='),
  segment('function wheelPose','function parts'),
  segment('const axisAt','function stopMotion'),
  segment('function transition','function legend'),
  segment('function advanceLens','function tick'),
  'return (a,b,mm,steps,buffer,i)=>{',
  'lift=latch=a===3?1:0;',
  'shot=preset(a,mm);latch=b===3?1:0;transition(preset(b,mm),1000);',
  'for(let frame=0;frame<=steps;frame++){',
  '  if(frame)advanceLens(1000/steps);',
  '  const v=makeView();',
  '  const record=[...v.eye,...v.axis,v.nearZ,...wheelPose(model.wheel)];',
  '  for(const x of record)buffer[i++]=x;',
  '}',
  'return i;}'
].join('\n'))
const grid=JSON.parse(read('assets/grid.json','utf8'))
const settings=[[380,450],[616,358],[1366,608],[1254,520],[1440,800],[330,290]]
const profiles=process.env.LIMIT?[settings[0],settings[2]]:settings
const lenses=[35,58,110],steps=+process.env.STEPS||42
const report={profiles,lenses,steps,channels:11,cases:[],cars:[]}
for(const [w,h]of profiles)for(const mm of lenses)for(let a=0;a<7;a++)for(let b=0;b<7;b++)if(a!==b){
 report.cases.push([w,h,mm,a,b])
}
for(const entry of grid){
 const id=entry.number.padStart(2,'0')
 if(process.env.LIMIT&&!process.env.LIMIT.split(',').includes(id))continue
 const raw=read(join(root,id+'.bin'))
 const meta=JSON.parse(read(join(root,id+'.json'),'utf8'))
 const view=new DataView(raw.buffer,raw.byteOffset,meta.offset)
 const launch=new Function('meta','view',segment('  meta.parts=','  const points=[];').replace('meta.hue=color(tint[current.id]);','')+
    '  const points=[];let start=0;'+segment('  for(const g of meta.actors){','  return meta;'))
 launch(meta,view)
 let dst=new Float32Array(report.cases.length*(steps+1)*report.channels)
 let i=0
 const rigs=new Map()
 for(const [width,height,mm,a,b]of report.cases){
   const key=width+'/'+height
   if(!rigs.has(key))rigs.set(key,optics({width,height},{clientWidth:width,clientHeight:height},meta,entry))
   i=rigs.get(key)(a,b,mm,steps,dst,i)
 }
 assert.equal(i,dst.length)
 assert(dst.every(Number.isFinite))
 report.cars.push(id)
 write(out+'/path-'+id+'.bin',new Uint8Array(dst.buffer))
 console.log('DOLLY',id,report.cases.length,'paths',i/report.channels,'positions')
}
write(out+'/path-tests.json',JSON.stringify(report))
