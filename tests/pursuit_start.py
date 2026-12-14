"""Read the actual pixels of the signal bridge and start grid from the moving camera.
Run from the project root. Each car is tracked in world coordinates for the first
2.6 seconds, including the 0.6 s following lights out.
"""
from pathlib import Path
import sys,os,json,subprocess as sp,numpy as np
from scipy.spatial.transform import Rotation
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from race import CARS,position,heading
from route import road
from finish import BUILD,OUT,FF
from pursuit_master import NAME,RUSH,FPS
from pursuit_run import path
LAST=156
frames=json.loads((BUILD/'pursuit-visibility/pursuit-hfr-60fps-full-frames.json').read_text())['frames']
def project(n,pts,width):
    d=frames[n]
    assert n==d['frame'] and abs(d['time']-8-(n-1)/60)<.0001
    q=Rotation.from_quat(np.roll(d['q'],-1))
    uv=q.inv().apply(np.asarray(pts)-np.asarray(d['eye']))
    shift=d['shift_y']
    assert d['shift_x']==0
    assert np.all(uv[:,2]<0)
    return ((uv[:,:2]/(-uv[:,2:3]))*np.array([1,-1])*(d['mm']/36.)+[.5,.225+shift])*width
lamps=[road(11.921,.74*(j-2.),5.85)for j in range(5)]
ground=np.stack(np.meshgrid(np.linspace(-.76,.76,15),np.linspace(-1.98,1.98,33),[.39,.49]),-1).reshape(-1,3)
def blocks(n,w):
    t=frames[n]['time']
    cars=[]
    for i in range(13):
        box=Rotation.from_euler('z',-heading(i,t)).apply(ground)+np.array(position(i,t))
        cars.append(box)
    return project(n,np.concatenate(cars),w).reshape(13,-1,2)
def measure(n,image):
    h,w,_=image.shape
    lamp_xy=project(n,lamps,w)
    red=[]
    for x,y in np.floor(lamp_xy).astype(int):
        r=round(5*w/3840)
        a=image[max(y-r,0):max(y+r+1,0),x-r:x+r+1].astype(np.int16)
        rr=a[:,:,0]-np.maximum(a[:,:,1],a[:,:,2])
        red.append(int((rr>53).sum()))
    pts=blocks(n,w).astype(int)
    assert pts[:,:,0].min()>=0 and pts[:,:,1].min()>=0 and pts[:,:,0].max()<w and pts[:,:,1].max()<h
    rgb=image[pts[:,:,1],pts[:,:,0]]
    luma=rgb@np.array([.2126,.7152,.0722])
    return lamp_xy,red,luma.mean(axis=1),np.quantile(luma,.85,axis=1)
if __name__=='__main__' and '--sample' in sys.argv:
    for n in [1,10,25,26,32,65,66,100,118,119,120,121,122,130,156]:
        if not path(n).exists():continue
        with Image.open(path(n))as pic:
            xy,r,l,a=measure(n,np.asarray(pic))
        print(n,xy[2].round(1),r,l.round(1)[[0,1,5,9,11,12]],flush=True)

def source(mode):
    if mode=='raw':
        for n in range(1,LAST+1):
            with Image.open(path(n))as pic:yield np.asarray(pic)
        return
    w=3840 if mode=='4k' else 1920
    h=round(w*.45)
    film=OUT/NAME if mode=='4k' else RUSH
    size=h*w*3
    cmd=[FF,'-v','error','-xerror','-nostdin','-threads','5','-filter_threads','3',
         '-i',str(film),'-an','-dn','-sn','-frames:v',str(LAST),'-vf',
         'scale=in_range=tv:in_color_matrix=bt709:out_range=full:flags=bilinear,format=rgb24',
         '-pix_fmt','rgb24','-f','rawvideo','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as proc:
        for n in range(LAST):
            data=proc.stdout.read(size)
            assert len(data)==size
            yield np.frombuffer(data,np.uint8).reshape(h,w,3)
        assert proc.stdout.read()==b'' and proc.wait()==0
def flash(data):
    # Average brightness of each tracked body region in three consecutive exposures,
    # minus the line between adjacent samples. Camera translation cancels at first order.
    v=np.asarray(data)
    deviation=v[1:-1]-.5*(v[:-2]+v[2:])
    common=np.median(deviation,axis=1)
    near=slice(115-2,128-1)
    bad=np.argmax(np.abs(deviation))
    n,ix=np.unravel_index(bad,deviation.shape)
    return dict(single=round(float(abs(deviation[n,ix])),3),number=CARS[ix]['number'],frame=int(n)+2,
               peak_grid=round(float(np.abs(common).max()),3),
               lights_out_grid=round(float(np.abs(common[near]).max()),3),
               lights_out_single=round(float(np.abs(deviation[near]).max()),3),
               coincident=int((np.abs(deviation)>5.).sum(axis=1).max()))
def check(mode):
    reds=[];lumas=[];bright=[];lines=[];cuts=[]
    for n,image in enumerate(source(mode),1):
        h,w,_=image.shape
        xy,red,luma,high=measure(n,image)
        reds.append(red);lumas.append(luma);bright.append(high)
        lines.append(float(xy[:,1].min()))
        r=sum(t>=(10 if w==1920 else 36) for t in red)
        if not cuts or r!=cuts[-1][1]:cuts.append([n,r])
    assert len(lumas)==LAST
    assert np.shape(lumas)==(LAST,13) and len(lines)==LAST
    target=np.zeros((LAST,5),bool)
    for i,n in enumerate([1,1,1,26,66]):target[n-1:120,i]=True
    light_min=int(np.min(np.asarray(reds)[target]));dark_max=int(np.max(np.asarray(reds)[~target]))
    result=dict(name=mode,width=w,frames=LAST,tracked_cars=len(CARS),observations=LAST*13,
      min_height_px=round(min(lines),3),minimum_lit_pixels=light_min,maximum_unlit_pixels=dark_max,
      changes=cuts,before=reds[119],after=reds[120],exposure=flash(lumas),highlights=flash(bright))
    print(mode,result,flush=True)
    assert cuts==[[1,3],[26,4],[66,5],[121,0]] and light_min>dark_max+3
    assert min(lines)>.03*w and lumas[120][12]>65
    assert result['exposure']['peak_grid']<3 and result['exposure']['lights_out_grid']<2.8
    assert result['exposure']['coincident']<4 and result['exposure']['single']<12.
    return result
if __name__=='__main__' and '--sample' not in sys.argv:
    raw='--raw' in sys.argv
    published='--published' in sys.argv
    reports=[check(m)for m in (['raw']if raw else ['4k','hd']if published else ['raw','4k','hd'])]
    if not published:
        info=BUILD/'pursuit-print'/('start-raw.json'if raw else'start.json')
        info.write_text(json.dumps(reports,indent=2,ensure_ascii=False))
    print('PASS five lights, thirteen tracked cars and first 36 exposures after release')
