"""Reference effects for the original linked score master.

Ordinary-speed portions are re-synthesized from the original sound units.
Seven intermediate speed changes combine a retimed low body with newly
performed upper harmonics and spot effects. The four macro shots and thirteen
near-still portraits are performed on a separate clock. The final pass is
replaced after linked mastering to preserve the approved score bit for bit.
"""
import numpy as np
import random
from math import pi
from race import kph
from sound_dsp import (SR,idx,blank,time,noise,wander,rand,delay,sine,lp,hp,
                       peak_eq,rms,db,shape,ease,env,room,put,follow)
from sound_engine import ENGINES,engine,shift,profile
import sound_foley as old
from feature_sound_stands import reinforce
from feature_sound_timeline import (D,N,FPS,SPF,RIGS,SIDES,PORTRAITS,CLOSE,MACRO,LEAD,
        STRIPE,CARD,LAUNCH,FLYBY,LAMPS,PASS,reset,plane,curve,patch,win,
        width,gain,cache_write,REFERENCE_PATH as PATH,REFERENCE_SLOW as SLOW,
        REFERENCE_PARTS as PARTS,reference_time as outtime)


def original():
    """Regenerate the 60 s source buses in RAM. Keep the previous mix untouched."""
    reset(630003)
    motors=blank(60)
    fx=blank(60)
    air=blank(60)
    old.grid(motors,fx)
    old.race(motors,fx)
    old.finish(motors,fx)
    old.field(air)
    motors=room(motors,.894,.093,114,3955,.014)
    fx=room(fx,.763,.114,223,4660,.014)
    air=room(air,1.86,.197,148,4193,.036)
    return [hp(x,36).astype('float32') for x in (motors,fx,air)]


def conform():
    """Only original-time and moderate-speed passages use the reference take.

    Keep sample-for-sample transfer where the source clock is running. Pitch
    change at intermediate ramps only affects a layer of the engine bed and
    the previous wake. There is no held audio at the opening macro inserts.
    """
    ref=original()
    stems=[plane() for _ in ref]
    valid=[s for s in PARTS if not s.key or s.key in SLOW]
    for segment in valid:
        ratio=segment.factor
        k=segment.first
        z=segment.end
        expected=SPF/ratio
        assert np.max(abs(np.diff(PATH[k:z])-expected))<1.e-5
        # Handles keep regular engine tails alive across the incoming close-up.
        handle=.084 if ratio==1 else .151
        i=max(0,segment.i-idx(handle))
        j=min(N,segment.j+idx(handle))
        p=np.arange(i,j)
        read_at=PATH[k]+(p-segment.i)/ratio
        gro=inout(p,segment.i,segment.j,idx(handle))
        for n,(src,dst) in enumerate(zip(ref,stems)):
            if ratio==1:
                samples=src[np.clip(np.rint(read_at).astype(np.int64),0,len(src)-1)]
            else:
                # At 2x, 3x and 4x high-speed photography the residual body
                # gets darker. Its upper layers follow a new, independent RPM.
                ix=np.floor(read_at).astype(np.int64)
                f=(read_at-ix)[:,None]
                samples=src[ix]*(1-f)+src[ix+1]*f
                samples=hp(lp(samples,4250),52.)
            level=(1.,1.,1.)[n] if ratio==1 else (.62,.619,.554)[n]
            dst[i:j]+=samples*(gro*level)[:,None]
    return stems


def inout(p,i,j,h):
    return ease(i-h,i+h,p)*ease(j+h,j-h,p)


def noise_curtain(dst,st,dur,gain_,center=0.,spread=.24,wet=.59):
    t=time(dur)
    for side in (-1,1):
        low=noise(t,68,295)*.45+noise(t,197,1056)*.34
        mist=noise(t,1660,6860)*.241+noise(t,5467,13278)*.141
        motion=.73+.24*wander(t,2.31)+.14*wander(t,17.)+.09*wander(t,178.)
        y=(low+mist*wet)*motion
        put(dst,y*env(t,.149,.165),st,gain_,center+side*spread)


def metal(dst,at,vol,base=812.,p=0.,dur=.131):
    """Short inharmonic resonance from the gearbox, brake disc or relay."""
    t=time(dur)
    y=np.zeros_like(t)
    for ratio,a in ((1.,.71),(1.473,.54),(2.611,.387),(3.104,.255),(4.818,.136)):
        f=base*ratio*rand(.993,1.007)
        if f>14800:
            continue
        y+=sine(f*t+rand())*a*np.exp(-t*rand(3.9,8.4)/dur)
    y+=noise(t,733.,9830.)*.61*np.exp(-t*413)
    y+=noise(t,142.,722.)*.46*np.exp(-t*149)
    put(dst,y*env(t,.0006,min(.03,dur*.31)),at,vol,p)


def bleed(dst,at,d,v,p,low=233.,high=8494.):
    t=time(d)
    y=noise(t,low,high)+.54*noise(t,812,2354)+.24*noise(t,4280,12710)
    y*=.624+.25*wander(t,63)+.19*wander(t,226)
    y*=env(t,.008,.113)*np.exp(-t*4.21/d)
    put(dst,y,at,v,p)


def valve(dst,at,d,vol,p,rev0=11.,rev1=18.,swing=.31,ram=False):
    """A magnified stream of individual intake pulses. Unequal inlet lengths."""
    t=time(d)
    rpm=rev0+(rev1-rev0)*ease(0.,d,t)
    phase=np.cumsum(rpm*(1.+.063*wander(t,30.)))/SR
    if ram:
        # The older open trumpets are heard through a shared intake plenum.
        # Smooth valve lift and slightly different path lengths make the
        # pulses overlap. Keep the body in the individual cylinder layers.
        p1=phase+.059*sine(.389*phase)+.027*sine(.127*phase)
        p2=phase+.321+.133*sine(.115*phase+.39)
        l1=(.5-.5*np.cos(2.*pi*p1))**1.64
        l2=(.5-.5*np.cos(2.*pi*p2))**1.29
        suction=.144+.216*l1+.112*l2
        y=noise(t,61.,392.)*suction
        y+=noise(t,663.,2270.)*(.057+.098*l1+.036*l2)
        y+=noise(t,2313.,10210.)*(.019+.028*l1+.009*l2)
        y*=.928+.13*sine(phase*.069)+.07*sine(phase*.211+.3)
    else:
        excitation=np.exp(-8.5*(phase%1.))
        y=excitation*(noise(t,61.,392.)+.54*noise(t,663.,2270.)+.21*noise(t,2313.,10210.))
    y+=.181*noise(t,151,553)
    y*=env(t,.053,.181)
    pan=p+swing*sine(phase*.125)*.39
    put(dst,y,at,vol,pan)
    put(dst,lp(delay(y,.0076),2166),at,vol*.265,-pan)


