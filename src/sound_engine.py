"""Pole 63 / Combustion, gearbox, environment and stereo field.

Engine events use an audio-rate crank clock. Two banks excite a shared
exhaust cavity through separate manifolds. Variations in pulse energy and
collector lengths supply the growl beneath the audible firing frequency.
All excitation and impulse responses are generated locally.
"""
import numpy as np
from scipy import signal, ndimage
from sound_dsp import (OUT, SR, blank, delay, ease, env, hp, idx, lp, noise, peak_eq,
                       put, rand, room, save, shape, sine, summarize, time, unit, wander)

# Cylinders, nominal shift rpm, header lengths in ms including collectors,
# strength of detached primary, amount of hiss, transmission character.
ENGINES={
  'heritage': (8,10100,[.31,.54,.37,.68,.96,.57,.22,.76],.85,.72,.57),
  'classic': (10,16300,[.72,.59,.64,.68,.69,.57,.72,.64,.63,.74],.88,.68,.62),
  'modern': (6,12200,[.38,.53,.51,.33,.61,.44],.63,1.22,.74),
  'hero': (6,13100,[.34,.47,.39,.29,.55,.39],.74,1.06,1.0),
}


def pulse_train(phase,n,runners,jitter):
    """Deposit an area-preserving impulse at each fractional firing time."""
    k=np.flatnonzero(np.diff(np.floor(phase))>0)
    crossings=k+(np.floor(phase[k+1])-phase[k])/(phase[k+1]-phase[k])
    cyl=(np.floor(phase[k+1]).astype(int)%n)
    amp=rand(.83,1.16,n)[cyl]*(1.+jitter*rand(-1.,1.,len(k)))
    offsets=SR*.001*(np.array(runners)[cyl]+rand(-.045,.045,len(k))*jitter*5.)
    position=crossings+offsets
    out=np.zeros((len(phase)+idx(.003),2))
    i=position.astype(int)
    a=position-i
    np.add.at(out,(i,cyl%2),amp*(1.-a))
    np.add.at(out,(i+1,cyl%2),amp*a)
    return out[:len(phase)]


def resonator(pulses,kind):
    """Dispersive primary and exhaust paths. Narrower bore on the heritage car."""
    t=time(.038)
    if kind=='heritage':
        f0=174
    elif kind=='classic':
        f0=321
    else:
        f0=229
    body=0
    for i in range(2):
        u=t*(1.+i*.006)
        ir=np.zeros_like(t)
        for ratio,a,damp in ((1.,.49,355),(2.24,.78,555),(3.8,1.,623),
                             (6.61,.62,952),(9.24,.36,1382),(15.46,.31,1803),
                             (22.93,.19,2276),(34.11,.15,3661)):
            ir+=sine(u*f0*ratio)*a*np.exp(-damp*t)
        ir+=.113*noise(t,615,12450)*np.exp(-1400*t)
        ir-=delay(ir,.00144+i*.00009)*.29
        ir+=delay(ir,.00334-i*.00015)*.36
        ir-=delay(ir,.00579+i*.0002)*.162
        body+=signal.oaconvolve(pulses[:,i],ir)[:len(pulses)]
    return hp(body,78)


