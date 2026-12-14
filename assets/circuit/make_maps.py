"""Rebuild seamless packed surface maps for the Neural GP track. No photos."""
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter, distance_transform_edt
from PIL import Image

out = Path(__file__).resolve().parent
rng = np.random.default_rng(63310)
def field(h,w,ny,nx):
    grid = rng.standard_normal((ny,nx), dtype=np.float32)
    y,x=np.mgrid[0:h,0:w].astype(np.float32)
    return map_coordinates(grid,(y*(ny/h),x*(nx/w)),order=3,mode='grid-wrap')

def clamp(array):
    return np.clip(array,0.,1.)

def save(name,*bands):
    a = np.rint(255*clamp(np.stack(bands,axis=-1))).astype('uint8')
    Image.fromarray(a).save(out/name,compress_level=3)
    print(out/name, np.mean(a,axis=(0,1)), np.std(a,axis=(0,1)),flush=True)

def grain():
    # Each texel covers 2.64 mm at 1:1. Compact crushed stone embedded in bitumen.
    h=w=2048
    pebble = rng.random((h,w),dtype='float32')>.946
    expanded=np.pad(pebble,12,mode='wrap')
    dist,idx = distance_transform_edt(~expanded,return_indices=True)
    crop=(slice(12,-12),slice(12,-12))
    dist=dist[crop].astype('float32')
    iy,ix=idx[0][crop]-12,idx[1][crop]-12
    def stones(): return rng.random((h,w),dtype='float32')[iy%h,ix%w]
    silica = stones()**2
    quartz = stones()>.962
    height = stones()
    size = .74 + 1.73*stones()
    noise = rng.standard_normal((h,w),dtype='float32')
    bumps = clamp((size-dist)*1.3+.51)
    bumps = gaussian_filter(bumps,.4,mode='wrap')
    texture = field(h,w,751,751)*.35 + field(h,w,247,247)*.23
    compress = field(h,w,59,59)*.47+field(h,w,16,16)*.25+field(h,w,183,183)*.35
    white = clamp(.48 + .049*compress+.069*texture+.071*noise+bumps*(.42*silica-.126+.34*quartz))
    normal = clamp(.34+.11*compress+.15*texture+.073*noise+bumps*(.28+.21*height))
    gloss = clamp(.58+.07*compress+.101*noise-bumps*(.085+.24*silica))
    # Small fractures in the bitumen
    for i in range(9):
        y,x=rng.uniform(0,w,2)
        a=rng.uniform(0,6.28)
        for _ in range(rng.integers(50,221)):
            a+=rng.normal(0,.31)
            dy,dx=np.sin(a),np.cos(a)
            for _ in range(4):
                y+=dy*.9
                x+=dx*.9
                j=(round(y)%h,round(x)%w)
                normal[j]*=.42
                white[j]*=.79
    save('aggregate.png',white,normal,gloss)

def patina():
    # 18 m × 90 m, road-local coordinates. The smoother tyre runs reflect more sky.
    h,w=4096,1536
    cloud = field(h,w,21,6)*.6+field(h,w,63,16)*.44+field(h,w,196,48)*.255+field(h,w,571,140)*.16
    cloud += field(h,w,1143,292)*.087+field(h,w,1493,521)*.036
    y,x=np.mgrid[0:h,0:w].astype(np.float32)
    x=(x/w-.5)*18
    y=y/h*90
    streaks = field(h,w,4,396)*.29+field(h,w,13,180)*.46+field(h,w,26,58)*.49
    streaks += field(h,w,94,79)*.16+field(h,w,245,296)*.085
    wear=np.zeros_like(cloud)
    for i in range(92):
        center = rng.normal(0,2.2)
        if i<30: center = rng.choice([-1.,1.])*rng.normal(3,.38)
        length = rng.uniform(.03,.38)
        pos=rng.uniform(0,1)
        wmark=rng.uniform(.105,.213)
        sway=rng.uniform(-.82,.82)
        sy=(y[:,0:1]/90-pos+.5)%1.-.5
        fade=clamp((length-abs(sy))/(.25*length))
        line=center+np.sin(sy*6.283)*sway
        for side in (-.81,.81):
            d=abs((x-line-side)/wmark)
            wear+=clamp((1.-d)*4.)*(.88+.12*np.cos(19*d))*fade*rng.uniform(.08,.40)
    spots = field(h,w,86,42)
    marbles = (rng.random((h,w),dtype='float32')<(.00033+.018*clamp((np.abs(x)-4.8+spots*.35)/2.5)**2)).astype('float32')
    marbles=clamp(2.7*gaussian_filter(marbles,(.77,.52),mode='wrap'))
    # Drained tyre channels interrupt the larger pools of standing water.
    # Longitudinal application seams and scattered fractures in the wet top coat.
    rubble = field(h,w,702,420)
    mapped = field(h,w,99,380)
    fine = field(h,w,1521,663)
    for line in (-5.72,-1.3,4.72):
        d=(x-line-.015*mapped-.007*rubble)/.037
        wear+=clamp(.85-abs(d))*(.72+.22*fine)
    for line in (-5.6,-2.7,.8,4.4):
        center=line+.64*np.sin(y[:,0:1]/90*2*np.pi+rng.uniform(0,6.283))
        where=rng.uniform(0,1)
        span=rng.uniform(.2,.6)
        f=clamp((span-abs((y[:,0:1]/90-where+.5)%1.-.5))/.085)
        for offset in (-.81,.81):
            d=abs((x-center-offset)/.175)
            wear+=clamp((1.-d)*8.+.19*rubble)*(.8+.15*np.cos(17*d))*f*(1.55+.44*fine+.22*mapped)
    burnout=clamp(1.-np.exp(-.77*wear))
    dune = .45*cloud+.24*streaks+.24*spots+.13*rubble+.11*fine+.09*mapped
    wet = clamp(.42+1.28*dune-.31*burnout-.25*marbles)
    color = .81+.116*streaks+.069*cloud-.50*burnout-.47*marbles+.064*mapped
    save('patina.png',wet,color,burnout)
if __name__=='__main__':
    grain()
    patina()
