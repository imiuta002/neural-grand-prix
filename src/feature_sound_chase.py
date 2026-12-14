"""Continuous engines and racing air between the last portrait and clear track.

The three camera angles share one crank clock, road speed and tire contact
profile. Only camera distance and stereo position change across the cuts.
The released music already contains the approved bus compression. Perform
this precision conform in 24-bit stem space after mastering that music.
"""
import numpy as np

import film
from race import H,kph,coords
from feature_sound_timeline import CHASE,CLEAR,LEVEL,FPS,SPF,LEAD,N,reset
from sound_dsp import (SR,idx,ease,sine,db,rms,shape,noise,wander,lp,hp,
                       peak_eq,room,delay,follow,put)
from sound_engine import engine
from feature_sound_fx import titanium,turbine_wake

B24=1<<23
START=CHASE*SPF
END=CLEAR*SPF
RANGE=slice(START,END)
LENGTH=END-START
T=LENGTH/SR
P=(LEVEL-CHASE)/FPS
FIRST=(2751-CHASE)/FPS
SECOND=(2787-CHASE)/FPS
assert (START,END,LENGTH)==(5418000,5810000,392000)
assert (CHASE/FPS+P)==LEAD


def telemetry():
    # Interpolate the race simulation at 96 updates/s. Pitch comes from the
    # cars' wheel speeds, never the rate of the photographic time warp.
    frame=np.linspace(CHASE,CLEAR,(CLEAR-CHASE)*4+1)
    source=film.race_clock(frame)/FPS
    assert abs(source[(LEVEL-CHASE)*4]-51.)<1e-10
    t=np.arange(LENGTH)/SR
    def scan(data):
        return np.interp(t,(frame-CHASE)/FPS,data)
    speed=scan([kph(s) for s in source])
    other=scan([(coords(0,s+.01)[0]-coords(0,s-.01)[0])*180. for s in source])
    gap=scan([coords(H,s)[0]-coords(0,s)[0] for s in source])
    assert np.min(np.diff(speed))>=-1e-5 and abs(gap[idx(P)])<.001
    # Camera follows the leading end of the two-car group. The cars move
    # left across the frame. White starts on the right, then crosses through
    # center as its front axle draws ahead of the orange car.
    separation=shape(t,[(0.,.467),(FIRST-.11,.482),(FIRST+.219,.327),
                 (SECOND-.103,.351),(SECOND+.246,.517),(P-.569,.643),
                 (P+.522,.558),(T-.425,.479),(T,.294)])
    hero_pan=-separation*np.tanh(gap/2.251)
    other_pan=-hero_pan*(1.+.247*ease(P,P+.994,t))
    return t,speed,other,gap,hero_pan,other_pan


def exhaust(t,kind,firing,gas,levels,pan,air):
    # No reset of the angular integrator when the camera switches.
    rotor=engine(t,kind,firing*20.,gas,gear=.974 if kind=='hero' else 1.061,
                  distance=air)
    rotor=peak_eq(peak_eq(rotor,173.,1.36,1.22),573.,-2.81,1.02)
    rotor=peak_eq(rotor,3221.,-1.1,1.25)
    rotor+=.132*delay(lp(rotor,3994.),.00673 if kind=='hero' else .00891)
    level=shape(t,levels)
    # Preserve the compression pulses while controlling only the body.
    amp=np.maximum(follow(rotor,.161),.01)
    pressure=level*(1.+.023*wander(t,7.)+.017*wander(t,22.))
    y=rotor*pressure/amp
    x=np.zeros((LENGTH,2),np.float32)
    put(x,y,0.,1.,pan)
    put(x,delay(lp(y,2239.),.0383),0.,.118,-.837*pan)
    return x


def machines(t,v,w,gap,hero_pan,other_pan):
    a=FIRST
    b=SECOND
    # The white car reaches the top of its gear close to the end of the
    # sequence. Only the original upshift in clean air follows it.
    rpm=v*2.208
    challenger=w*2.027
    throttle=.928+.065*ease(.1,P,t)+.007*wander(t,7.)
    orange=.926+.035*ease(.0,b,t)-.238*ease(.0,4.39,gap)
    far=ease(a-.131,a+.269,t)*ease(b+.236,b-.143,t)
    hero=exhaust(t,'hero',rpm,throttle,
        [(0.,.063),(.721,.064),(a-.067,.067),(a+.23,.066),
         (b-.165,.073),(b+.257,.081),(4.211,.083),(5.701,.086),
         (P,.089),(P+.42,.095),(P+1.14,.099),(T,.101)],
         hero_pan,.123+.172*far)
    claude=exhaust(t,'modern',challenger,orange,
        [(0.,.075),(.36,.076),(a-.19,.073),(a+.198,.068),
         (b-.124,.065),(b+.257,.064),(4.321,.061),(5.25,.059),
         (P,.057),(P+.491,.037),(P+1.123,.024),(T,.013)],
         other_pan,.174+.163*far+.284*ease(.24,4.86,gap))
    x=room(hero+claude,.461,.062,132,4323,.017)
    return hp(x,43.).astype('float32'),rpm,challenger


