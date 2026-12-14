"""Offline garage. Car meshes are independently gzip-compressed so a browser
only has to allocate a GPU buffer for the car that is being inspected."""
import argparse,json,base64,hashlib,gzip,io,re,struct
from pathlib import Path
from PIL import Image
from finish import HERE,BUILD,OUT

SRC=BUILD/'garage-data'
WORK=BUILD/'garage'
NAME='13车·围场车库.html'
ORDER=('03','04','05','41','47','54','40','09','31','14','24','52','63')
def digest(data):
    return hashlib.sha256(data).hexdigest()
def compact(item):
    return json.dumps(item,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
def b64(data):
    return base64.b64encode(data).decode('ascii')
def read(p):
    return json.loads(p.read_text())
def thumb(name):
    with Image.open(BUILD/'cartest_grid'/(name+'.png')) as im:
        assert im.mode=='RGBA'
        im.thumbnail((368,98),Image.Resampling.LANCZOS)
        data=io.BytesIO()
        im.save(data,'WEBP',method=4,quality=88)
        return 'data:image/webp;base64,'+b64(data.getvalue())
def parse_page(page):
    payloads={}
    matches=re.finditer(rb'<script type="application/octet-stream" id="car-([0-9][0-9])">([A-Za-z0-9+/=]+)</script>',page)
    for match in matches:
        key=match[1].decode('ascii')
        decoded=gzip.decompress(base64.b64decode(match[2],validate=True))
        size=struct.unpack('<I',decoded[:4])[0]
        meta=decoded[4:4+size]
        geo=decoded[4+size:]
        assert key not in payloads and json.loads(meta)['offset']>0
        payloads[key]=(meta,geo)
    return payloads
def inspect(meta,raw):
    fields=json.loads(meta)
    assert fields['offset']==fields['totalVertices']*24 and len(raw)==fields['offset']+12*fields['triangles']
    assert len(fields['actors'])==13 and len(fields['materials'])<=80
    assert sum(a['count'] for a in fields['actors'])==3*fields['triangles']
    return dict(mesh=digest(raw),spec=digest(meta),triangles=fields['triangles'],materials=len(fields['materials']),vertices=fields['totalVertices'],samples=fields['samples'])
def audit(path,rebuild=False):
    blocks=parse_page(path.read_bytes())
    assert tuple(blocks)==ORDER
    proof=read(WORK/'inventory.json')
    assert digest(path.read_bytes())==proof['page']
    if rebuild:SRC.mkdir(exist_ok=True,parents=True)
    for k,(meta,raw) in blocks.items():
        assert proof['cars'][k]==inspect(meta,raw)
        if rebuild:
            for suffix,blob in [('.json',meta),('.bin',raw)]:
                file=SRC/(k+suffix)
                if file.exists():
                    if blob!=file.read_bytes():raise FileExistsError('Separate modified data: '+str(file))
                else:file.write_bytes(blob)
    return proof
def build(folder,proof=False):
    WORK.mkdir(exist_ok=True,parents=True)
    folder.mkdir(exist_ok=True,parents=True)
    grid={c['number'].zfill(2):c for c in read(HERE/'assets/grid.json')}
    assert set(grid)==set(ORDER)
    cars=[]
    data=[]
    inventory={}
    for number in ORDER:
        car=grid[number]
        source=SRC
        if proof and not (source/(number+'.bin')).is_file():source=SRC/'preview'
        available=(source/(number+'.bin')).is_file() and (source/(number+'.json')).is_file()
        if available:
            meta=(source/(number+'.json')).read_bytes()
            raw=(source/(number+'.bin')).read_bytes()
            slot=inspect(meta,raw)
            inventory[number]=slot
            packed=gzip.compress(struct.pack('<I',len(meta))+meta+raw,compresslevel=1 if proof else 6,mtime=0)
            data.append('<script type="application/octet-stream" id="car-'+number+'">'+b64(packed)+'</script>')
        elif not proof:
            raise FileNotFoundError(str(number)+'.bin')
        cars.append(dict(id=number,title=car['name'],model=car['model'],era=car['era'],brand=car['brand'],
            color=car['color'],accent=car['accent'],ready=available,img=thumb(car['name'])))
    assert '63' in inventory or proof
    design=HERE/'design'
    logo=(design/'director.html').read_text().split('<div class="logo">',1)[1].split('</div>',1)[0]
    doc=(design/'garage.html').read_text()
    code=(HERE/'src/garage.js').read_text()
    for name in ('car','floor','shadow'):
        shaders=(HERE/('src/garage-'+name+'.glsl')).read_text().split('//@@FRAGMENT@@')
        assert len(shaders)==2
        code=code.replace('@@'+name.upper()+'@@',','.join(compact(s) for s in shaders))
    doc=doc.replace('@@LOGO@@',logo).replace('@@CARS@@',compact(cars)).replace('@@CODE@@',code)
    for k in ('race','num','body'):
        doc=doc.replace('@@'+k+'@@','data:font/woff2;base64,'+b64((HERE/'broadcastfinal/fonts'/(k+'.woff2')).read_bytes()))
    doc=doc.replace('@@DATA@@','\n'.join(data))
    assert '@@' not in doc
    page=doc.encode('utf-8')
    dest=folder/NAME
    tmp=folder/('.'+NAME+'.pending')
    tmp.write_bytes(page)
    report=dict(page=digest(page),cars=inventory)
    (WORK/('preview.json' if proof else 'inventory.json')).write_text(json.dumps(report,indent=2))
    if not proof:audit(tmp)
    tmp.replace(dest)
    print('GARAGE',len(inventory),round(len(page)/1e6,2),'MB',dest)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path)
    ap.add_argument('--proof',action='store_true')
    ap.add_argument('--extract',action='store_true')
    ap.add_argument('--verify',action='store_true')
    a=ap.parse_args()
    dest=a.out or (WORK if a.proof else OUT)
    if a.verify or a.extract:
        record=audit(dest/NAME,a.extract)
        print('GARAGE checked',len(record['cars']))
    else:build(dest,a.proof)
