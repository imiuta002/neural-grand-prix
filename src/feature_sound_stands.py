"""The two trackside grandstands at the last overtake and finish.

All excitations are synthesized. Individual open vowels are made from a
glottal pulse, breath and moving pitch through a resonant passage. No words,
performance samples or speaker models are used.
"""
import numpy as np
from scipy import signal
from sound_dsp import SR,idx,blank,time,sine,ease,shape,env,noise,rand,put,room,hp,lp,unit
from feature_sound_timeline import LEAD,STRIPE,CARD,reset

RATE=SR//4


def voice(f0,seconds,high):
    n=round(seconds*RATE)
    z=np.arange(n)/RATE
    def gusts(rate):
        k=int(rate*seconds)+2
        return np.interp(z,np.linspace(0,seconds,k),rand(-1.,1.,k))
    # Breath opens into an upward glissando. The larynx drops on the release.
    half=seconds*rand(.19,.62)
    swell=ease(-.04,half,z)
    reach=rand(.23,.731) if high else rand(.19,.53)
    release=ease(.892*half,seconds,z)
    pitch=f0*(.82+swell*reach+release*rand(-.42,-.117))
    pitch*=1.+.024*sine(z*rand(4.,8.)+rand())+.052*gusts(12.)+.027*gusts(116.)
    p=np.cumsum(pitch)/RATE+rand()
    # Approximate a glottal derivative with separate opening and closure.
    a=p%1.
    g=np.sin(2.*np.pi*(a+.108*sine(a+.27)))
    g+=.493*sine(2.*p+.287)+.33*sine(3.*p+.582)+.257*sine(4.*p+.861)
    g+=.154*sine(5.*p+.176)+.125*sine(6.*p+.469)
    g+=rand(-1.,1.,n)*rand(.27,.83)
    # Different spectators form a wide spread of open A, O and U vowels.
    vowel=rand()
    if high:
        f=(rand(440.,822.),rand(926.,1321.),rand(2010.,3100.))
    elif vowel<.69:
        f=(rand(583.,881.),rand(1070.,1450.),rand(2050.,2564.))
    else:
        f=(rand(369.,605.),rand(756.,1101.),rand(2340.,2860.))
    y=np.zeros(n)
    for fc,amp,q in zip(f,(1.1,.69,.275),(4.,5.1,6.8)):
        b,a=signal.iirpeak(fc,q,fs=RATE)
        y+=amp*signal.lfilter(b,a,g)
    amp=env(z,min(seconds*.31,rand(.042,.221)),seconds*rand(.286,.526))
    amp*=1.+.176*gusts(16.)+.137*gusts(42.)
    return unit(y)*amp


def section(sec,count):
    # Spatially dispersed groups overlap, with stadium reflections arriving
    # later from the opposite side. The density peaks at the first reaction.
    stems=np.zeros((round(RATE*sec),2),dtype=np.float32)
    for j in range(count):
        high=j%7 in (0,1)
        dt=rand(.47,1.67) if high else rand(.39,1.51)
        start=(sec-dt)*(rand()**1.38)
        f0=rand(346.,603.) if high else rand(161.,411.)
        x=voice(f0,dt,high)
        pan=rand(-.957,.957)
        level=rand(.51,1.07)*(.78 if high else 1.)
        i=round(start*RATE)
        n=min(len(stems)-i,len(x))
        stems[i:i+n,0]+=x[:n]*level*np.sqrt(1.-pan)
        stems[i:i+n,1]+=x[:n]*level*np.sqrt(1.+pan)
    full=signal.resample_poly(stems,4,1,axis=0)
    t=time(sec)
    assert len(t)==len(full)
    z=hp(full,161.)
    # Short gliding whistles are less dense at the first group of stands.
    for side,start,dt,base,gain in [(-.68,.301,.341,1721.,.186),(.57,.416,.693,1911.,.161),
                      (-.83,1.304,.467,1537.,.168),(.93,2.274,.521,1937.,.208),
                      (.47,2.967,.367,1467.,.115)]:
        s=time(dt)
        trend=ease(.0,dt*.37,s)*ease(dt,dt*.61,s)
        phase=np.cumsum((base+284*trend+61.*sine(s*4.23+rand()))*(1.+.013*sine(31.*s)))/SR
        whistle=sine(phase+.038*sine(phase*.69))+.172*sine(phase*2.023)
        whistle*=env(s,.058,.128)*(.7+.26*sine(s*21.+rand()))
        put(z,whistle,start*sec/3.9,gain*np.sqrt(count/6.),side)
    return unit(z)*env(t,.167,.891)[:,None]


def burst():
    reset(632089)
    start=LEAD-.174
    end=CARD+.377
    track=blank(end-start)
    before=section(5.42,153)
    after=section(3.84,241)
    put(track,before,.0,.078)
    put(track,after,STRIPE-start-.246,.131)
    for j in range(29):
        # Small groups of asynchronous applause, richer beneath the podium.
        pan=rand(-.967,.967)
        when=STRIPE-start+rand(-.05,1.477)
        delay=rand(.161,.291)
        for k in range(int(rand(3.,9.))):
            q=time(rand(.078,.151))
            pulse=noise(q,877,5690)*np.exp(-q*rand(45.,104.))
            pulse+=noise(q,516,1129)*np.exp(-q*101.)*.47
            put(track,pulse*env(q,.0017,.014),when,rand(.009,.036),pan)
            when+=delay*rand(.907,1.091)
    track=room(track,1.37,.301,157,4550,.041)
    return start,lp(track,9257.).astype('float32')


def reinforce(air):
    start,track=burst()
    u=np.arange(len(track))/SR+start
    carry=shape(u,[(start,1.),(LEAD+.327,.639),(STRIPE-.463,.577),
                   (STRIPE-.022,.844),(STRIPE+.256,.551),
                   (STRIPE+1.453,.518),(CARD+.068,1.)])
    i=idx(start)
    air[i:i+len(track)]*=carry[:,None]
    put(air,track,start)