def air_field(t,v,w,gap,hero_pan,other_pan):
    x=np.zeros((LENGTH,2),np.float32)
    # Tire contact, fast broadband slipstream and a low pressure membrane
    # travel continuously beneath all three views. Perspective changes have
    # longer handles than the image cuts.
    ratio=v/v[0]
    motion=.67*ratio+.33*w/w[0]
    vortex=.92+.058*wander(t,5.7)+.047*wander(t,27.)
    for side in (-1.,1.):
        rubber=.401*noise(t,95.,385.)+.33*noise(t,353.,1252.)
        spray=.317*noise(t,1367.,6363.)+.147*noise(t,5268.,13270.)
        air=noise(t,53.,251.)*.296+noise(t,293.,2128.)*.254
        drift=.115*wander(t,15.)+.126*wander(t,61.)+.081*wander(t,209.)
        curve=vortex*(1.+drift)*motion**1.26
        pressure=.0268*curve
        y=pressure*(rubber+air+.897*spray*ratio)
        put(x,y,0.,1.,.89*side)
    # A narrower electrical note increases with both speed and motor load.
    rpm=814.+(v-v[0])*7.8+108.*ease(SECOND,P,t)
    phase=np.cumsum(rpm*(1.+.0031*wander(t,31.)+.0024*wander(t,92.)))/SR
    electric=sine(phase+.071*sine(phase/8.23))+.256*sine(2.027*phase)
    electric+=.304*noise(t,1271.,3783.)*(.61+.331*sine(phase*.223))
    gain=.0048+.011*ease(SECOND-.87,P-.21,t)
    put(x,electric,0.,gain,hero_pan)
    # Wake whips and titanium grains are independent of the lead accent.
    turbine_wake(x,.044,1.414,.023,-1)
    turbine_wake(x,SECOND-.344,1.351,.024,1)
    turbine_wake(x,P-1.028,1.575,.033,-1)
    titanium(x,.393,.741,.018,-.276,.56,24)
    titanium(x,SECOND+.193,1.362,.019,.253,.613,33)
    titanium(x,P-.755,.876,.021,-.113,.609,34)
    return peak_eq(room(x,.689,.067,169.,4896.,.016),3354.,-1.56,.95).astype('float32')


def performed():
    reset(633161)
    data=telemetry()
    motor,rpm,challenger=machines(*data)
    air=air_field(*data)
    return motor,air,data,rpm,challenger


def morph(old,new,t,head,begin,end):
    k=ease(0.,head,t)*ease(end,begin,t)
    # Equal power for the unrelated waves. Integer PCM outside the handles
    # is copied literally, including the last 48 samples at each boundary.
    k[t<.001]=0.
    angle=np.pi*.5*k
    return old*np.cos(angle)[:,None]+new*np.sin(angle)[:,None]


def protect(score,e,f,t):
    # The score is locked. Reserve transient headroom locally in the two
    # original effects channels, without a level envelope or a reintroduction
    # of the former slow engine layer. Keep both splice handles untouched.
    full=score+e+f
    knee=.696
    span=.063
    over=np.maximum(0.,np.abs(full)-knee)
    spill=(span*np.tanh(over/span)-over)*np.sign(full)
    spill*=(ease(.026,.114,t)*ease(T-.111,T-.372,t))[:,None]
    weight=np.abs(e)/(np.abs(e)+np.abs(f)+.012)
    e+=weight*spill
    f+=(1.-weight)*spill
    return dict(adjusted_samples_percent=round(float(np.mean(np.abs(spill)>1./B24)*100),6),
                residual_rms_db=round(float(db(rms(spill))),3))


def apply(music,engine_pcm,foley_pcm):
    """Re-perform precisely 196 exposures. Keep the master and stem identities exact."""
    assert all(x.shape==(N,2) and x.dtype==np.int32 for x in (music,engine_pcm,foley_pcm))
    motor,air,data,rpm,challenger=performed()
    t,v,w,gap,hero_pan,other_pan=data
    score=music[RANGE].astype('float64')/B24
    old_e=engine_pcm[RANGE].astype('float64')/B24
    old_f=foley_pcm[RANGE].astype('float64')/B24
    e=morph(old_e,motor,t,.138,T-.685,T-.357)
    # The established pass transient and both grandstands remain in time.
    # Replace the earlier muted rush with an uninterrupted wind bed.
    inlet=ease(.001,.149,t)*np.pi*.5
    pass_in=ease(P-.19,P-.026,t)
    f=old_f*(np.cos(inlet)+pass_in)[:,None]
    carry=np.sin(inlet)*(1.-pass_in*.18)*ease(T-.073,T-.879,t)
    f+=air*carry[:,None]
    correction=protect(score,e,f,t)
    engine_pcm[RANGE]=np.rint(e*B24).astype('int32')
    foley_pcm[RANGE]=np.rint(f*B24).astype('int32')
    def snapshot(s):
        k=idx(s)
        def q(x):return round(float(x[k]),4)
        return dict(frame=CHASE+1+round(s*FPS),sec=round(s+CHASE/FPS,6),
            kph=q(v),opponent_kph=q(w),distance_m=q(gap),
            hero_pan=q(hero_pan),claude_pan=q(other_pan),
            hero_firing_hz=q(rpm),opponent_firing_hz=q(challenger))
    return dict(first_frame=CHASE+1,last_frame=CLEAR,lead_frame=LEVEL+1,
        start_sample=START,end_sample_exclusive=END,changed_pcm_frames=LENGTH,
        local_peak_control=correction,
        shot_samples=[snapshot(s) for s in (0.,FIRST,SECOND,4.,5.,P,7.5,T-1./FPS)])