def inverter(dst,at,d,v,p,f0=412.,f1=1267.,soft=.0):
    """Rotor tracking with asynchronous sidebands. No notes or fixed-tempo pulse."""
    t=time(d)
    f=f0+(f1-f0)*ease(.0,d*.97,t)+3.*wander(t,29.)+5.*wander(t,7.)
    phase=np.cumsum(f)/SR
    mod=.158*sine(phase/9.8+.044*wander(t,55.))
    z=sine(phase+mod)+.37*sine(phase*2.012+.51*mod)+.22*sine(phase*3.03+.28*mod)
    z+=.45*sine(phase*.493+.27*mod+.09*wander(t,98.))
    z+=.68*noise(t,717,3301)*(.58+.25*sine(phase*.1667))
    pressure=.76+.23*ease(.51*d,d,t)+.17*wander(t,9.)
    z=lp(peak_eq(z,2670,-2.,1.3),5527.-soft*2445.)
    put(dst,z*pressure*env(t,min(.241,d*.3),min(.297,d*.3)),at,v,p)


def fan(dst,st,d,v,p):
    t=time(d)
    q=np.cumsum(35.+26.*ease(0.,d*.67,t)+1.29*wander(t,3.))/SR
    fan=sine(7*q+.105*sine(q))+.37*sine(12*q+.14*wander(t,35))
    fan*=.51+.27*wander(t,17.)+.18*sine(q*2)
    y=.54*fan+.48*noise(t,119.,879.)+.38*noise(t,921,6215.)
    put(dst,y*env(t,.145,.284),st,v,p)


def turbine_wake(dst,at,d,v,p):
    """Pressure front, low vortex and a separate tip whistle."""
    t=time(d)
    a=t/d
    q=np.cumsum(663.+581.*np.exp(-19.*(a-.35)**2)+19.*wander(t,15))/SR
    z=noise(t,61,266)*.93+noise(t,591,2511)*.338+noise(t,6311,12420)*.168
    z+=.39*sine(q+.063*wander(t,1170))*(.66+.41*wander(t,65))
    z*=env(t,d*.28,d*.6)*(.721+.18*wander(t,8)+.095*sine(13.*t))
    pan=.49*p*np.tanh((a-.469)*8.)
    put(dst,z,at,v,pan)
    put(dst,delay(lp(z,1124.),.0378),at,.32*v,-pan)


def water(dst,at,d,v,p,number=117):
    """A continuous fan of spray plus asynchronous close droplets."""
    t=time(d)
    cloud=noise(t,411,1958)*.44+noise(t,2375,10775)*.728
    cloud*=.66+.29*wander(t,16)+.16*wander(t,191)
    put(dst,cloud*env(t,d*.18,d*.49),at,v*.41,p*.61)
    for k in range(number):
        u=rand()
        st=at+d*(.008+u*.917)
        t=time(rand(.011,.063))
        f=rand(854,4867)
        q=f*t-.059*f*t[-1]*np.exp(-91*t)
        z=.59*sine(q+.063*sine(2.6*q))+.73*noise(t,f*.47,f*1.91)
        z*=env(t,.0008,.006)*np.exp(-6.1*t/t[-1])
        put(dst,z,st,v*rand(.168,.709)*(1.-u*.49),p*(1.-u*.79)+rand(-.29,.29))


def growl(dst,st,d,kind,points,level,pan=0.,changes=(),ratio=1.,air=.15,wet=.0):
    t=time(d)
    rpm,gas=profile(t,points,changes)
    v=shape(t,level) if isinstance(level,list) else level
    p=shape(t,pan) if isinstance(pan,list) else pan
    y=engine(t,kind,rpm*ENGINES[kind][1]*ratio,gas,
             gear=rand(.91,1.12),distance=air)
    y=peak_eq(y,579.,-2.6,1.01)
    y=peak_eq(y,155.,1.72,1.11)
    if wet:
        y+=delay(lp(y,.9*2481.),.036)*wet
        y+=delay(lp(y,2113.),.078)*wet*.679
    a=env(t,min(d*.25,.154),min(d*.25,.188))*v
    put(dst,y,st,a,p)
    put(dst,delay(lp(y,3739.),.0073),st,a*.146,-.73*p)
    for c in changes:
        k=idx(c)
        shift(dst,st+c,p[k] if np.ndim(p) else p,.432*a[k],True)