def engine(t,kind,rpm,gas,gear=1.0,trim=1.,distance=0.):
    """Mono source at emission time. Pass *distance* from zero (close) to one (far)."""
    n,redline,runners,raw,hiss,gear_gain=ENGINES[kind]
    rpm=np.broadcast_to(rpm,t.shape)
    gas=np.broadcast_to(gas,t.shape)
    load=np.clip(rpm/redline,.12,1.35)
    # Angular jitter grows on overrun, before the clutch takes up.
    angular=(.0067+.028*(1.-gas)+.03*ease(.45,.15,load))*wander(t,74)
    angular+=.0051*wander(t,27)+.0042*wander(t,523)
    phase=np.cumsum((1.+angular)*rpm/(60.*SR))+rand()
    firing=phase*(n*.5)
    pulses=pulse_train(firing,n,runners,.152)
    exhaust=resonator(pulses,kind)
    # The two banks are easier to hear independently at low RPM. A short
    # overdriven intake follows the ignition but not the exhaust delay.
    branch=hp(lp(pulses[:,0]-.72*pulses[:,1],2830),103)
    intake=hp(lp(pulses[:,0]+pulses[:,1],1127),68)
    drive=(.45+.88*gas)*(.71+.29*load)
    body=np.tanh(drive*(exhaust*1.73+branch*11.31+intake*9.2))
    duct=unit(peak_eq(peak_eq(body,720,-2.8),2100,2.6))
    intake=unit(hp(lp(intake,518),67))
    pumping=unit(lp(hp(branch,124),1311))
    fundamental=sine(firing+.031*wander(t,1537)+.069*sine(phase))
    # A rougher half-order and oscillatory transmission bed connect the
    # fast exhaust transients with the slower moving engine block.
    lower=sine(.5*phase+.21*sine(phase*1.49)+.081*wander(t,131))
    lower+=.68*sine(phase+.063*wander(t,97))+.37*sine(1.5*phase+.19)
    lower*=1.+.264*wander(t,26)
    grit=noise(t,97,4637)
    grit*=.76+.22*fundamental+.24*sine(phase*.5+.2)+.32*wander(t,713)
    air=noise(t,1100,11210)*(.85+.25*sine(firing+.03)+.25*wander(t,681))
    trans=sine(phase*gear*5.23+.122*sine(phase*.5)+.014*wander(t,619))
    trans+=.65*sine(phase*gear*8.15+.11*sine(phase+.07))
    trans*=.42+.41*load+.34*wander(t,48)
    if kind in ('hero','modern'):
        # Spool lags throttle; no hard reset on upshifts.
        spool=ndimage.uniform_filter1d(load*gas,max(1,idx(.24)))
        turbine=np.cumsum(1060+1642*spool+19*wander(t,12))/SR
        trans+=.49*spool*(sine(turbine)+.3*sine(2.006*turbine))
    if kind=='hero':
        inv=np.cumsum(391+844*load+5.*wander(t,16))/SR
        trans+=.38*sine(2.*inv+.23*sine(inv*3.007))+.46*sine(inv)
    mix=duct*(.43+.31*gas)+.52*pumping*raw+intake*.37+lower*.36
    mix+=raw*fundamental*(.44+.22*load)
    mix+=.14*gear_gain*trans+.202*hiss*grit+.123*hiss*air
    dry=np.tanh(mix*1.16)*(.18+.82*gas)*(.56+.44*load)
    # Air absorption and a soft presence dip to keep a full grid listenable.
    dry=peak_eq(hp(dry,57),3240,-3.3,1.1)
    dry=peak_eq(dry,645,-2.6,1.05)
    if kind=='classic':
        dry=peak_eq(dry,1250,-4.6,1.08)
        dry+=.122*noise(t,125,589)*drive
    dry=lp(dry,11200)
    dry+=distance*(lp(dry,1980)-dry)
    return dry*trim


def shift(dst,when,pan,v=.15,cut=False):
    t=time(.238)
    # H-pattern throw, dog engagement and a short combustion interruption.
    x=noise(t,79,613)*np.exp(-39*t)
    x+=noise(t,820,5624)*.63*np.exp(-106*t)
    x+=sine(89*t-.631*np.exp(-137*t))*.73*np.exp(-31*t)
    x+=.36*noise(t,1468,7600)*np.exp(-21*t)*ease(.002,.019,t)
    if cut:
        x+=noise(t,81,209)*np.exp(-18*t)*.81
    put(dst,x*env(t,.0008,.02),when,v,pan)


def profile(t,points,changes=()):
    """RPM shape, gas level and dogbox cut. Values scaled to each engine type."""
    rpm=shape(t,[(a,rpm) for a,rpm,gas in points],False)
    gas=shape(t,[(a,gas) for a,rpm,gas in points])
    for c in changes:
        gas*=1.-.86*ease(c-.016,c+.003,t)*ease(c+.064,c+.019,t)
    return rpm,gas


