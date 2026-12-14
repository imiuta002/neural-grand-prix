"""An offline, single-HTML timing tower for the native 60p flight."""
from pathlib import Path
import json,math,sys,base64,argparse,os,hashlib
from pursuit_master import D,PAGE,RUSH,NAME,OUT,BUILD,TOTAL,FPS,inspect
from race import coords,kph,road,angle,H,PASS,CARS,LENGTH
from embedded_media import embed
ROOT=Path(__file__).resolve().parents[1]
def add_data(file,kind):
    return 'data:'+kind+';base64,'+base64.b64encode(Path(file).read_bytes()).decode()
def specification(check=True):
    path=BUILD/'pursuit-visibility/pursuit-hfr-60fps-full-frames.json'
    shots=json.loads(path.read_text())['frames']
    pose={r['frame']:r for r in shots}
    if check:assert set(range(1,TOTAL+1))<=set(pose)
    track=[]
    # Compress coordinates to millimetres and hundredths of a degree.
    # No perspective data is read from pixels. The plan is drawn in the
    # centre line's straightened station/offset system at the car's location.
    rows=[];events=[]
    for i in range(0,2700,6):
        a,b,_=road(i)
        track.append([round(b,3),round(a,3)])
    for f in range(1,TOTAL+1):
        t=8+(f-1)/FPS
        now=pose[f]
        assert abs(t-now['time'])<1e-6
        s,x=coords(H,t)
        assert abs(s-now['s'])<.005 and abs(x-now['x'])<.005
        a=angle(s);ux,uy=math.sin(a),math.cos(a)
        rx,ry,_=road(s)
        ex,ey,ez=now['eye']
        w,qx,qy,qz=now['q']
        look_x=-2*(qx*qz+w*qy);look_y=-2*(qy*qz-w*qx)
        look_s=look_x*ux+look_y*uy;look_x=look_x*uy-look_y*ux
        row=[round(s*1000),round(kph(t)),round(ez*100),round(now['mm']*10),
             round(((ex-rx)*ux+(ey-ry)*uy)*1000),round(((ex-rx)*uy-(ey-ry)*ux)*1000),
             round(math.degrees(math.atan2(look_x,look_s))*100)]
        ranking=[]
        for i in range(len(CARS)):
            d,dx=coords(i,t)
            b1,x1=coords(i,t-.012);b2,x2=coords(i,t+.012)
            yaw=math.atan2(x2-x1,b2-b1) if t>=10.12 else 0.
            row.extend((round((d-s)*1000),round(dx*1000),round(math.degrees(yaw)*100)))
            ranking.append((round((d-s)*1000),i))
        pos=sorted(range(13),key=lambda i:-ranking[i][0]).index(H)+1
        assert pos==13-sum(t>p for p in PASS),(f,pos,[r[0] for r in ranking])
        if f>1 and row[-1]!=rows[-1][-1]:assert abs(row[-1]-rows[-1][-1])<900
        rows.append(row)
    assert [rows[k-1][7]for k in (2580,2581,2582)]==[round((coords(0,51+j/60)[0]-coords(12,51+j/60)[0])*1000)for j in (-1,0,1)]
    assert rows[2580][7]==0 and rows[2581][7]<0
    for i in reversed(range(12)):
        n=round((PASS[i]-8)*60)+1
        assert rows[n-1][7+3*i]==0 and rows[n-2][7+3*i]>0 and rows[n][7+3*i]<0
        events.append([n,i])
    cars=[]
    for i,c in enumerate(CARS):
        label=c['name']
        ink=['#ff7c38','#618aff','#ff6276','#d3e0ef','#47c9ff','#b597ff','#cce939','#bcc4c9','#659aff','#ddb45e','#ff4c36','#78bf97','#5bffd2'][i]
        cars.append(dict(no=c['number'].zfill(2),ink=ink,name=label,team=c['brand'],match=121 if i==12 else round((PASS[i]-8)*60)+1))
    return dict(cars=cars,rows=rows,road=track,events=events,rate=FPS,length=TOTAL)
def extract():
    source=(OUT/PAGE).read_bytes()
    tag=b'id="local-picture-data" data-length="'
    assert source.count(tag)==1, 'Expected one built-in HD flight'
    length=source.index(tag)+len(tag)
    start=source.index(b'">',length)
    end=source.index(b'</script>',start+2)
    content=base64.b64decode(memoryview(source)[start+2:end],validate=True)
    assert len(content)==int(source[length:start]) and content[4:8]==b'ftyp'
    sha=hashlib.sha256(content).hexdigest()
    assert sha==json.loads((D/'probe-hd.json').read_text())['sha256']
    if RUSH.exists():
        assert hashlib.sha256(RUSH.read_bytes()).hexdigest()==sha, 'Different working copy in the timing folder'
    else:
        tmp=D/'timing-restored.mp4'
        tmp.write_bytes(content);inspect(tmp,True);tmp.replace(RUSH)
    print('RESTORED',RUSH,len(content),sha)

def build(out=OUT,proof=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    fn=D/'timing-preview.mp4' if proof else RUSH
    if not proof:inspect(fn,True)
    spec=specification()
    from match_time import maps
    spec['match']=maps()
    (D/'clock.json').write_text(json.dumps(spec,separators=(',',':'),ensure_ascii=False))
    for c in spec['cars']:
        c['src']=add_data(BUILD/('plan-cars/'+c['name']+'.png'),'image/png')
    template=(ROOT/'design/pursuit.html').read_text()
    shared=(ROOT/'design/director.html').read_text()
    logo=shared.split('<div class="logo">',1)[1].split('</div>',1)[0]
    template=template.replace('@@LOGO@@',logo)
    for key in ['race','num','body']:
        template=template.replace('@@'+key+'@@',add_data(ROOT/'broadcastfinal/fonts'/f'{key}.woff2','font/woff2'))
    template=template.replace('@@MATCH@@',(ROOT/'design/match.html').read_text())
    template=template.replace('@@CSS@@',(ROOT/'design/pursuit.css').read_text()+'\n'+(ROOT/'design/match.css').read_text())
    code=(ROOT/'src/pursuit.js').read_text().replace('/* @paired */',(ROOT/'src/match.js').read_text())
    template=template.replace('@@SCRIPT@@',code)
    template=template.replace('@@DATA@@',json.dumps(spec,separators=(',',':'),ensure_ascii=False))
    template=template.replace('@@FILE@@',NAME)
    html=embed(template,fn)
    assert '@@'not in html
    tmp=out/('.'+PAGE+'.tmp')
    tmp.write_text(html);tmp.replace(out/PAGE)
    print('TIMING',out/PAGE,len(html),len(spec['rows']),'frames')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--proof',action='store_true')
    p.add_argument('--out',type=Path)
    p.add_argument('--data',action='store_true')
    p.add_argument('--extract',action='store_true',help='Recover the 60p HD copy embedded in the delivered page')
    args=p.parse_args()
    if args.extract:
        extract();sys.exit()
    if args.data:
        s=specification();print(len(s['rows']),s['events'],s['rows'][2580][:10]);sys.exit()
    build(args.out or (D/'proof'if args.proof else OUT),args.proof)