def macro(motors,fx,air):
    """Original coverage is stationary. Every detail has newly flowing sound."""
    reset(631101)
    for key,part in MACRO.items():
        a=part.a-.119
        d=part.d+.238
        noise_curtain(air,a,d,.036,spread=.73,wet=.42)
        if key=='trumpets':
            growl(motors,a,d,'heritage',[(0,.72,.84),(.234,.673,.44),
                 (.662,.401,.321),(.898,.457,.868),(1.18,.779,1.),
                 (1.39,.711,.39),(d,.412,.26)],.331,-.173,ratio=.934)
            valve(fx,a+.031,d-.047,.239,-.103,25.,46.,.54,ram=True)
            bleed(fx,a+.316,.393,.161,.194,207.,5330.)
            old.backfire(fx,a+1.354,.207,.083)
            old.backfire(fx,a+1.419,.146,.061)
        elif key=='cockpit':
            growl(motors,a,d,'classic',[(0,.693,.719),(.511,.552,.53),
                  (.923,.428,.407),(1.64,.44,.533),(d,.589,.656)],.208,.023,
                  ratio=.918,air=.692)
            old.switch(fx,a+.217,.427,-.235,1.116)
            old.switch(fx,a+.418,.239,.18,.919)
            fan(fx,a+.211,d-.26,.092,.063)
            inverter(fx,a+.639,d-.769,.041,.154,501.,901.,.68)
            metal(fx,a+1.477,.121,693.,-.19)
            metal(fx,a+1.561,.058,1127.,-.13)
        elif key=='gold':
            growl(motors,a,d,'modern',[(0,.481,.33),(.744,.517,.671),
                (1.019,.642,.679),(1.382,.44,.239),(2.035,.369,.373),(d,.456,.482)],
                .263,-.118,air=.61,ratio=.85)
            for k,(when,v) in enumerate([(.212,.181),(.281,.081),(.651,.163),
                    (.801,.101),(1.286,.129),(1.633,.114),(2.009,.079),(2.301,.071)]):
                metal(fx,a+when,v,[1033.,733.,1381.,1596.][k%4],
                      -.156+.058*k,.207 if k%3==0 else .129)
            bleed(fx,a+.485,.733,.138,-.114)
            bleed(fx,a+1.752,.631,.106,.174)
            fan(fx,a+.079,d-.17,.057,.083)
        else:
            assert key=='sill'
            growl(motors,a,d,'hero',[(0,.278,.234),(.528,.331,.417),
                  (.811,.417,.733),(1.224,.48,.793),(1.62,.37,.493),(d,.382,.477)],
                  .304,.054,air=.296)
            old.switch(fx,a+.174,.279,-.144,.851)
            inverter(fx,a+.143,d-.198,.096,.038,237.,1141.)
            fan(fx,a+.216,d-.224,.048,-.156)
            bleed(fx,a+1.267,.411,.09,.276)
        turbine_wake(fx,a+d-.327,.501,.054,1 if key in ('gold','trumpets') else -1)

# Nominal RPM, supply pulse and mechanical signature. Time inside each
# portrait is measured in real presentation seconds, never in the 1/36 clock.
PORTRAIT_NOTES={
 'GPT-3':'V8 进气脉冲，机械敲击由左到右',
 'GPT-4':'高转引擎带着两道短回声',
 'GPT-5':'齿轮咬合，涡轮短促泄压',
 'GPT-6.3':'电机的高音渐强，排气声抬升',
 'DeepSeek':'水雾卷起，水珠溅落',
 'Grok':'两次低沉的排气回火',
 'GLM':'轮胎碾过路肩，回声层层衰减',
 'Qwen':'变速箱接连换挡',
 'Muse':'尾流掠过，风声左右交替',
 'Kimi':'引擎声在两侧的墙面间来回反射',
 'MiniMax':'刹车时降挡，补油声两度抬高',
 'Gemini':'两台引擎一高一低并行',
 'Claude':'低沉排气声中，后车的电机逐渐逼近',
}
assert list(PORTRAIT_NOTES)==list(CLOSE)


