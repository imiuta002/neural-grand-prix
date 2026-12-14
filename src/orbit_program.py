"""Offline, stand-alone 3D browser viewer for the LF wheel."""
from pathlib import Path
import base64,json,hashlib,argparse
from finish import HERE,BUILD,OUT
D=BUILD/'orbit'
WHOLE='05号·轮组检视.html'
def page(test=False):
    key='test'if test else 'geometry'
    raw=(D/(key+'.bin')).read_bytes()
    report=json.loads((D/(key+'-check.json')).read_text())
    assert report['sha256']==hashlib.sha256(raw).hexdigest() and report['triangles']==73666
    design=HERE/'design'
    title=(design/'director.html').read_text().split('<div class="logo">',1)[1].split('</div>',1)[0]
    code=(HERE/'src/orbit.js').read_text()
    for kind,f in [('WHEEL','orbit'),('FLOOR','orbit-floor')]:
        shaders=(HERE/'src'/(f+'.glsl')).read_text().split('//@@FRAGMENT@@')
        assert len(shaders)==2
        code=code.replace('@@'+kind+'@@',','.join(json.dumps(s) for s in shaders))
    doc=(design/'orbit.html').read_text().replace('@@CODE@@',code).replace('@@POSES@@',(D/(key+'.json')).read_text())
    doc=doc.replace('@@BIN@@',base64.b64encode(raw).decode()).replace('@@LOGO@@',title)
    for k in ('race','num','body'):
        doc=doc.replace('@@'+k+'@@','data:font/woff2;base64,'+base64.b64encode((HERE/'broadcastfinal/fonts'/(k+'.woff2')).read_bytes()).decode())
    assert '@@'not in doc
    return doc
def deliver(folder):
    folder.mkdir(parents=True,exist_ok=True)
    dst=folder/WHOLE
    tmp=folder/('.'+WHOLE+'.tmp')
    tmp.write_text(page())
    tmp.replace(dst)
    print('WHEEL',dst,dst.stat().st_size)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=OUT)
    deliver(p.parse_args().out)
