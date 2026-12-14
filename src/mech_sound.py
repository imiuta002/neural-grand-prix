"""Original studio mix. Six opening bars into the two-bar coda of 破风.
The sound of the lock, carrier and bearing is generated at 48 kHz."""
from math import pi
from pathlib import Path
import json,hashlib
import numpy as np
from scipy.ndimage import maximum_filter1d,uniform_filter1d
import soundfile as sf
from sound_dsp import SR,idx,env,sine,time,noise,ease,lp,hp,put,room,unit,lin,rand,rms
from sprint import stem_stats
from finish import BUILD
D=BUILD/'mechanics';D.mkdir(exist_ok=True,parents=True)
L=375;S=L*2000
def stamp(n):return (n-1)/24
def beat():
    file=BUILD/'audiofinal/music.wav'
    src,sr=sf.read(file)
    assert sr==SR and src.shape==(6182000,2)
    cut=idx(6*240/123);src0=idx(64*240/123)
    src1=src0-cut
    score=src[:S].copy()
    end=src[src1:src1+S]
    tail=np.zeros_like(score);tail[:len(end)]=end
    # Switch into the final chord on its actual sample, retaining the swell.
    t=np.arange(S);g=ease(cut-5600,cut-15,t)[:,None]
    score=score*(1.-g)**.62+tail*.749*g**.62
    return score,dict(asset='破风 · Late Apex',bpm=123,assembly=[0,cut],return_at=src0,
                      samples=S,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
def mechanisms():
    fx=np.zeros((S,2),dtype=np.float64);log=[]
    def one(name,n,x,vol,p):
        put(fx,x,stamp(n),lin(vol),p)
        log.append((name,round(n,4),round(vol,3)))
    def hit(n,p,g,metal=1.):
        t=time(.485);v=0.
        for f,amp,l in [(161,1.,49),(291,.79,37),(586,.35,28),(1214,.27,36),(2490,.26,45),(3705,.14,30),(7467,.075,67)]:
            v+=sine((f*metal*rand(.992,1.008))*t)*amp*np.exp(-l*t)
        v+=.64*noise(t,760,13200)*np.exp(-172*t)+.17*noise(t,150,3600)*np.exp(-70*t)
        v+=.69*np.exp(-38*t)*sine(67*t+2.48*(1-np.exp(-23.*t)))
        one('metal stop',n,v*env(t,.00074,.10),g,p)
    def spool(start,end,p0,p1,g,pitch):
        t=time(stamp(end)-stamp(start));u=t/t[-1]
        rise=ease(0.,.20,u);fall=ease(1.,.72,u)
        v=rise*fall;envl=env(t,.041,.087)
        vel=31+v*(134+13*sine(.5*u));ph=np.cumsum(vel*pitch)/SR
        whine=.18*sine(ph)+.083*sine(3.61*ph)+.039*sine(8*ph+.13*sine(ph*2.))
        steps=np.maximum(0.,sine(.239*ph))**7
        hiss=noise(t,600,4750)*(.055+.19*steps)
        x=(hiss+whine+.055*noise(t,95,560))*envl*(.22+.78*v)
        one('nut',start,x,g,p0+(p1-p0)*u)
        for i in range(10):
            z=.044+.79*i/10
            hit(start+(end-start)*z,p0*(1-z)+p1*z,g-10+2*sinenv(z),1.61)
    def sinenv(u):return np.sin(np.pi*u)
    def air(start,end,p0,p1,g,bass=1.,scale=1.):
        t=time(stamp(end)-stamp(start));u=t/t[-1]
        spread=sinenv(u)**2
        phase=np.cumsum((35+pitch(u))*scale)/SR
        x=bass*(.46*noise(t,54,183)+.58*sine(phase))+.13*noise(t,280,1580)+.053*noise(t,1800,8230)
        x+=.09*sine(phase*7.06)+.046*sine(phase*7.85)
        one('air',start,x*spread,g,p0+(p1-p0)*ease(0,1,u))
    def pitch(u):return 26.*(1.-u)+8.*np.cos(2.*pi*u)
    hit(27.83,-.05,-20.5)
    spool(29.5,59.,-.08,-.21,-19.5,1.03)
    hit(58.1,-.22,-23.7,.9)
    air(41.,85.,-.06,-.39,-30.6,.61,1.42)
    air(62.,120.,-.04,-.54,-27.9,.97)
    hit(114,-.43,-28,1.5)
    air(106.,154.,.28,.66,-29.6,.44,1.87)
    hit(148.,.60,-23.2,.82)
    # Quiet spin on the display spindle. The bearing bed follows the camera.
    t=time(stamp(290)-stamp(169));u=t/t[-1];spin=sinenv(u)**2
    phi=np.cumsum(2.*spin/t[-1])/SR
    metal=noise(t,1670,9110)*(.26+.085*sine(96.*phi)+.12*sine(10.*phi))
    film=.45*noise(t,196,976)+.21*sine(217*t+8*sine(.24*t))
    one('bearing',169.,(metal+film)*spin,-34.6,.4-.78*ease(.18,.53,u))
    air(177.,223.,.33,-.31,-32.,.79,1.1)
    air(218.,267.,.55,.12,-29.5,.56,1.44)
    hit(261.6,.19,-19.7,.74);hit(262.9,.2,-26.5,1.42)
    t=time(1.15);h=sine(np.cumsum(1213+121.*ease(1,.18,t))/SR)+.28*noise(t,810,3110)
    one('pad',252.,h*env(t,.36,.57),-39.,-.17)
    air(282.,329.,-.6,.13,-26.,1.05,1.07)
    hit(335.,-.2,-19.7,.69);hit(335.89,-.12,-24.6,.92)
    spool(335.,364.,-.31,-.03,-20.3,1.09)
    hit(361.1,-.068,-18.2,1.04);hit(362.4,.085,-26.1,1.36)
    fx=room(fx,.51,.165,lo=193,hi=8100,pre=.012)
    fx=hp(fx,26,order=2)
    return fx,log
def build():
    score,report=beat()
    fx,items=mechanisms()
    t=np.arange(S)/SR
    fade=env(t,.012,.084)[:,None]
    total=(score+fx)*fade
    path=D/'studio.wav'
    def limited(x):
        amp=maximum_filter1d(np.abs(x).max(axis=1),1981)
        gain=uniform_filter1d(np.minimum(1.,.739/np.maximum(amp,1.e-6)),1311)
        return x*gain[:,None]
    sf.write(path,limited(total),SR,subtype='PCM_24')
    g=lin(-14.8-stem_stats(path)['i'])
    mix=limited(total*g)
    sf.write(path,mix,SR,subtype='PCM_24')
    meter=stem_stats(path)
    report.update(cues=items,master=meter,fx_gain=float(g),rms_fx=float(rms(fx)),rms_score=float(rms(score)))
    assert mix.shape==(S,2) and np.isfinite(mix).all()
    assert -15.5<meter['i']<-14 and meter['tp']<-1.55
    assert all(rms(mix[i:i+4800])>.001 for i in range(0,S-4800,4800))
    (D/'studio-mix.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('MASTER',meter,len(items),'cues',report['rms_fx'],report['rms_score'])
if __name__=='__main__':build()