def portrait(motors,fx,air,part):
    """A fresh source and pressure field move past a series of close microphones.

    Rather than magnifying a single 250 ms sample for four seconds, a narrow
    intake, lower body, transmission and spray or wheel pickups move as a set.
    Exit vibrato is deliberately short to leave the following pass clear.
    """
    reset(632100+part.car)
    a=part.a
    d=part.d
    pad=.138
    st=a-pad
    section=d+pad*2
    n=part.name
    t=time(section)
    # The rush into/out of the photographic window is driven by its actual
    # cosine ramp. The audible pace of combustion is designed separately.
    p=next(x for x in PORTRAITS if x.car==part.car)
    offsets=np.array([p.offset(j) for j in range(p.length+1)])
    rates=np.diff(offsets)
    moving=np.interp(t-pad,(np.arange(p.length)+.5)/FPS,rates)
    close=1.-ease(1/36.,max(rates),moving)
    # Preserve a low layer of distant competitors, near-silent at the center.
    noise_curtain(air,st,section,.042,spread=.48,wet=.57)
    for side in (-1.,1.):
        bed=noise(t,68,173)*.395+noise(t,251,1384)*.154+noise(t,2438,11631)*.143
        bed*=.88+.15*wander(t,2.1)+.12*wander(t,54.)
        put(air,bed*env(t,.141,.173),st,.145*(1.-.86*close),side*.824)
    # A different resonant chamber for each near-field shot. Both panel
    # flex and bearing wobble follow slowly rotating wheel orders.
    carrier=rand(52.,94.)
    phase=np.cumsum(carrier*(1.+.024*wander(t,8)+.086*sine(t/4.+rand())))/SR
    y=sine(phase+.057*wander(t,48))+.29*sine(2*phase+.078)
    y+=.48*noise(t,45,185)*(.73+.35*sine(phase*.085))
    y*=.72+.26*wander(t,2.9)+.22*wander(t,14.)
    put(motors,y*env(t,.178,.225),st,.044*close,.037)
    # Tonal character is independent of the target track or musical key.
    base_kind={'GPT-3':'heritage','GPT-4':'classic','GPT-6.3':'hero'}.get(n,'modern')
    # Characteristic curves always have one uninterrupted rpm clock.
    def main(shape_,v=.263,pan=0.,gear_changes=(),air=.14,wet=.0,kind=base_kind,stereo=None):
        events=[(mark+pad,r,g) for mark,r,g in shape_]
        vol=v*(1.+.161*(1.-close)+.066*wander(t,2.12))
        if stereo is not None:
            pan=shape(t,[(s+pad,x) for s,x in stereo])
        growl(motors,st,section,kind,events,vol,pan,[c+pad for c in gear_changes],
               air=air,wet=wet)
    if n=='GPT-3':
        main([(0,.786,.92),(.42,.559,.786),(1.23,.487,.65),
              (1.873,.571,.914),(2.403,.625,.846),(2.87,.566,.66),
              (3.515,.648,.864),(4,.843,.974)],.317,
              stereo=[(0,-.116),(1.174,-.054),(3.1,.106),(4.,.217)])
        valve(fx,a+.029,3.929,.153,-.116,13.,18.6,.81,ram=True)
        for k,mark in enumerate((.318,.436,.672,.797,1.157,1.396,1.508,1.891,
                                 2.108,2.298,2.513,2.919,3.048,3.253,3.334,3.617,3.778)):
            s=mark+rand(-.021,.017)
            metal(fx,a+s,rand(.022,.061),rand(516.,896.),-.23+.031*k,.081)
        old.backfire(fx,a+2.638,.061,.099)
        bleed(fx,a+2.731,.361,.094,.041)
    elif n=='GPT-4':
        main([(0,.817,.915),(.415,.595,.738),(1.082,.576,.713),
            (1.901,.629,.911),(2.787,.683,.962),(3.453,.661,.793),
            (4.,.924,.987)],.25,stereo=[(0,.115),(1.2,.019),(3.4,-.081),(4.,-.164)])
        # Two distant surfaces answer with unlike decay times.
        start=idx(st)
        dry=motors[start:start+len(t)].mean(axis=1)
        for side,delay_,v in [(-1,.061,.29),(1,.123,.219),(-1,.202,.097)]:
            put(motors,delay(lp(dry,3134.),delay_)*env(t,.081,.159),st,v,.62*side)
        valve(fx,a+.341,2.763,.093,.071,33.,47.)
        bleed(fx,a+1.441,.503,.124,-.165)
        bleed(fx,a+2.567,.37,.108,.197)
    elif n=='GPT-5':
        main([(0,.919,.945),(.421,.614,.871),(1.147,.703,.854),
              (1.562,.792,.973),(1.627,.575,.861),(2.13,.598,.804),
              (3.374,.71,.914),(4.,.911,.987)],.283,.064,[1.562])
        q=np.cumsum(462.+74*ease(.22,1.5,t)-95.*ease(1.69,1.77,t)+69*ease(1.78,3.54,t))/SR
        y=sine(2.3*q+.093*sine(.172*q))+.497*sine(3.7*q+.132*wander(t,72.))
        y*=.713+.264*wander(t,41.)
        put(fx,y*env(t,.392,.433),st,.036,-.029)
        for s,b,v in [(1.337,726.,.092),(1.482,1220.,.184),(1.563,625.,.244),
                      (1.622,935.,.136),(1.736,1519.,.089)]:
            metal(fx,a+s,v,b,.117,.106)
        bleed(fx,a+1.61,.876,.211,-.123,757.,9187.)
        bleed(fx,a+2.617,.411,.107,.144)
    elif n=='GPT-6.3':
        main([(0,.901,1.),(.443,.547,.891),(.966,.51,.679),
              (1.58,.542,.821),(2.198,.668,.94),(2.619,.703,.981),
              (3.327,.75,.977),(4.01,.938,1.)],.321,
              stereo=[(0,.151),(1.201,.041),(2.579,-.084),(4.,-.258)])
        inverter(fx,a+.099,3.757,.083,-.052,263.,1416.)
        inverter(fx,a+1.749,2.184,.043,.14,784.,2231.,.48)
        old.switch(fx,a+.621,.223,-.059,.87)
        old.switch(fx,a+.727,.123,.119,1.164)
        turbine_wake(fx,a+2.76,1.211,.092,-1)
    elif n=='DeepSeek':
        main([(0,.763,.727),(.432,.552,.581),(1.384,.502,.643),
              (2.284,.584,.837),(3.078,.546,.581),(4.,.821,.885)],.267,.091)
        water(fx,a+.267,1.842,.147,-.295,148)
        water(fx,a+1.547,2.148,.132,.243,183)
        old.skid(fx,a+2.371,.964,.044,.087)
        valve(fx,a+1.913,1.373,.064,-.057,16.,27.)
    elif n=='Grok':
        main([(0,.803,.779),(.465,.627,.66),(1.063,.561,.537),
               (1.195,.592,.237),(1.34,.669,.842),(2.125,.711,.827),
               (2.416,.611,.308),(2.611,.563,.237),(2.745,.713,.91),
               (3.433,.644,.718),(4.,.841,.979)],.296,-.045)
        for v,k in [(1.2,-.13),(2.62,.193)]:
            old.backfire(fx,a+v,k,.263)
            bleed(fx,a+v+.016,.407,.134,k,418.,5293.)
            metal(fx,a+v+.045,.074,726.,k,.125)
            old.backfire(fx,a+v+.082,k,.087)
        fan(fx,a+.641,2.841,.047,.088)
    elif n=='GLM':
        main([(0,.882,.811),(.336,.607,.761),(1.382,.565,.78),
              (1.901,.611,.818),(3.241,.705,.827),(4.,.873,.833)],.283,.036,wet=.082)
        for k,at in enumerate((.393,1.398,2.438)):
            old.kerb(fx,a+at,.623,.207-.014*k,-.134+.135*k)
            metal(fx,a+at+.011,.077,783.,.144,.082)
            old.kerb(fx,a+at+.166,.603,.083,.146-.115*k)
            old.kerb(fx,a+at+.313,.501,.046,-.217)
        water(fx,a+2.727,.959,.081,.216,35)
    elif n=='Qwen':
        main([(0,.92,.963),(.437,.671,.913),(.966,.781,.968),
              (1.038,.612,.827),(1.783,.776,.956),(1.866,.633,.938),
              (2.758,.773,.947),(2.846,.642,.903),(3.312,.697,.94),
              (4.,.917,.977)],.281,-.071,[.963,1.792,2.766])
        for j,k in enumerate((.963,1.792,2.766)):
            pan=[-.207,.194,-.128][j]
            taper=(.86,1.,.81)[j]
            metal(fx,a+k-.044,.089*taper,983.-j*71.,pan,.092)
            metal(fx,a+k+.074,.122*taper,591.+j*93.,pan,.116)
            old.switch(fx,a+k,.129*taper,pan,.79+.108*j)
            bleed(fx,a+k+.015,.414,.127*taper,pan,281.,5242.)
        inverter(fx,a+1.788,1.843,.046,-.136,363.,1077.)
    elif n=='Muse':
        main([(0,.91,.962),(.455,.681,.911),(1.243,.647,.913),
              (2.072,.619,.807),(2.826,.715,.927),(3.247,.738,.913),
              (4.,.944,.991)],.259,.061,air=.279)
        for v,dur,level,sign in [(.074,1.871,.126,1),(1.353,1.669,.127,-1),(2.708,1.196,.16,1)]:
            turbine_wake(fx,a+v,dur,level,sign)
        bleed(fx,a+2.242,.681,.084,.16,381.,9311.)
    elif n=='Kimi':
        main([(0,.914,.957),(.445,.662,.836),(1.086,.616,.766),
             (1.988,.691,.891),(2.973,.729,.948),(3.512,.758,.92),
             (4.,.949,.981)],.251,-.026,wet=.064)
        y=motors[idx(st):idx(st)+len(t)].mean(axis=1)
        for j,dt in enumerate((.021,.047,.093,.146,.221,.305)):
            side=(-1.)**j
            g=.422*(.753**j)*env(t,.231,.283)
            pan=side*(.27+.39*sine(.14*t+.003*j))
            put(motors,delay(lp(y,5291.-j*460.),dt),st,g,pan)
        old.shift(fx,a+1.088,-.146,.168)
        for j in range(5):
            old.shift(fx,a+1.109+j*.092,(-1)**j*.329,.116*(.603**j))
        metal(fx,a+2.588,.091,1581.,-.188)
        fan(fx,a+.721,2.511,.055,.127)
    elif n=='MiniMax':
        main([(0,.9,.951),(.491,.641,.339),(.944,.551,.192),
              (1.126,.821,.973),(1.411,.674,.34),(2.096,.582,.237),
              (2.32,.546,.147),(2.482,.827,.967),(2.72,.723,.488),
              (3.43,.642,.674),(4.,.841,.824)],.339,.049,[.928,2.309])
        old.skid(fx,a+.439,1.442,.064,-.097)
        for j,at in enumerate((.927,2.311)):
            shift(fx,a+at,.147*(-1)**j,.174,True)
            bleed(fx,a+at+.182,.598,.173,.086*(-1)**j,512.,7190.)
            metal(fx,a+at+.119,.087,1731.+j*243.,-.185,.193)
        old.skid(fx,a+2.261,1.037,.049,.071)
    elif n=='Gemini':
        main([(0,.766,.704),(.369,.534,.694),(1.555,.621,.79),
               (2.24,.669,.941),(3.121,.727,.95),(4.,.897,.966)],
               .222,stereo=[(0,-.254),(1.492,-.159),(3.418,-.214),(4.,-.373)])
        main([(0,.914,.867),(.382,.703,.783),(1.532,.697,.917),
               (2.257,.642,.877),(3.441,.619,.84),(4.,.894,.953)],
             .191,kind='hero',stereo=[(0,.249),(1.267,.194),(3.431,.233),(4.,.352)])
        inverter(fx,a+.388,3.309,.046,.131,1174.,579.,.384)
        turbine_wake(fx,a+1.162,1.969,.074,1)
    elif n=='Claude':
        main([(0,.831,.791),(.441,.508,.883),(1.436,.497,.893),
                (2.189,.557,.921),(2.916,.572,.797),(3.576,.641,.832),
                (4.,.791,.876)],.314,stereo=[(0,.219),(.635,.089),(2.1,.078),(4.,.236)])
        level=[(0,.052),(.931,.072),(2.018,.119),(3.13,.167),(4.238,.203)]
        growl(motors,st,section,'hero',[(0,.44,.627),(1.497,.532,.809),
            (2.299,.613,.927),(3.553,.714,.967),(4.237,.842,.968)],
            level,[(0,-.024),(1.587,-.12),(4.238,-.323)],air=.267)
        inverter(fx,a+.644,3.309,.049,-.137,429.,1128.)
        valve(fx,a+.226,2.372,.097,.101,19.,23.1)
    else:
        raise ValueError(n)
    # Short shared edge treatments keep the speed ramp audible without
    # giving every car the same transition. No repeated audio segments.
    sign=1 if part.car%2 else -1
    old.rush(fx,a+.022,rand(.537,.816),rand(.051,.081),-sign,False)
    old.rush(fx,part.b-.022,rand(.473,.737),rand(.067,.102),sign,False)


