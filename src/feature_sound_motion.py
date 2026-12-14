"""Low bowed counterline, inverter register and brass answers for the feature.

These parts are performed over the 123 BPM score. A continuous beat phase
drives the electrical gate. Only the instrument's envelope and register
change in the wheel-to-wheel shots.
"""
import numpy as np
from scipy import ndimage
from sound_dsp import (SR,idx,time,freq,sine,env,ease,rand,unit,hp,lp,noise,
                       peak_eq,delay,room,put,wander)
from feature_sound_timeline import (BEAT,BAR,BEATS,D,STRIPE,LEAD,plane,curve,
                        width,gain,cache_write,cache_read,reset)
from feature_sound_score import ARRANGEMENT,HARMONY,sec
import sound_score as orch


def bowed(dst,at,root,nbeats,v,pan,lean=-1):
    """Release the string with a real bow change. The leading edge is quieter
    than the main spiccato desk, so the two layers don't flam together."""
    note=root+12
    d=BEAT*nbeats
    source,lag=orch.sample('cellosus',note)
    duration=min(d+.096,(len(source)/SR)-lag-.014)
    t=time(duration)
    phase=np.cumsum(1.+.00273*lean+.00291*sine(t*4.7+rand())+.00082*wander(t,71.))
    x=np.interp(phase+SR*lag*.78,np.arange(len(source)),source)
    # Horsehair friction and wood resonance at the change of direction.
    q=freq(note)*t+.021*lean*sine(t*2.03)
    bow=noise(t,487,2164)*(.641+.386*sine(q))+.277*noise(t,2110,6800)
    bow*=.156*np.exp(-t*26.)+.021
    body=hp(lp(x+bow,1892),59.)
    body=peak_eq(body,118.,2.7,1.34)
    body=peak_eq(body,339.,-2.4,1.28)
    pressure=.843+.137*lean*sine(t/(duration*1.37))+.119*wander(t,6.)
    y=unit(body)*pressure*env(t,.034,min(.177,.37*d))
    put(dst,y,at-.012,v,pan)
    put(dst,delay(lp(y,781.),.014),at-.012,v*.15,-pan)


def armature(dst,b,n,density,weight,mode):
    """Unbroken electric torque pulses locked to the score rather than the cars."""
    t=time(BAR+.069)
    # Define phase against the global beat clock, avoiding a cumulative
    # fractional-sample drift across bar boundaries.
    beat=(t+idx(sec(b))/SR)/BEAT
    cycle=beat*2
    f0=freq(n+12)
    opening=ease(.041,.69,t)
    for side in (-1.,1.):
        ph=np.cumsum(f0*(1.+side*.0031+.0014*sine(.375*beat)))/SR
        electric=sine(2.*ph+.165*sine(ph*5.0+.028*sine(beat)))
        electric+=.53*sine(3.*ph+.062*sine(11.*ph))
        electric+=.228*sine(6.*ph+.024*sine(13.*ph))
        magnetic=np.tanh(1.87*(electric+.361*sine(ph)*sine(ph*7.)))
        bright=hp(lp(magnetic,1944.),165.)
        dark=hp(lp(magnetic,568.),89.)
        depth=.187+.526*density*opening+.188*sine(beat*.125)
        y=dark+(bright-dark)*depth
        pulse=(.5-.5*np.cos(2.*np.pi*cycle))**1.61
        alternate=.776+.221*sine(beat-.017)
        # This eighth-note pickup appears in the space between quarter-note
        # drum heads; the bass drum still owns the lowest register.
        beat_gate=.171+.828*alternate*pulse
        voice=y*beat_gate*env(t,.045,.073)
        if b==63:
            voice*=ease(STRIPE-sec(b)+.015,STRIPE-sec(b)-.104,t)
        put(dst,voice,sec(b),weight,.611*side)


def horn_answer(dst,at,n,d,v,p):
    source,lag=orch.sample('horn',n)
    t=time(min(d*BEAT+.107,len(source)/SR-.014))
    y=source[:len(t)]
    body=lp(peak_eq(y,891.,1.64,.993),3753.)
    breath=(1.+.142*sine(.27*t+rand()))*env(t,.026,.159)
    put(dst,body*breath,at-lag,v,p)
    # Second desk leans into the attack, then pulls away at the cadence.
    y=np.interp(t*.9973,t,body)
    put(dst,y*breath,at-lag+.014,v*.73,-p)