def run(dst,kind,start,d,points,changes,vol,pan,distance=0.,attack=.087,release=.115):
    """Onboard or tracking car where the microphone and vehicle move together."""
    t=time(d)
    rpm,gas=profile(t,points,changes)
    rpm*=ENGINES[kind][1]
    p=shape(t,pan) if isinstance(pan,list) else pan
    v=shape(t,vol) if isinstance(vol,list) else vol
    y=engine(t,kind,rpm,gas,gear=rand(.93,1.07),distance=distance)
    gain=v*env(t,attack,release)
    put(dst,y,start,gain,p)
    for c in changes:
        if 0<c<d:
            a=idx(c)
            shift(dst,start+c,p[a] if np.ndim(p) else p,.448*gain[a],True)
    # Body reflections are early and narrow. Reflected sources are dim.
    put(dst,lp(delay(y,.0062),3490),start,gain*.132,-.63*p)
    put(dst,lp(delay(y,.0245),2580),start,gain*.094,-.82*p)


def passby(dst,kind,at,vol,direction=1,radius=6.,speed=80.,rev=.948,
           before=2.2,after=2.15,tilt=.0):
    """Fixed microphone and moving source. Interpolate the actual retarded
    travel time, including interaural delay, instead of a canned pitch bend.
    at = time of audible nearest approach, direction = -1 for right to left.
    """
    margin=.028
    src=time(before*1.42+after*1.12+2*margin)-before*1.42-margin
    relative=speed*src
    src_rpm=rev+.019*src+.011*ease(-.22,.37,src)+.02*wander(src,1.4)
    z=engine(src,kind,ENGINES[kind][1]*src_rpm,.943+.029*wander(src,7),
             gear=rand(.91,1.19))
    # Sidewall roar and a pressure wave as the car cuts through the air.
    z+=noise(src,247,8143)*.16+noise(src,53,295)*.179
    z+=noise(src,51,953)*.313*np.exp(-((src-.046)/.078)**2)
    z+=noise(src,2061,10134)*.163*np.exp(-((src-.034)/.183)**2)
    z+=.264*delay(lp(z,1834),.014)
    t=time(before+after)-before
    y=np.zeros((len(t),2))
    for j,k in enumerate((-1.,1.)):
        sep=relative-k*.09*direction
        dist=np.sqrt(radius**2+sep**2)
        arrival=src+(dist-radius)/343.
        # Front intake and exhaust beam have intentionally different colour.
        direct=.5+.5*relative/dist
        g=(radius/dist)**.78*(.88+.22*direct)
        pan=.85*direction*relative/dist
        color=np.clip(.135+(.91-.002*dist)*g**.39,.0,1.)
        mono=lp(z,1281)
        mono+=(z-mono)*color
        mono+=.153*direct*lp(z,3120)
        mono*=g*np.sqrt(1.+k*pan)
        y[:,j]=np.interp(t,arrival,mono)
        # Outer wall reflections cross the center later and hang longer.
        wall=np.sqrt((radius+15.)**2+sep**2)
        wall_t=src+(wall-radius)/343.
        bounce=lp(z,2170)*np.sqrt(1.-k*pan)*(radius/wall)**.67
        y[:,j]+=np.interp(t,wall_t,bounce)*.42
    p=env(t+before,.273,.442)
    put(dst,y,at-before,p*vol,tilt)


def audition():
    dst=blank(17)
    for j,kind in enumerate(('heritage','classic','hero')):
        start=j*3.5
        pts=[(0,.31,.18),(.35,.54,.92),(.9,.96,1.),(.965,.72,1.),(1.54,1.,1.),
             (1.6,.8,1.),(2.41,.98,.97),(2.47,.82,.97),(3.2,.92,.95),(3.5,.66,.36)]
        run(dst,kind,start,3.5,pts,[.9,1.54,2.41],.29,-.12+.12*j)
    passby(dst,'classic',12.25,.58,-1,5.5,77.)
    passby(dst,'modern',14.13,.53,1,5.1,78.)
    passby(dst,'hero',14.42,.65,1,4.1,87.)
    dst=room(dst,.75,.116,100,3650)
    dst*=.81/np.max(abs(dst))
    save(OUT/'engine-test.wav',dst)
    summarize('engine',dst)


if __name__=='__main__':
    audition()