def titanium(dst,at,d,vol,p,weight=1.,density=64):
    """Scrape and free-flight tails. Jitter follows the rendered titanium wake."""
    t=time(d)
    pulse=shape(t,[(0.,.24),(.18*d,.65),(.405*d,.721),(.69*d,1.),(.932*d,.38),(d,.19)])
    skid=noise(t,204,628)*.274+noise(t,812.,3847.)*.286+noise(t,4834.,13711.)*.37
    skid*=.68+.38*wander(t,45.)+.132*wander(t,196.)
    put(dst,skid*pulse*env(t,.084,.139),at,.78*vol,p*.77)
    for i in range(round(d*density)):
        u=rand(.005,.987)
        x=time(rand(.011,.099))
        f=rand(1246.,5521.)
        q=f*x*(1.-.061*x/x[-1])
        y=sine(q)*.64+noise(x,617.,13122.)*.59
        y+=sine(q*1.479+rand())*.39+noise(x,3198.,8799.)*.23
        y*=np.exp(-5.32*x/x[-1])*env(x,.0005,.007)
        gain_=vol*rand(.168,.841)*pulse[idx(u*d)]*weight
        put(dst,y,at+u*d,gain_,p*(1.-u*.51)+rand(-.356,.356))
    if d>.7:
        metal(dst,at+.176*d,vol*.676,458.,p,.151)
        metal(dst,at+.656*d,vol*.554,1010.,p*.52,.091)


