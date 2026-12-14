"""Build a self-contained GPU package from the production meshes and original telemetry."""
import json,gzip,base64,struct,io,sys,math
from pathlib import Path
from PIL import Image
import numpy as np
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
B=ROOT/'build'
D=B/'trackview'
sys.path.insert(0,str(ROOT/'src'))
from race import CARS,PASS
from route import road
def packed(x):return json.dumps(x,separators=(',',':'),ensure_ascii=False).encode()
def block(key,header,body):
    meta=packed(header);meta+=b' '*(-len(meta)%4)
    data=gzip.compress(struct.pack('<I',len(meta))+meta+body,compresslevel=4,mtime=0)
    print(key,len(body),len(data),flush=True)
    (D/f'{key}.gz').write_bytes(data)
def textures():
    s=np.load(D/'sky.npy').astype('f4')
    s=.41*np.power(np.maximum(s,0),1.12)
    s=s*(1.87*s+.137)/(s*(1.87*s+.71)+.261)
    im=Image.fromarray(np.rint(255*np.clip(s,0,1)**.45454).astype('u1'))
    im.save(D/'sky.jpg',quality=94,subsampling=0)
    for key in ('patina','aggregate'):
        im=Image.open(ROOT/'assets/circuit'/f'{key}.png')
        im.thumbnail((1536,2304),Image.Resampling.LANCZOS)
        im.save(D/f'{key}.jpg',quality=89,subsampling=0)
def stage():
    d=np.load(D/'stage.npz');v=d['v'];tris=d['t']
    xyz=v['xyz']; center=xyz[tris].mean(axis=1)
    # Depth-distant hills are a separate pass to preserve precision on the grid.
    a=v['col'][tris[:,0],3]
    m=np.where((a<=7)&(a>0),1,np.where((a>=20)&(a<=22),2,0))
    grid=np.floor(center[:,:2]/52).astype('i4')
    key=np.where(m==0,grid[:,0]*1000+grid[:,1],1000000*m)
    order=np.argsort(key,kind='stable')
    keys,first,count=np.unique(key[order],return_index=True,return_counts=True)
    t=tris[order]
    chunks=[]
    for k,p,n in zip(keys,first,count):
        q=xyz[t[p:p+n].reshape(-1)]
        low=q.min(0);high=q.max(0);mid=(low+high)*.5
        radius=float(np.linalg.norm(high-mid))
        chunks.append([int(m[order[p]]),int(p*3),int(n*3),*(round(float(a),2) for a in mid),round(radius+.1,2)])
    block('stage',dict(offset=v.nbytes,chunks=chunks),v.tobytes()+t.tobytes())
def prepareCar(no):
    p=B/'garage-data'/no
    data=p.with_suffix('.bin').read_bytes()
    meta=json.loads(p.with_suffix('.json').read_text())
    typ=np.dtype([('xyz','<f4',3),('normal','<i2',3),('m','u1'),('ao','u1',2),('pad','u1',3)])
    v=np.frombuffer(data[:meta['offset']],typ);t=np.frombuffer(data[meta['offset']:],'<u4').reshape(-1,3)
    out=[t];base=0;length=t.size
    for j,a in enumerate(meta['actors']):
        seg=t[a['first']//3:(a['first']+a['count'])//3]
        xyz=v['xyz'][base:base+a['vertices']]
        # Collapse the geometry in screen-sized spatial cells on distant cars.
        quant=np.rint(xyz/(.041 if not j else .028)).astype('<i4')
        keys=(quant[:,0]+256)*1024**2+(quant[:,1]+256)*1024+quant[:,2]+256
        _,index,mapping=np.unique(keys,return_index=True,return_inverse=True)
        lod=(index[mapping[seg-base]]+base).astype('<u4')
        x,y,z=lod.T;lod=lod[(x!=y)&(x!=z)&(y!=z)]
        if j and '-wheel' not in a['code']:lod=lod[:0]
        a['lFirst']=length;a['lCount']=lod.size
        out.append(lod);base+=a['vertices'];length+=lod.size
    assert base==len(v)
    block('car-'+no,meta,v.tobytes()+np.concatenate(out).tobytes())
def line():
    raw=np.fromfile(D/'poses.bin','<f4').reshape(13,2880,22)
    clock=json.loads((B/'pursuit-print/clock.json').read_text())
    for i,car in enumerate(clock['cars']):
        name=CARS[i]['name']
        thumb=Image.open(B/'cartest_grid'/(name+'.png'))
        thumb.thumbnail((256,76),Image.Resampling.LANCZOS)
        data=io.BytesIO();thumb.save(data,format='WEBP',quality=88)
        car.update(model=CARS[i]['model'],img='data:image/webp;base64,'+base64.b64encode(data.getvalue()).decode(),vintage=name=='GPT-3')
    for i,t in enumerate(PASS):
        f=round(60*(t-8))
        diff=raw[i,:,18]-raw[-1,:,18]
        assert np.all(diff[:f]>0) and diff[f]==0 and np.all(diff[f+1:]<0)
    pts=np.array([road(f)[:2] for f in range(0,2700,6)])
    mn=pts.min(0);ext=pts.max(0)-mn
    route=(pts-mn)/ext.max()*190
    def flip(arr):return np.stack([arr[...,1],arr[...,0]],axis=-1)
    rec=dict(cars=clock['cars'],events=clock['events'],route=flip(route).round(2).tolist(),origin=mn.tolist(),scale=float(190/ext.max()),size=flip(route).max(0).round(3).tolist())
    (D/'entries.json').write_bytes(packed(rec))
    block('poses',{},raw.tobytes())
if __name__=='__main__':
    run=sys.argv[1:]
    if not run or 'line' in run:line()
    if not run or 'textures' in run:textures()
    if not run or 'cars' in run:
        for c in CARS:prepareCar(c['number'].zfill(2))
    if not run or 'stage' in run:stage()
