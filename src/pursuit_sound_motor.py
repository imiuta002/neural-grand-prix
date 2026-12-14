"""Continuous combustion, clutch and sequential transmissions on one race clock.

All thirteen power units run across the entire take. Synthesis is independent
of the camera so a new flight only needs a new acoustic projection.
No victory ramp or portrait slow motion applies to this reel.
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from scipy import signal,ndimage,integrate
import soundfile as sf

import race
from r2_audio import (ROOT,SR,at_level,band,body,cloud,drift,gate,level,sin,smooth,UNITS)

WORK = ROOT/"build"/"pursuit-audio"/"work"
MARGIN = 1.
LENGTH = 48
# Metres per second at the upshift limiter, ordered by transmission era.
GEARS = {11:[27.5,39.5,52.,66.,81.,93.],
         10:[26.,37.8,48.2,58.8,69.5,81.2,93.2],
         -1:[26.7,35.8,44.8,53.6,62.4,71.7,81.6,91.7]}
KINDS = {11:"V8",10:"V10",12:"V6 hybrid"}


def along(car,t):
    return np.array([race.coords(car,float(u+8.))[0] for u in t])


def envelope(t,knots):
    ab = np.asarray(knots,float)
    x,y = ab.T
    j = np.clip(np.searchsorted(x,t)-1,0,len(x)-2)
    return y[j]+(y[j+1]-y[j])*smooth(x[j],x[j+1],t)


def gearbox(car,rng):
    # Integrate the physical speed at 192 control samples per second.
    # A finite throttle and gear-change latch prevent low-speed gear hunting.
    hz = 192
    t = np.arange(-hz,int(LENGTH*hz)+1)/hz
    s = along(car,t)
    speed = ndimage.gaussian_filter1d(np.gradient(s)*hz,hz*.027)
    speed[t<=2.] = 0.
    v = np.maximum(speed,0.)
    accel = np.gradient(ndimage.gaussian_filter1d(v,.092*hz))*hz
    hero = car==12
    limits = np.asarray(GEARS.get(car,GEARS[-1]))*(1. if hero else rng.uniform(.973,1.039))
    order = 0
    lock = 2.
    ratio = np.empty_like(t)
    changes = []
    for i,(now,velocity) in enumerate(zip(t,v)):
        permitted = now>=lock and velocity>10.
        up = velocity>limits[order]*.969 and order<len(limits)-1
        down = order>0 and velocity<limits[order-1]*.885
        if permitted and (up or down):
            step = 1 if up else -1
            order += step
            lock = now+(.227 if step<0 else .246)
            changes.append((float(now),order+1,step))
        ratio[i] = velocity/limits[order]
    ratio = ndimage.gaussian_filter1d(ratio,hz*.022)
    # Tires are stationary until the lights go out. A second throttle
    # application holds the engine against the clutch, which engages at 2 s.
    pre = [(-1.,.39),(.019,.505),(.23,.619),(.55,.477),(.91,.559),
           (1.153,.683),(1.497,.611),(1.797,.753),(1.989,.748),
           (2.124,.571),(2.302,.526),(2.802,.69),(3.495,.878),(4.1,.939)]
    if not hero:
        mot = rng.uniform(.86,.999)
        pre = [(a+(rng.uniform(-.086,.086) if a<1.76 else 0.),b*mot) for a,b in pre]
    clutch = smooth(.594,.851,ratio)*smooth(2.03,3.6,t)
    before = t<changes[0][0]-.101
    ratio[before] = (envelope(t[before],pre)*(1.-clutch[before])+
                     ratio[before]*clutch[before])
    ratio = np.clip(ratio,.268,1.017)
    # Throttle rather than pitch signals braking. Downshifts blip the
    # engine while the car keeps slowing into the bend.
    gas = .744+.197*np.tanh(.41*accel)
    gas += .075*smooth(61.,83.,v)
    gas -= .32*smooth(-1.3,-8.2,accel)
    opening = envelope(t,[(-1.,.34),(.26,.68),(.59,.28),(.99,.601),(1.21,.73),
                       (1.546,.363),(1.799,.858),(1.968,.763),(2.06,.966)])
    gas = np.where(t<2.06,opening,gas)
    gas += .041*drift(t,rng,9.)+.036*drift(t,rng,2.2)
    for mark,_,step in changes:
        u = t-mark
        if step>0:
            gas *= 1.-.907*np.exp(-((u+.002)/.027)**2)
            ratio += .015*np.exp(-((u+.051)/.033)**2)
        else:
            gas += .72*np.exp(-((u-.024)/.056)**2)
            gas *= 1.-.62*np.exp(-((u+.043)/.025)**2)
            ratio += .037*np.exp(-((u-.048)/.046)**2)
    gas = np.clip(gas,.089,1.007)
    ratio += .0024*drift(t,rng,13.)+.00087*drift(t,rng,73.)
    return t,v,ratio,gas,changes


def control(car,seed):
    rng = np.random.default_rng(seed)
    n,redline,runner = UNITS.get(car,UNITS[-1])
    tc,speed,ratio,gas,changes = gearbox(car,rng)
    ts = np.arange(-2048,48*2048+1)/2048.
    load = np.interp(ts,tc,gas)
    # The clock is shared across every working block, including the
    # fractional valve delays and all of the picture's viewpoint changes.
    rpm = np.interp(ts,tc,ratio)*redline
    jitter = (.0081+.0179*(1.-load))*drift(ts,rng,74)+.0051*drift(ts,rng,33)
    jitter += .0043*drift(ts,rng,490.)
    phase = integrate.cumulative_trapezoid(rpm*(1.+jitter)/60.,dx=1./2048.,initial=0.)+rng.random()
    spool = ndimage.gaussian_filter1d(rpm/redline*load,2048*.083)
    inverter = integrate.cumulative_trapezoid(382.+849.*rpm/redline+6.*drift(ts,rng,15.),
                                            dx=1./2048.,initial=0.)
    turbine = integrate.cumulative_trapezoid(1081.+1545.*spool,dx=1./2048.,initial=0.)
    cylinders = rng.uniform(.83,1.153,n)
    lengths = np.array(runner)*rng.uniform(.945,1.062,n)
    marks = [dict(seconds=round(now,6),gear=gear,direction="up" if step>0 else "down",
             speed_mps=round(float(np.interp(now,tc,speed)),3)) for now,gear,step in changes]
    return dict(tc=tc,ts=ts,phase=phase,rpm=rpm,load=load,cylinders=cylinders,
                n=n,redline=redline,lengths=lengths,turbine=turbine,inverter=inverter,
                changes=changes,marks=marks)


def crank(x,car,perf,rng):
    # Open both banks into differently tuned collectors. The timing is
    # continuous to sub-sample accuracy rather than reset at each gear.
    ts = perf["ts"]
    n = perf["n"]
    ph = np.interp(x,ts,perf["phase"])
    rpm = np.interp(x,ts,perf["rpm"])/perf["redline"]
    load = np.interp(x,ts,perf["load"])
    firing = ph*(n*.5)
    k = np.flatnonzero(np.diff(np.floor(firing))>0)
    fire = np.floor(firing[k+1]).astype(int)
    j = fire%n
    fractional = k+(fire-firing[k])/(firing[k+1]-firing[k])
    fractional += SR*.001*(perf["lengths"][j]+rng.uniform(-.041,.041,len(j)))
    i = fractional.astype(int)
    pulse = perf["cylinders"][j]*rng.uniform(.842,1.179,len(k))
    banks = np.zeros((len(x)+SR//100,2))
    np.add.at(banks,(i,j%2),pulse*(1.-(fractional-i)))
    np.add.at(banks,(i+1,j%2),pulse*(fractional-i))
    banks = banks[:len(x)]
    f0 = {11:169.,10:312.,12:228.}.get(car,211.+3.93*car)
    t = np.arange(round(.033*SR))/SR
    exhaust = np.zeros_like(x)
    for bank in (0,1):
        response = np.zeros_like(t)
        for m,g,d in ((1.,.53,322),(2.221,.82,449),(3.8,1.,604),
                      (6.62,.627,944),(9.3,.412,1281),(14.92,.273,1688),
                      (22.9,.184,2128),(32.1,.133,3021)):
            response += g*sin(t*f0*m*(1.+.006*bank))*np.exp(-t*d)
        for dt,amp in ((.00142+.00011*bank,-.31),(.00339-.00012*bank,.37),(.0056,-.17)):
            delay = round(SR*dt)
            response[delay:] += amp*response[:-delay]
        exhaust += signal.oaconvolve(banks[:,bank],response)[:len(x)]
    branch = band(banks[:,0]-.71*banks[:,1],103,2782)
    intake = band(banks.mean(axis=1),68,1114)
    gas = (.49+.85*load)*(.73+.27*rpm)
    core = np.tanh(gas*(1.78*band(exhaust,78,11024)+11.1*branch+17.3*intake))
    duct = core-.235*body(core,720,1.16)+.351*body(core,2040,1.05)
    upper = sin(firing+.028*drift(x,rng,1467)+.069*sin(ph))
    lower = sin(.5*ph+.184*sin(ph*1.46)+.082*drift(x,rng,141))
    lower += .674*sin(ph+.066*drift(x,rng,92))+.38*sin(1.5*ph+.19)
    lower *= 1.+.264*drift(x,rng,28.)
    grit = cloud(x,rng,98,4634)*(.773+.242*upper+.224*sin(.5*ph+.16)+.32*drift(x,rng,726))
    air = cloud(x,rng,1104,11116)*(.84+.241*sin(firing)+.27*drift(x,rng,651))
    box = sin(ph*(5.171+.009*car)+.106*sin(.5*ph)+.016*drift(x,rng,531))
    box += .658*sin(ph*(8.04+.011*car)+.12*sin(ph+.017))
    box *= .45+.39*rpm+.311*drift(x,rng,47.)
    if n==6:
        turbine = np.interp(x,ts,perf["turbine"])
        box += .38*load*(sin(turbine)+.28*sin(2.006*turbine))
    if car==12:
        inverter = np.interp(x,ts,perf["inverter"])
        box += .345*sin(2.*inverter+.213*sin(inverter*3.007))+.39*sin(inverter)
    # Keep each aspect in absolute volts across working blocks.
    richness = .86 if n!=6 else .744 if car==12 else .64
    voice = duct*(.961+.68*load)+7.57*richness*band(branch,120,1398)
    voice += band(intake,0,506)*8.3+.366*lower+richness*(.41+.23*rpm)*upper
    voice += (.144 if car==12 else .102)*box
    voice += (1. if n==6 else .684)*(.228*grit+.138*air)
    y = np.tanh(voice*1.19)*(.297+.703*load)*(.612+.388*rpm)
    y = band(y,58,10364)
    y -= .287*body(y,665.,1.047)+.351*body(y,3238.,1.163)
    if car==10:
        y -= .381*body(y,1294.,1.106)
    return y


def gear_events(y,perf,rng):
    for sec,gear,step in perf["changes"]:
        a = round((sec+MARGIN)*SR)
        t = np.arange(round(.198*SR))/SR
        tap = cloud(t,rng,76,571)*np.exp(-41.*t)
        tap += .648*cloud(t,rng,801,4988)*np.exp(-93.*t)
        tap += .678*sin(88.*t-.592*np.exp(-117.*t))*np.exp(-34.*t)
        tap += .32*cloud(t,rng,1457,7889)*np.exp(-25.*t)*smooth(.002,.019,t)
        if step<0:
            tap += .391*cloud(t,rng,81,238)*np.exp(-17.*t)
        stop = min(len(y),a+len(t))
        y[a:stop] += (.45 if step<0 else .359)*(tap*gate(t,.001,.042))[:stop-a]
    return y


def generate(car):
    seed = 6301100+car*971
    perf = control(car,seed)
    destination = np.zeros(round((LENGTH+MARGIN)*SR),dtype="float32")
    step = 5*SR
    # Raised-cosine handles overlap, but the crank and the transmission
    # never restart. Bound transient memory even during a full re-render.
    wing = round(.089*SR)
    for block,start in enumerate(range(0,len(destination),step)):
        end = min(start+step,len(destination))
        a,b = max(0,start-wing),min(len(destination),end+wing)
        t = np.arange(a,b)/SR-MARGIN
        y = crank(t,car,perf,np.random.default_rng(seed+block+50))
        if a:
            w = np.linspace(0.,1.,wing*2)
            y[:len(w)] *= .5-.5*np.cos(w*np.pi)
        if b<len(destination):
            y[-wing*2:] *= .5+.5*np.cos(np.linspace(0.,np.pi,wing*2))
        destination[a:b] += y
    y = gear_events(destination,perf,np.random.default_rng(seed+244))
    report = dict(index=car,name=race.CARS[car]["name"],number=race.CARS[car]["number"],
                  family=KINDS.get(car,"V6"),shifts=perf["marks"],
                  rpm_max=round(float(perf["rpm"].max())),raw_rms_db=level(y))
    return y,report


def build(folder,only=None):
    folder.mkdir(parents=True,exist_ok=True)
    cars = [12]+list(range(11,-1,-1)) if only is None else only
    meta = []
    for i in cars:
        data,report = generate(i)
        sf.write(folder/f"motor-{i:02}.wav",data,SR,subtype="FLOAT")
        meta.append(report)
        print(report["name"],report["raw_rms_db"],len(report["shifts"]),"shifts",flush=True)
    if only is None:
        (folder/"motors.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
    return meta


if __name__=="__main__":
    build(WORK)
