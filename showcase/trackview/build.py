"""Assemble standalone 3D viewer. All runtime assets are embedded in the page."""
from pathlib import Path
import json,base64
S=Path(__file__).resolve().parent
ROOT=S.parents[1];D=ROOT/'build'/'trackview'
def read(p):return (S/p).read_text()
def b64(file):return base64.b64encode(file.read_bytes()).decode('ascii')
def packed(data):return json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
def main():
    carV,carF=(ROOT/'src/garage-car.glsl').read_text().split('//@@FRAGMENT@@')
    carV=carV.replace('uniform vec4 pose;', 'uniform vec4 pose;\nuniform float steer;')
    carV=carV.replace('L=p;', 'float sa=sin(steer),ca=cos(steer);spin=mat3(ca,sa,0,-sa,ca,0,0,0,1)*spin;\n  L=p;')
    carV=carV.replace('const float farZ=180.;','const float farZ=5700.;')
    carF=carF.replace('uniform float night;', 'uniform float night;\nuniform vec3 sunLocal;\nuniform float hot;')
    carF=carF.replace('vec3 key=normalize(axis*.66+up*1.02-rightv*.79+vec3(0,0,.29));','vec3 key=normalize(axis*.51+up*1.05-rightv*.67+vec3(0,0,.41));')
    carF=carF.replace('float edge=pow(1.-nv,3.88)', 'rgb+=shine(n,V,nv,base,f0,metal,rough,sunLocal,vec3(2.29,1.18,.54))*shade;\n  if(kind==1)rgb+=vec3(2.65,.219,.037)*hot*shade;\n  float edge=pow(1.-nv,3.88)')
    carF=carF.replace('color=vec4(film(rgb*.753)+(dither-.5)*.004,1.);','vec3 coatColor=film(rgb*vec3(.692,.729,.776))+(dither-.5)*.004;\n  float mist=1.-exp(-max(0.,length(camera-P)-16.)*.0039);\n  color=vec4(mix(coatColor,vec3(.403,.546,.653),.78*mist),1.);')
    programs=dict(car=[carV,carF],scene=[read('scene.vert'),read('scene.frag')],road=[read('scene.vert'),read('tarmac.frag')])
    for x in ('sky','shadow','wake'):
        programs[x]=read(x+'.glsl').split('//@@FRAGMENT@@')
    data=json.loads((D/'entries.json').read_text())
    html=read('index.html')
    html=html.replace('@@CSS@@',read('app.css')).replace('@@APP@@',read('app.js'))
    html=html.replace('@@PROGRAMS@@',packed(programs)).replace('@@RACE@@',packed(data))
    for name in ('race','num','body'):
        html=html.replace('@@'+name+'@@','data:font/woff2;base64,'+b64(ROOT/'broadcastfinal/fonts'/(name+'.woff2')))
    boxes=[]
    for file in sorted(D.glob('*.gz')):
        boxes.append('<script type="application/octet-stream" id="blob-'+file.stem+'">'+b64(file)+'</script>')
    for name in ('sky','aggregate','patina'):
        boxes.append('<img id="tex-'+name+'" alt="" hidden src="data:image/jpeg;base64,'+b64(D/(name+'.jpg'))+'">')
    html=html.replace('@@MUSIC@@','data:audio/mp4;base64,'+b64(D/'score.m4a')).replace('@@PAYLOAD@@','\n'.join(boxes))
    assert '@@' not in html
    file=D/'自由机位.html'
    tmp=D/'html.pending';tmp.write_text(html);tmp.replace(file)
    print(file,round(file.stat().st_size/1e6,2),'MB')
if __name__=='__main__':main()