def slowed(motors,fx,air):
    """Replace the high registers on the seven speed-photography shots."""
    for i,(name,part) in enumerate(SLOW.items()):
        reset(639300+i)
        st=part.a
        d=part.d
        dur=d+.216
        offset=st-.108
        noise_curtain(air,offset,dur,.057,spread=.812,wet=.889)
        if name=='inside':
            growl(motors,offset,dur,'hero',[(0,.763,.673),(.468,.667,.736),
                (1.19,.706,.897),(1.819,.813,.993),(2.851,.858,.965),(dur,.851,.866)],
                .236,[(0,-.37),(1.14,-.19),(1.825,-.26),(d,.03)])
            growl(motors,offset,dur,'modern',[(0,.841,.886),(1.5,.659,.827),
                (2.3,.591,.790),(dur,.563,.684)],
                [(0,.097),(1.399,.194),(1.691,.211),(3.498,.047)],
                [(0,.165),(1.752,.44),(3.59,.734)],air=.321)
            water(fx,st+.22,1.585,.091,.281,98)
            old.rush(fx,st+1.597,.981,.159,-1)
            old.kerb(fx,st+.842,.488,.127,.473)
            titanium(fx,st+1.447,1.24,.051,-.218,.783,39)
        elif name=='switch':
            growl(motors,offset,dur,'hero',[(0,.723,.734),(.563,.664,.76),
                 (1.172,.761,.927),(dur,.893,.988)],.219,
                 [(0,-.265),(.923,-.397),(dur,-.177)])
            growl(motors,offset,dur,'modern',[(0,.871,.819),(.917,.693,.888),
                 (dur,.728,.689)],[(0,.093),(1.091,.193),(dur,.041)],
                 [(0,.216),(1.139,.494),(dur,.613)])
            turbine_wake(fx,st+.068,1.311,.076,-1)
            old.rush(fx,st+1.068,.836,.132,-1)
            old.shift(fx,st+1.539,-.115,.161)
        elif name=='lime':
            growl(motors,offset,dur,'modern',[(0,.794,.681),(.378,.617,.759),
                (.959,.656,.812),(1.479,.725,.951),(dur,.851,.968)],
                .281,[(0,-.118),(.991,.033),(dur,.243)])
            valve(fx,st+.124,1.58,.082,.067,44.,59.)
            old.kerb(fx,st+.419,.647,.131,-.326)
            water(fx,st+.713,1.069,.071,-.197,67)
        elif name=='sparks':
            growl(motors,offset,dur,'hero',[(0,.848,.929),(.527,.694,.906),
                (1.672,.72,.963),(2.487,.798,.971),(3.488,.85,.965),(dur,.917,.987)],
                .226,[(0,.236),(2.712,.267),(dur,.037)],wet=.164)
            growl(motors,offset,dur,'modern',[(0,.861,.939),(1.381,.711,.877),
                (2.311,.691,.892),(2.89,.63,.689),(dur,.676,.56)],
                [(0,.057),(1.887,.142),(2.635,.176),(dur,.037)],
                [(0,-.196),(2.661,-.473),(dur,-.783)],wet=.119)
            titanium(fx,st+.027,d-.055,.139,-.127,1.,92)
            old.rush(fx,st+2.743,1.343,.122,1)
            bleed(fx,st+.338,.651,.109,.067,1321.,9270.)
            bleed(fx,st+2.345,.874,.137,-.089,551.,8461.)
        elif name=='pink':
            growl(motors,offset,dur,'modern',[(0,.797,.681),(.369,.599,.307),
                (.518,.787,.941),(.804,.656,.497),(1.37,.589,.397),
                (1.814,.738,.874),(dur,.829,.937)],.281,
                [(0,.219),(1.282,.086),(dur,.236)],(.394,))
            shift(fx,st+.316,.184,.153,True)
            old.skid(fx,st+.079,.682,.059,.136)
            bleed(fx,st+.44,.506,.11,.146)
            old.kerb(fx,st+1.331,.469,.101,-.34)
            inverter(fx,st+.619,1.497,.033,.118,1004.,593.)
        elif name=='blue':
            growl(motors,offset,dur,'hero',[(0,.818,.804),(.5,.738,.891),
                (1.134,.819,.927),(dur,.924,.97)],.22,
                [(0,.333),(1.194,.22),(dur,.084)])
            growl(motors,offset,dur,'modern',[(0,.837,.88),(.743,.729,.938),
                (dur,.663,.76)],[(0,.171),(.753,.227),(dur,.041)],
                [(0,-.37),(.751,-.451),(dur,-.776)])
            old.rush(fx,st+.748,.834,.114,1)
            titanium(fx,st+.313,1.311,.063,-.339,.843,42)
            water(fx,st+.191,1.337,.063,.177,49)
        elif name=='duel':
            # Claude is to camera right at the pass. Start the two sources
            # close together, separate under pressure, then let the right fade.
            near=LEAD-offset
            growl(motors,offset,dur,'hero',[(0,.856,.938),(.58,.658,.831),
                (1.172,.677,.927),(1.641,.801,.969),(1.712,.673,.913),
                (2.326,.722,.943),(near,.859,1.),(3.663,.911,.977),(dur,.893,.986)],
                [(0,.18),(1.313,.214),(near,.309),(3.672,.321),(dur,.237)],
                [(0,-.261),(1.846,-.413),(near,-.343),(dur,-.224)],(1.647,))
            growl(motors,offset,dur,'modern',[(0,.831,.937),(.692,.55,.644),
                (1.792,.611,.857),(2.423,.669,.924),(near,.641,.879),
                (3.617,.583,.71),(dur,.543,.626)],
                [(0,.203),(1.891,.249),(near-.331,.284),(near,.201),
                 (near+.369,.095),(dur,.034)],
                [(0,.254),(1.141,.342),(near,.593),(dur,.796)])
            inverter(fx,st+.455,2.761,.067,-.237,552.,1517.)
            metal(fx,st+1.581,.131,1248.,-.308,.133)
            bleed(fx,st+1.594,.674,.129,-.184)
            titanium(fx,st+.03,3.828,.081,.228,.81,51)
            old.rush(fx,LEAD+.054,1.168,.237,-1)
            pressure(fx,LEAD,.253)
        else:
            raise ValueError(name)


