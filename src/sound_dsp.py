"""Small offline DSP toolkit for the Pole 63 soundtrack. All timing is in seconds."""
from pathlib import Path
import os
import shutil
import subprocess
import json
import numpy as np
from scipy import signal, ndimage
import soundfile as sf

SR = 48000
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'build'/'audio'
OUT.mkdir(parents=True, exist_ok=True)
CACHE = OUT/'cache'
CACHE.mkdir(exist_ok=True)
FF = os.environ.get('FFMPEG', shutil.which('ffmpeg'))
TAU = 2*np.pi
rng = np.random.default_rng(630031)
rand = rng.uniform


def idx(t):
    return round(SR*t)


def time(t):
    return np.arange(idx(t))/SR


def sine(q):
    return np.sin(TAU*q)


def freq(n):
    return 440*2**((n-69)/12)


def lin(db):
    return np.power(10., np.asarray(db)/20.)


def db(x):
    return 20*np.log10(np.maximum(x,1e-13))


def rms(x,axis=None):
    return np.sqrt(np.maximum(np.mean(x*x,axis=axis),0.))


def unit(x):
    return x/max(rms(x),1e-12)


def ease(a,b,t):
    x=np.clip((t-a)/(b-a),0.,1.)
    return x*x*(3.-2.*x)


def env(t,attack=.004,release=.07):
    return ease(0,attack,t)*ease(t[-1],t[-1]-release,t)


def shape(t,breakpoints,soft=True):
    """Hold outside the range. Interpolate without overshooting inside it."""
    points=np.array(breakpoints)
    if len(points)==1:
        return np.full_like(t, points[0,1])
    assert np.all(np.diff(points[:,0])>0), points
    if not soft:
        return np.interp(t,*points.T)
    x=np.empty_like(t)
    first=np.searchsorted(t,points[0,0])
    x[:first]=points[0,1]
    for (a,va),(b,vb) in zip(points,points[1:]):
        last=np.searchsorted(t,b)
        x[first:last]=va+(vb-va)*ease(a,b,t[first:last])
        first=last
    x[first:]=points[-1,1]
    return x


def filt(x,band,mode='bandpass',order=2):
    return signal.sosfilt(signal.butter(order,band,btype=mode,fs=SR,output='sos'),x,axis=0)


def hp(x,band,order=2):
    return filt(x,band,'highpass',order)


def lp(x,band,order=2):
    return filt(x,band,'lowpass',order)


def peak_eq(x,f,boost,q=1.):
    g=10**(boost/40)
    a=np.sin(TAU*f/SR)/(2*q)
    w=-2*np.cos(TAU*f/SR)
    return signal.lfilter([1+a*g,w,1-a*g],[1+a/g,w,1-a/g],x,axis=0)


def noise(t,lo,hi,order=2):
    return unit(filt(rng.standard_normal(len(t)),[lo,hi],order=order))


def wander(t,rate):
    """Continuous random curve with unit range and no resonant peaks."""
    n=int(np.ceil((t[-1]-t[0])*rate))+2
    return np.interp(t,np.arange(n)/rate+t[0],rand(-1,1,n))


def blank(d):
    return np.zeros((idx(d),2),np.float32)


def put(dst,x,start=0.,gain=1.,pan=0.):
    """Center gain 1 per channel, hard pans +3 dB on the outside channel."""
    a=idx(start)
    i=max(0,-a)
    j=min(len(x),len(dst)-a)
    if i>=j:
        return
    y=x[i:j]
    p=pan[i:j] if np.ndim(pan) else pan
    g=gain[i:j] if np.ndim(gain) else gain
    if np.ndim(y)==1:
        l=r=y*g
    else:
        l=y[:,0]*g
        r=y[:,1]*g
    dst[a+i:a+j,0]+=l*np.sqrt(np.maximum(0.,1.-p))
    dst[a+i:a+j,1]+=r*np.sqrt(np.maximum(0.,1.+p))


def delay(x,sec):
    n=idx(sec)
    if n==0:
        return x
    y=np.zeros_like(x)
    if n>0:
        y[n:]=x[:-n]
    else:
        y[:n]=x[-n:]
    return y


def room(x,dur,amt,lo=140,hi=6500,pre=.021,reflect=1.):
    """Diffuse early lateral reflections, with shorter decays for the air band."""
    t=time(dur)
    out=np.array(x,copy=True)
    for side in (0,1):
        y=x[:,side]*.66+x[:,1-side]*.34
        ir=noise(t,lo,hi)*np.exp(-6.3*t/dur)
        ir+=.31*noise(t,hi,13400)*np.exp(-15.4*t/dur)
        ir*=ease(pre,pre+.082,t)
        ir/=np.linalg.norm(ir)+1e-12
        for sec,v in ((.008,.42),(.023,.33),(.041,-.278),(.085,.19),(.114,.14)):
            n=idx(pre+sec+rand(-.004,.004))
            if 0<n<len(ir):
                ir[n]+=v*reflect
        out[:,side]+=signal.oaconvolve(y,ir)[:len(y)]*amt
    return out


def save(path,x,subtype='FLOAT'):
    assert np.isfinite(x).all(),path
    if subtype!='FLOAT':
        assert np.max(np.abs(x))<1.,(path,np.max(np.abs(x)))
    sf.write(path,x,SR,subtype=subtype)


def read(path):
    x,sr=sf.read(path,dtype='float32',always_2d=True)
    assert sr==SR,path
    return x


def measure(path):
    """FFmpeg's oversampled EBU measurement, no gain is applied to the file."""
    command=[FF,'-hide_banner','-nostats','-i',str(path),'-af',
             'loudnorm=I=-15:TP=-1.7:LRA=11:print_format=json','-f','null','-']
    log=subprocess.run(command,check=True,capture_output=True,text=True).stderr
    m=json.loads(log[log.rfind('{'):log.rfind('}')+1])
    return {k.removeprefix('input_'):float(v) for k,v in m.items() if k.startswith('input_')}


def follow(x,sec):
    p=np.mean(x*x,axis=1) if x.ndim>1 else x*x
    return np.sqrt(np.maximum(0.,ndimage.uniform_filter1d(p,idx(sec))))


def limit(x,peak=.79):
    look=ndimage.maximum_filter1d(np.max(np.abs(x),axis=1),idx(.032))
    env=np.minimum(1.,peak/np.maximum(look,1e-10))
    gain=ndimage.uniform_filter1d(env,idx(.027))
    return x*gain[:,None],gain


def summarize(name,x):
    duration=len(x)/SR
    windows=round(duration/2.)
    levels=[round(float(db(rms(s))),1) for s in np.array_split(x,windows)]
    print(name, 'RMS', round(float(db(rms(x))),2), 'peak',round(float(db(np.max(np.abs(x)))),2),
          'L/R correlation',round(float(np.corrcoef(x.T)[0,1]),2),'levels',levels,flush=True)