def perform():
    reset(630066)
    bass=plane()
    motor=plane()
    answer=plane()
    # The bass desk changes bowing pattern at each sector. Its longer notes
    # leave the top-string sixteenths legible and the engine transients free.
    shapes={
     'grid':((0.,1.67,0,.736),(2.5,.863,7,.484)),
     'lights':((0.,.91,0,.78),(1.5,.73,7,.61),(2.5,1.121,0,.719)),
     'charge':((0.,1.195,0,1.),(1.52,.829,7,.726),(2.59,1.225,0,.844)),
     'steel':((0.,1.748,0,.91),(2.,.611,7,.67),(2.77,.938,0,.863)),
     'spray':((0.,1.438,0,.821),(1.73,.843,12,.611),(3.,.80,7,.744)),
     'pass':((.1,3.364,0,.61),),
     'air':((0.,2.49,0,.873),(2.68,1.114,7,.63)),
     'drive':((0.,.84,0,1.),(1.04,.765,7,.784),(2.,.884,0,.899),(3.1,.728,12,.623)),
     'aero':((0.,2.118,0,.843),(2.314,1.446,7,.69)),
     'fire':((0.,1.327,0,.947),(1.5,.657,7,.722),(2.5,1.279,0,.94)),
     'brake':((.0,.673,0,1.),(.788,.591,7,.713),(1.514,.434,0,.644),(2.,1.578,0,.874)),
     'shadow':((0.,1.843,0,1.),(2.,1.838,7,.89)),
     'duel':((0.,1.194,0,.943),(1.271,1.143,7,.807),(2.484,1.227,0,1.014)),
     'win':((0.,1.286,0,1.058),(1.518,1.143,7,.691),(2.836,.967,12,.812)),
     'stripe':((0.,1.65,0,.947),),
     'coda':((0.,3.48,0,.826),),
     'card':((0.,2.33,0,.511),),
    }
    for b,(ch,w,density,level,mode) in enumerate(ARRANGEMENT):
        root,upper=HARMONY[ch]
        for k,(a,d,n,v) in enumerate(shapes[mode]):
            intensity=.97 if mode in ('shadow','duel') else .66 if mode in ('grid','pass','card') else .82
            bowed(bass,sec(b,a),root+n,d,.094*v*intensity*rand(.94,1.03),
                  -.312 if k%2 else .271,(-1.)**(k+b))
        power={'grid':.039,'lights':.046,'pass':.034,'drive':.131,
               'fire':.139,'shadow':.091,'duel':.136,'win':.122,
               'stripe':.091,'coda':.042,'card':.023}.get(mode,.102)
        armature(motor,b,root,density,power,mode)
    bowed(bass,STRIPE,29,2.182,.094,.247)
    # Answers at each camera of #63, before the open pass and final phrase.
    for b,beat,n,d,v,p in [
       (4,0.,53,1.66,.143,-.43),(6,.0,56,1.77,.163,.39),
       (9,.0,53,1.37,.19,-.458),(10,2.03,60,1.67,.16,.37),
       (18,0.,53,1.323,.161,-.43),(18,1.5,56,1.417,.187,.46),
       (19,0.,60,1.62,.173,-.47),(24,0.,52,1.213,.173,.47),
       (29,.05,51,2.141,.194,-.43),(30,.04,55,1.97,.217,.44),
       (31,.0,56,1.661,.202,-.44),(32,1.05,58,2.113,.209,.48),
       (39,.03,60,1.914,.214,-.432),(43,.0,58,1.519,.228,.434),
       (45,.01,53,1.838,.213,-.456),(49,.0,55,1.579,.186,.426),
       (51,.03,53,1.36,.171,-.44),(52,.0,56,1.62,.189,.442),
       (54,.03,60,1.242,.192,-.41),(55,.0,53,1.351,.214,.522),
       (59,.0,55,1.912,.167,-.41),(60,1.14,58,1.429,.23,.381),
       (61,.0,53,1.332,.363,-.581),(61,1.5,56,1.351,.347,.573),
       (61,3.,60,.949,.374,-.577),(62,.0,63,1.92,.397,.581),
       (62,2.,58,1.72,.346,-.568),(63,.0,55,1.579,.359,.593)]:
        horn_answer(answer,sec(b,beat),n,d,v,p)
    horn_answer(answer,STRIPE,53,2.783,.347,-.55)
    horn_answer(answer,STRIPE+.062,57,3.4,.319,.64)
    horn_answer(answer,STRIPE+.14,60,2.933,.292,-.37)
    bass=room(hp(bass,56.).astype('float32'),1.487,.128,141.,4721.)
    motor=peak_eq(hp(motor,89.),373.,-1.89,1.36).astype('float32')
    answer=room(hp(answer,111.).astype('float32'),2.343,.277,224.,4237.)
    # Duck the low bow under the beater in the first 72 ms of each beat.
    pulse=curve([(0.,.81),(.39,1.),(D-.31,.77),(D-.001,0.)])
    for at in BEATS:
        n=idx(at)
        t=time(.112)
        pulse[n:n+len(t)]*=.48+.52*ease(.006,.111,t)
    pulse=ndimage.uniform_filter1d(pulse,idx(.012))
    gain(bass,pulse)
    for label,x in [('bow',bass),('rotor',motor),('horn',answer)]:
        cache_write('score-'+label,x)
    orch.sample.cache_clear()


def layer(m):
    # The level ride gives the two held camera passes a little air without
    # muting the beat, and the final attack a much wider orchestral field.
    bow=cache_read('score-bow')
    rotor=cache_read('score-rotor')
    horn=cache_read('score-horn')
    m+=bow*.963+rotor*.896+horn*.799
    w=curve([(0.,1.),(17.343,1.),(17.68,1.08),(37.692,1.07),(39.694,1.),
        (41.56,1.),(45.814,1.071),(56.693,1.083),(58.14,1.18),
        (61.022,1.116),(76.493,1.086),(89.16,1.074),(97.138,.95),
        (99.694,1.017),(103.847,1.098),(110.18,1.066),(116.522,.922),
        (118.891,.861),(LEAD+.093,1.364),(122.806,1.28),(STRIPE,1.326),
        (125.91,1.269),(D-.486,1.11)])
    return width(m,w)


if __name__=='__main__':
    perform()