def pressure(dst,at,level):
    """A short unpitched front, useful independently of which score is fitted."""
    t=time(.798)
    low=noise(t,38,152)+noise(t,119,447)*.54
    low+=noise(t,539,2246)*.216*np.exp(-34*t)
    low*=np.exp(-10.9*t)*env(t,.012,.102)
    put(dst,low,at,level)


def edge_details(motors,fx,air):
    reset(639951)
    # Normal-speed spray glints, corresponding to the thermal wake animation.
    for sec,d,v,p in [(13.4,.39,.053,.217),(20.17,.48,.039,-.29),
                      (26.26,.541,.064,.146),(29.41,.456,.053,-.171),
                      (32.,.683,.057,.161),(38.,.48,.048,-.209),
                      (47.79,.412,.046,.113),(52.,.65,.056,-.211)]:
        a=outtime(sec)
        titanium(fx,a-.43*d,d,v,p,.77,51)
    for marker,pan in [('GPT-3',1),('GPT-4',-1),('GPT-5',1),('GLM',1),('MiniMax',1)]:
        # The cut back from a close shot to real speed is short. Give the wake
        # a precise center even when only a few normal frames are exposed.
        old.rush(fx,PASS[marker]+.029,.709,.075,-pan)
    # Keep the front acceleration and finish energetic in a music-free stem.
    pressure(fx,LAUNCH+.007,.249)
    bleed(fx,LAUNCH+.037,.341,.088,.122)
    for t,side in FLYBY:
        old.rush(fx,t+.011,.774,.075,side)
    # A pressure wave and a rolling wave of cheering, never a pitched jingle.
    pressure(fx,STRIPE,.408)
    old.rush(fx,STRIPE+.043,.931,.161,1)
    old.crowd(air,STRIPE-.381,4.249,.097,.665)
    # The first grandstand swells when #63 clears the leader. The second
    # opens wider down the main straight and is still louder over the line.
    old.crowd(air,LEAD-.093,4.93,.078,.55)
    old.crowd(air,LEAD+1.794,3.838,.045,1.719)
    titanium(fx,STRIPE-.132,.78,.053,-.076,.827,51)
    for k,at in enumerate((STRIPE+.082,STRIPE+.24,STRIPE+.611,STRIPE+1.539)):
        metal(fx,at,[.087,.066,.059,.044][k],rand(1570.,2631.),rand(-.61,.61),.123)
    old.switch(fx,CARD+.01,.162,.034,.692)
    # A quiet stadium and wind release leave room under the final title.
    noise_curtain(air,CARD-.18,D-CARD+.18,.036,spread=.73,wet=.37)
    reinforce(air)


# Same emitter ordering and random draws as highspeed_fx.ejected(). A small
# selection of bright grains is translated back from physical t in [0,.25]
# through the exact photographic inverse ramp. No repeated or frozen samples.
HOT={'GPT-5','GPT-6.3','GLM','Kimi','MiniMax','Claude'}


def visible_grains(p,hot):
    r=random.Random(5237+p.car*111+int(hot))
    speed=kph(p.start_original+.125)/3.6
    count=(191 if p.name=='GPT-6.3' else 134) if hot else 1280
    draws=[]
    for j in range(count):
        side=r.choice((-1,1))
        rear=hot or j%5!=0
        r.random() # lateral position
        if not rear:
            r.random()
        pull=speed*(r.uniform(.51,.98) if hot else r.uniform(.26,.67))
        at=r.uniform(-4.5/max(2.,pull),.25)
        for k in range(6): # drift, lift, start height, gravity, radius and tail
            r.random()
        bright=r.uniform(7.,36.) if hot else r.uniform(.18,2.38)*(3.67 if j%23==4 else 1.)
        if .009<at<.243:
            local=p.inverse(at*FPS)/FPS
            if .134<local<p.end-p.start-.168:
                draws.append((bright,local,j,side))
    selected=[]
    for a in sorted(draws,reverse=True):
        if all(abs(a[1]-k[1])>.082 for k in selected):
            selected.append(a)
            if len(selected)>=(10 if hot else 13):
                break
    return sorted(selected,key=lambda k:k[1])


def grain_foley(action):
    reset(630916)
    for p in PORTRAITS:
        for hot in ((False,True) if p.name in HOT else (False,)):
            for intensity,offset,j,side in visible_grains(p,hot):
                at=p.start+offset
                pan=SIDES[p.name]*.168+side*.214
                if hot:
                    # Contact and a very short metallic tail. Use the camera
                    # side for the contact, the particle side for the debris.
                    metal(action,at,.049*intensity/36.,rand(1460.,3427.),pan,.068)
                    t=time(rand(.027,.081))
                    y=noise(t,3460.,11393.)*np.exp(-83*t)*env(t,.0009,.011)
                    put(action,y,at+.003,.076*intensity/36.,side*.438)
                else:
                    t=time(rand(.017,.067))
                    f=rand(1243.,4117.)
                    q=f*t*(1.+.097*t/t[-1])
                    y=.42*sine(q)+noise(t,.71*f,1.92*f)*.73
                    y*=env(t,.001,.01)*np.exp(-6.5*t/t[-1])
                    put(action,y,at,.051*intensity/8.74,pan)


def place_portraits(motors,action):
    # The composition reserves 15–16% of the image for type on alternating
    # sides. A restrained balance follows the photographed vehicle center.
    for part in CLOSE.values():
        s,g=win(part.a,part.b,.318,.317)
        u=np.clip((np.arange(s.start,s.stop)/SR-part.a)/(part.d-1/FPS),0.,1.)
        v=.66*u+.34*u*u*(3.-2.*u)
        a,b,z0,z1=RIGS[part.name][:4]
        az=np.deg2rad(a+(b-a)*v)
        side=SIDES[part.name]
        footprint=side*(.158-.013*np.sin(pi*v)+.006*(1.-2.*v))
        drift=g*footprint*(1.177+.173*np.sin(abs(az)))
        for stem,ratio in ((motors,1.),(action,.65)):
            stem[s,0]*=np.sqrt(1.-ratio*drift)
            stem[s,1]*=np.sqrt(1.+ratio*drift)


def stage(cars,action,air):
    # Early reflections only on the near camera. Retain the rendered stereo
    # Doppler and grandstand delays from the two normal-speed camera passes.
    reset(630211)
    cars=room(cars,.39,.051,162,3799,.012).astype('float32')
    action=room(action,.628,.087,219,4586,.015).astype('float32')
    air=room(air,1.034,.071,147,3909,.035).astype('float32')
    for f,g,q in ((155.,1.34,1.04),(522.,-1.57,1.07),(1472.,-.61,1.176),
                               (3339.,-.99,1.24)):
        cars=peak_eq(cars,f,g,q).astype('float32')
    action=peak_eq(hp(action,33.),3490.,-1.31,1.13).astype('float32')
    air=hp(air,39.).astype('float32')
    lens=curve([(0,1.78),(2.124,1.776),(2.642,1.577),(3.93,1.431),(5.774,1.56),
          (6.167,1.62),(7.67,1.533),(8.31,1.58),(9.436,1.53),(11.582,1.64),
          (13.377,1.51),(13.761,1.53),(15.881,1.197),(16.291,1.124),
          (16.925,1.161),(17.038,.121),(17.449,.117),(17.548,1.471),
          (19.918,1.407),(20.386,1.174),(35.146,1.223),(35.612,1.276),
          (39.211,1.267),(39.598,1.723),(40.248,1.624),(41.282,1.756),
          (41.707,1.397),(45.701,1.374),(46.452,1.304),(49.491,1.404),
          (53.739,1.253),(54.247,1.403),(56.677,1.342),(57.698,1.145),
          (58.561,1.336),(62.483,1.432),(64.569,1.537),(65.688,1.428),
          (68.709,1.376),(70.602,1.539),(72.287,1.349),(80.9,1.337),
          (83.789,1.281),(86.982,1.396),(88.42,1.253),(92.496,1.458),
          (95.414,1.477),(96.756,1.505),(97.693,1.747),(98.291,1.61),
          (99.483,1.69),(100.123,1.276),(104.213,1.346),(106.447,1.316),
          (108.881,1.411),(113.814,1.434),(114.647,1.127),(116.168,1.266),
          (118.521,1.344),(118.81,.529),(118.944,.559),(LEAD,1.228),
          (119.632,1.233),(120.491,1.36),(123.473,1.394),(STRIPE-.04,.856),
          (STRIPE+.154,1.141),(125.141,1.245),(126.471,1.05),(126.912,.043)])
    for a in LAMPS:
        patch(lens,a-.016,a+.063,.68,.063,.122)
    # Use modest distributed level offsets to retain each mechanical voice
    # without turning all of the character passages into the same loud drone.
    spot={'GPT-3':1.076,'GPT-4':1.27,'GPT-5':1.05,'GPT-6.3':1.065,
          'DeepSeek':1.224,'Grok':1.164,'GLM':1.041,'Qwen':1.028,'Muse':1.014,
          'Kimi':.982,'MiniMax':1.121,'Gemini':1.068,'Claude':1.002}
    body_width=np.full(N,1.23,np.float32)
    fx_width=np.full(N,1.15,np.float32)
    fader=curve([(0,1.23),(.61,1.417),(5.906,1.477),(7.69,1.431),
        (10.159,1.547),(13.429,1.516),(13.83,1.714),(16.952,1.668),
        (17.063,1.233),(17.41,1.276),(17.54,1.556),(19.29,1.581),
        (20.156,1.551),(39.397,1.519),(41.583,1.621),(65.591,1.537),
        (71.21,1.639),(72.188,1.553),(83.751,1.484),(87.895,1.564),
        (98.228,1.506),(104.017,1.572),(116.044,1.553),(118.537,1.567),
        (118.802,.552),(118.93,.574),(LEAD,1.561),(123.623,1.468),
        (STRIPE,1.594),(124.924,1.329),(126.793,1.356),(127.227,.072)])
    aw=curve([(0,.893),(1.,.962),(16.893,.907),(17.061,.36),
           (17.491,.417),(17.658,1.124),(23.091,1.015),(39.74,1.049),
           (57.481,.883),(64.734,1.093),(69.713,1.069),(71.263,1.168),
           (72.417,1.036),(115.8,.981),(118.667,.874),(118.918,.39),
           (LEAD+.02,1.018),(123.481,1.057),(124.538,1.317),
           (126.33,1.149),(126.791,.738),(127.78,.55),(D-.015,0.)])
    for k,s in CLOSE.items():
        patch(lens,s.a,s.b,spot[k],.317,.277)
        patch(body_width,s.a,s.b,.582 if k in ('Kimi','Gemini') else .467,.419,.386)
        patch(fx_width,s.a,s.b,.674,.351,.388)
        patch(aw,s.a,s.b,.911,.33,.32)
    for s in MACRO.values():
        patch(body_width,s.a,s.b,.67,.189,.161)
        patch(fx_width,s.a,s.b,.749,.186,.177)
    cars=width(gain(cars,lens),body_width)
    action=width(gain(action,fader),fx_width)
    action+=gain(air,aw)
    place_portraits(cars,action)
    # A single wide-band control on the effects stem keeps the starter,
    # transients and the two loudest trackside flybys inside the delivery mix.
    combined=cars+action
    body=follow(combined,.189)
    common=np.maximum(body/.355,1.)**(-.337)
    common*=curve([(0,0.),(.022,1.),(D-.517,1.),(D-.004,0.)])
    return gain(cars,common),gain(action,common)


def sources():
    motors,action,air=conform()
    macro(motors,action,air)
    for part in CLOSE.values():
        portrait(motors,action,air,part)
    return motors,action,air


def render(base=None):
    parts=sources() if base is None else base
    slowed(*parts)
    edge_details(*parts)
    grain_foley(parts[1])
    motors,foley=stage(*parts)
    cache_write('motor',motors)
    cache_write('fx',foley)
    full=motors+foley
    for s in PARTS:
        print(f'{s.a:7.2f} {s.name or "real time":>10s}',*[round(float(db(rms(x[s.i:s.j]))),2) for x in (motors,foley,full)])
    return motors,foley


if __name__=='__main__':
    render()
