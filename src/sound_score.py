"""Late Apex / 破风，原创配乐，60 seconds at 120 BPM.

An upward fifth and a falling minor third recur through the grid. After the
last pass the falling third turns into a F-major ascent. Short pitched notes
and hits come from an offline CC0 single-note bank, not phrases or loops.
The oscillator, transient, bass, hybrid drum, riser and room layers are
synthesized here. See assets/sound/sample-sources.json and VSCO2-LICENSE.txt.
"""
import numpy as np
import soundfile as sf
from scipy import signal, ndimage
from sound_dsp import (CACHE, ROOT, SR, blank, ease, env, freq, hp, idx, lp, noise,
                       peak_eq, put, rand, rms, rng, room, save, sine, summarize, time, unit)
from fractions import Fraction
from functools import lru_cache
from collections import defaultdict

DUR=60
BANK=ROOT/'assets'/'sound'
NAMES='kick perc pulse bass brass strings synth accents'.split()
NOTES=defaultdict(dict)
for path in sorted(BANK.glob('*.flac')):
    inst,note=path.stem.split('_')
    if inst=='perc':
        NOTES[inst][note]=path
    else:
        number=24+12*int(note[-1])+dict(C=0,D=2,E=4,F=5,G=7,A=9,B=11)[note[0]]+int('s' in note)
        NOTES[inst][number]=path


@lru_cache(None)
def sample(inst,note,speed=1.):
    root=note
    if inst!='perc':
        root=min(NOTES[inst],key=lambda x: abs(x-note))
        speed*=2**((note-root)/12)
    x,sr=sf.read(NOTES[inst][root])
    frac=Fraction(SR/sr/speed).limit_denominator(768)
    y=signal.resample_poly(x,frac.numerator,frac.denominator)
    window=idx(.008)
    lev=rms(y[:(len(y)//window)*window].reshape(-1,window),1)
    onset=np.argmax(lev>.245*lev.max())*.008
    if inst=='perc':
        onset=min(onset,.073)
        norm=.19/max(.08,np.max(lev))
    elif inst in ('vlnsp','cellosp','cellosp2','tbnst'):
        onset+=.032
        norm=.36/np.max(lev)
    else:
        norm=.29/max(.065,np.percentile(lev,66))
    return (hp(y,32)*norm,onset)


def note(bus,inst,at,n,d,v,p=0.,release=None,speed=1.,reverse=False):
    x,attack=sample(inst,n,speed)
    if inst=='perc':
        if release is None:
            release=min(.31,d*.41)
    elif inst.endswith(('sp','sp2','st')):
        if release is None:
            release=min(.086,d*.481)
    elif release is None:
        release=min(.274,d*.34)
        attack+=.026
    dur=min(d+attack+release*.5,len(x)/SR)
    t=time(dur)
    gain=env(t,.0016,release)
    y=x[:len(t)]
    if reverse:
        put(A[bus],y[::-1]*gain,at-dur,v,p)
    else:
        put(A[bus],y*gain,at-attack,v,p)


def hit(at,name,v,d=.81,p=0.,speed=1.,reverse=False):
    note('perc','perc',at,name,d,v,p,speed=speed,reverse=reverse)


def kick(at,v=1.,pitch=1.,heavy=False):
    # A short pitched beater and then a cleaner low head. Use one gain
    # envelope to clear the bass instruments on every attack.
    t=time(.527)
    q=pitch*(46.6*t-.714*np.exp(-123*t)-1.453*np.exp(-46*t))
    a=.756 if heavy else .978
    y=sine(q)+.296*sine(q*2+.045)*np.exp(-9*t)
    y=np.tanh(1.67*y)*np.exp(-t*14.4*a)
    y+=.49*noise(t,126,742)*np.exp(-t*43)+.31*noise(t,914,6245)*np.exp(-t*162)
    put(A['kick'],y*env(t,.0008,.043),at,v*.834)
    if heavy:
        hit(at+.006,'bass1',1.31*v,.98,-.17,.89)
        hit(at+.017,'bass2',1.117*v,1.21,.19,1.087)
        hit(at+.004,'large1',1.42*v,.421,-.046,.86)
    n=idx(at)
    if 0<=n<len(DUCK):
        g=1.-.77*ease(.208,.026,t)**1.66*min(v,1.)
        i=min(len(DUCK)-n,len(t))
        DUCK[n:n+i]=np.minimum(DUCK[n:n+i],g[:i])


def snare(at,v=1.,deep=False):
    t=time(.423)
    f=157 if deep else 184
    q=t*f-.31*np.exp(-t*139)
    head=(sine(q)+.64*sine(q*1.637))*np.exp(-32*t)
    rattle=noise(t,641,7404)*np.exp(-t*20)*.69
    x=(head+rattle)*env(t,.001,.052)
    put(A['perc'],np.tanh(2.01*x),at,.318*v,.022)
    hit(at-.001,'snare1' if rand()<.51 else 'snare2',v*1.61,.48,-.125,rand(.73,.87))
    hit(at+.017,'snare3',v*1.04,.49,.176,.853)
    if deep:
        hit(at+.009,'large2',v*1.38,.713,.266,.73)
        hit(at-.019,'rim',v*.702,.39,-.433,.784)


def hats(at,v,p,open_=False):
    d=.238 if open_ else .087
    t=time(d)
    q=rand(451,523)*t
    metallic=sine(q*6.74+.31*sine(q*7.7))+.64*sine(q*9.13+.21*sine(q*6.1))
    y=noise(t,6144,14240)+.377*hp(metallic,5184)
    y*=env(t,.001,.02)*np.exp(-5.57*t/d)
    put(A['perc'],y,at,.079*v,p)


def crash(at,v):
    hit(at,'crash',.571*v,2.44,-.621,.864)
    hit(at+.017,'susp',.478*v,2.97,.635,1.02)
    hit(at+.022,'anvil',.21*v,.72,.071,.664)


def sub(at,n,d,v,attack=.004,tail=.083):
    t=time(d+.02)
    q=freq(n)*t
    y=sine(q)+.237*sine(q*2.+.083)+.073*sine(q*3.+.034)
    put(A['bass'],y*env(t,attack,tail),at,.642*v)


def drive(at,n,d,v,growl=.56):
    """Palm-muted bowed bass doubled by an asymmetric pulse. Single mono sub."""
    t=time(d+.018)
    g=env(t,.0037,min(.069,d*.29))
    f=freq(n)
    q=f*t-.091*np.exp(-t*59.)
    sub(at,n,d,v*.747,tail=min(.068,d*.34))
    for side in (-1.,1.):
        p=q*(1.+side*.0048)+.014*sine(3.3*t)
        reed=np.tanh(1.36*sine(2*p+.131*sine(3*p))+.573*sine(5*p+.077))
        saw=2.*((p*2.005+side*.023+.21)%1)-1.
        bark=np.tanh((reed+.55*saw+.822*sine(p))*3.45)
        dark=lp(bark,312)
        bright=lp(bark,1739+811*growl)
        color=.088+growl*(.167+.676*np.exp(-19.*t))
        body=hp(dark+(bright-dark)*color,79.)
        put(A['bass'],body*g*(.741+.285*np.exp(-12*t)),at,.236*v,.563*side)


def halo(at,chord,d,v,cold=False):
    # Drifting multi-voice synth string support. The harmonics swell once.
    t=time(d+.32)
    a=env(t,min(.298,d*.34),min(.721,d*.48))
    for j,n in enumerate(chord):
        f=freq(n)
        for side in (-1.,1.):
            x=np.zeros_like(t)
            for detune in (rand(.0015,.003),rand(-.002,-.0001),rand(.0031,.0075)):
                p=f*t*(1.+detune*side)+rand()+.052*sine(t*rand(.31,.81)+rand())
                x+=sine(p)+.44*sine(2*p+.063)+.23*sine(3*p-.06)
                x+=.14*sine(4*p+.049)+(.058 if cold else .24)*(2*(p%1)-1)
            x=unit(lp(x,1719 if cold else 2796))
            breath=.83+.17*sine(.34*t+j*.21+rand())
            put(A['synth'],x*a*breath,at-.029,v*.109*(.894**j),side*.779)


def spark(at,n,d,v,p=0.):
    t=time(d)
    f=freq(n)
    w=f*t
    struck=sine(w+.217*sine(2.001*w)*np.exp(-t*24))
    struck+=.368*sine(w*2.006+.012)*np.exp(-t*6.8)
    struck+=.137*sine(w*3.127+.089)*np.exp(-t*12.7)
    struck+=.068*noise(t,1260,6108)*np.exp(-t*51)
    y=struck*np.exp(-t*5.8/d)*env(t,.0019,min(.135,d*.21))
    put(A['synth'],y,at,v,p)


def lift(end,d,v,reverse=False):
    t=time(d)
    a=t/d
    if reverse:
        a=1.-a
    g=(a**2.21)*env(t,.017,.019)
    for side in (-1.,1.):
        x=.35*noise(t,84,491)+.14*noise(t,378,1984)+.084*noise(t,2931,11210)*a
        for j in range(7):
            f=27.5*2**(j-2.5+4.67*a)
            p=np.cumsum(f)/SR
            y=sine(p+rand())*np.exp(-.5*(np.log2(f/331.)/.99)**2)
            x+=.143*y
        put(A['accents'],x*g,end if reverse else end-d,v*.552,side*(.75-.381*a))


def boom(at,n,v,d=2.3):
    t=time(d)
    pitch=freq(n)
    p=t*pitch-2.91*np.exp(-t*23.8)
    y=sine(p)+.43*sine(2.02*p+.041)+.21*noise(t,41,166)
    g=env(t,.013,.19)*np.exp(-t*6.6/d)
    put(A['accents'],y*g,at,.816*v)
    for side in (-1.,1.):
        e=.26*noise(t,74,386)+.16*noise(t,401,2162)+.054*noise(t,2633,7432)
        put(A['accents'],e*g,at+.011,v*.63,side*.88)


def low(at,n,d,v):
    """Dark unison, with slightly separated attacks and high fifth."""
    note('brass','tuba',at+.007,n,d,v*.864,-.197)
    note('brass','tbn',at-.009,n+12,d,v*.869,.214)
    note('brass','horn',at+.024,n+19,d*.962,v*.582,-.422)
    if d<.97:
        note('brass','tbnst',at,n,d*.941,v*1.18,.321)
        note('brass','tbnst',at+.019,n+12,d*.92,v*.88,-.29)


def call(at,n,d,v,open_=False):
    """The hero line, middle and upper registers voiced separately."""
    note('brass','horn',at-.012,n-12,d,v*.894,-.219)
    note('brass','tbn',at+.022,n-12,d*.96,v*.49,.386)
    note('strings','vlnsus',at,n,d,v*.48,-.394)
    if open_:
        note('brass','trumpet',at+.012,n,d*.949,v*.534,.071)
        note('strings','vlnsus',at+.028,n+12,d,v*.287,.436)
    t=time(d+.066)
    p=t*freq(n)-.091*np.exp(-49*t)+.032*sine(t*5.6)*ease(0.,.41,t)
    for side in (-1.,1.):
        q=p*(1.+.0027*side)+rand()
        y=sine(q)+.39*sine(2.0*q+.061)+.16*sine(3*q+.034)
        y+=.31*lp(2*((q*1.0004+.017)%1)-1,2429.)
        y*=env(t,.036,min(.139,d*.29))
        put(A['synth'],y,at,.097*v,side*.51)


def chord(at,d,base,ch,v=1.,trem=False):
    halo(at,ch,d,v*.6)
    note('strings','cellosus',at+.019,base+12,d,v*.61,.391)
    note('strings','cellosus',at-.017,base+19,d,v*.384,.062)
    for j,n in enumerate(ch):
        ins='vlntrem' if trem and j%2 else 'vlnsus'
        if n<55:
            ins='cellosus'
        note('strings',ins,at+rand(-.022,.022),n,d,v*.347,[.12,-.21,-.54,.427,-.68][j%5])


def motor(at,root,ch,v=1.,variant=0,high=.6,stop=16):
    """Interlocking 3+3+2 spiccato strings and sub pulses in a two-second bar."""
    cells=[
        (0,0,7,12,0,7,10,7,0,7,12,15,12,7,10,7),
        (0,7,12,7,0,12,7,12,0,0,7,12,7,12,7,0),
        (0,0,12,7,0,7,12,7,0,7,12,0,7,0,12,7),
        (0,7,12,12,0,7,7,12,0,12,7,12,0,7,12,7)]
    # Only the first minor-key figure introduces a minor third. Other
    # accents move through chord tones to keep the wide shots harmonically open.
    group=[0,3,6,8,11,14]
    for i,step in enumerate(cells[variant%4][:stop]):
        when=at+i*.125
        first=i in group
        weight=(1. if first else (.62 if i%2==0 else .41))*rand(.94,1.04)
        n=root+12+step
        alt=(i+variant)%3==2 and 39<n<57
        note('pulse','cellosp2' if alt else 'cellosp',when+rand(-.006,.006),n,
             .168 if first else .134,v*weight*.886,rand(.139,.481))
        if first:
            note('pulse','cellosp',when+.009,root+12+7*(i in (3,11)),
                 .185,v*.57,-.222)
        if i in group or i%4==2:
            index=[0,2,1,0,3,1,2,1][(i+variant)%8]%len(ch)
            violin=ch[index]
            note('pulse','vlnsp',when+rand(-.005,.012),violin,.193,
                 v*high*(.69 if first else .33),-.514)
        if i in group:
            length=.277 if i in (0,8) else .17
            drive(when,root+(12 if i in (3,11) and variant%2 else 0),length,
                  v*(.89 if i in (0,8) else .63),.74 if first else .43)


def kit(at,v,variant=0,heavy=False,stop=16):
    patterns=[[0,3,6,8,14],[0,3,7,10,14],[0,4,6,8,11,14],[0,6,8,11,13,15]]
    for i in patterns[variant%4]:
        if i<stop:
            kick(at+i*.125,v*(1. if i%4==0 else .72),.963+rand(0,.06),heavy and i==0)
    for i in [4,12]:
        if i<stop:
            snare(at+i*.125,v*(.82 if i==4 else .91),heavy)
    for i in range(stop):
        if i%2==0 or rand()<.56:
            when=at+.125*i+rand(-.004,.005)
            hats(when,v*(1.04 if i%4==2 else .537),(-1)**i*rand(.19,.56),i in (6,14))
        if i in (3,6,11,14):
            hit(at+.125*i+.017,'large1' if i<8 else 'large2',v*.96,.5,.40*(-1)**i,rand(.78,1.21))
    if heavy:
        hit(at,'brake',v*.32,.676,-.27,.491)


def roll(at,d,v,count=12):
    for i in range(count):
        q=i/count
        when=at+q*d
        hit(when+rand(-.006,.005),'snare1' if i%2 else 'snare2',
            v*(.26+1.52*q*q),.19,.287*(-1)**i,.76+.32*q)
        if i%2==0:
            hit(when,'large2',v*(.15+.79*q),.24,.184,.9+.13*q)


def intro():
    # First ignition is dry. Music enters under the V8, then under the
    # succession of homologations. The last five notes use the lamp clock.
    halo(.448,[41,48,53,60],3.69,.48,True)
    boom(.589,29,.578,2.338)
    sub(.598,29,1.614,.42,.033,.514)
    note('strings','cellosus',.694,41,1.64,.47,.237)
    note('brass','horn',.693,53,1.51,.221,-.327)
    spark(.626,65,1.83,.226,-.119)
    for at,n,v in [(1.739,72,.14),(2.533,68,.196),(3.974,67,.151),
                   (4.509,65,.286),(5.366,72,.19),(5.821,77,.145)]:
        spark(at,n,1.17,v,rand(-.49,.49))
    low(2.51,29,.783,.523)
    kick(2.495,.633)
    hit(2.495,'bass3',.75,.739,.33,.91)
    sub(2.511,29,1.85,.395,.029,.57)
    halo(2.534,[48,53,60,67],2.41,.415,True)
    for k in range(8):
        n=[41,48,53,48][k%4]
        note('pulse','cellosp',2.504+k*.25,n,.171,.165+k*.03,.218)
    low(4.484,25,.918,.56)
    kick(4.5,.717)
    note('strings','vlntrem',4.39,68,1.718,.445,-.448)
    sub(4.49,25,1.43,.523,.021,.322)
    halo(4.473,[49,56,60,65],1.55,.549,True)
    lift(5.969,1.81,.456)
    boom(6.009,29,.723,2.41)
    low(6.008,29,.774,.687)
    halo(6.04,[41,48,53,60,67],2.974,.641,True)
    note('strings','vlntrem',6.098,77,3.09,.426,-.29)
    note('strings','vlntrem',6.538,72,2.756,.391,.31)
    for j,at in enumerate((6.3,7.,7.7,8.4,9.1)):
        pitch=[41,41,48,48,52][j]
        drive(at,pitch-12,.24,.544+.064*j,.471)
        hit(at+.004,'bass3',.497+.098*j,.359,.146,.68+.056*j)
        for i in range(4 if j<4 else 2):
            note('pulse','cellosp',at+.175*i,pitch+(7 if i%2 else 0),
                .141,.221+j*.079,.34)
            if j>=2:
                note('pulse','vlnsp',at+.175*i,60+(5 if i%2 else 0),
                    .124,.243+.051*j,-.322)
    lift(9.466,2.467,.661)
    roll(8.41,.997,.502,11)
    hit(9.458,'susp',.341,1.749,.28,.778,True)


def launch():
    fm=[53,60,65,68]
    for j,(n,ch) in enumerate([(29,fm),(29,[53,60,65,67]),(25,[53,56,61,68])]):
        at=10.+2*j
        kit(at,.841+.051*j,j,j==0)
        motor(at,n,ch,.862+.052*j,j,.451+.18*j)
        chord(at,1.92,n,ch,.579+.053*j,j==2)
        low(at,n,.696 if j!=1 else 1.15,.71)
        for k in [3,6,11,14]:
            spark(at+.125*k,ch[(k+j)%4]+12,.267,.106,(-1)**k*.53)
    boom(10.,29,.83,1.95)
    crash(10.,.947)
    lift(10.,1.32,.721,True)
    for at,n,d,v in [(10.,65,.683,.784),(10.75,72,1.043,.86),(12.,68,.813,.889),
                     (13.,67,.619,.847),(13.754,65,.247,.774),(14.,68,1.21,.876),
                     (15.252,72,.433,.78),(15.756,73,.627,.881)]:
        call(at,n,d,v)
    hit(13.25,'anvil',.266,.553,.42,.778)
    roll(15.006,.977,.673,8)
    kick(16.,.89)
    drive(16.,27,.339,.766,.8)
    low(16.,27,.437,.817)
    lift(16.447,1.426,.689)
    # A broad held interval at the trackside camera. The top two octaves
    # and the center channel are left to the passing pack.
    boom(16.482,29,.596,2.11)
    sub(16.494,29,2.283,.452,.174,.493)
    halo(16.517,[41,48,60],1.937,.443,True)
    note('strings','vlntrem',16.783,65,2.076,.351,-.421)
    for at,n in [(17.001,65),(18.013,72),(18.517,68)]:
        spark(at,n,1.01,.153,.391)
    roll(18.502,.494,.556,6)
    lift(18.968,.854,.58)


def first_sector():
    for j,(n,ch) in enumerate([(29,[53,60,65,68]),(27,[51,58,62,67])]):
        at=19+2*j
        motor(at,n,ch,.893,j+2,.837)
        kit(at,.918,j+2,j==0)
        low(at,n,.47,.879)
        low(at+.775,n,.416,.587)
        chord(at,1.837,n,ch,.719,j==1)
    crash(19.,.811)
    for at,n,d,v in [(19.,65,.69,.818),(19.751,72,.94,.869),
           (20.751,68,.233,.77),(21.,70,.662,.811),(21.75,67,.462,.769),
           (22.248,65,.224,.726),(22.504,63,.416,.69)]:
        call(at,n,d,v)
    roll(22.01,.961,.683,10)
    lift(22.969,1.43,.646)
    # The camera rises at the hairpin. A broad first statement of the
    # destination melody replaces the lower, percussive ostinato.
    crash(23.,.932)
    kick(23.,.941,1.,True)
    boom(23.,25,.628)
    for at,n,ch in [(23.,25,[53,56,61,68]),(25.,27,[51,58,63,67])]:
        chord(at,2.13,n,ch,.992)
        sub(at,n,1.923,.721,.016,.181)
        low(at,n,1.677,.811)
        for j in range(16):
            k=[0,1,2,3,2,1,3,2][j%8]
            high=ch[k]+12
            amp=1. if j in (0,3,6,8,11,14) else .483
            spark(at+.125*j,high,.596,amp*.151,.56*sine(j/7))
            if j%2==0:
                note('pulse','vlnsp',at+.125*j,ch[k]+7*(j%4==2 and k==2),.211,
                    .448*amp,-.397)
                note('pulse','cellosp',at+.125*j,n+12+7*(j%4==2),.218,.498,.319)
                hats(at+.125*j,.579,.346,j%4==2)
        if at>23:
            kick(at,.829)
            kick(at+.766,.601)
        kick(at+1.48,.642)
        snare(at+1.,.695,True)
    for at,n,d,v in [(23.,65,.714,.918),(23.752,72,.667,.87),
        (24.5,73,.469,.878),(25.,75,.864,.902),(26.,70,.719,.81),
        (26.754,67,.623,.883)]:
        call(at,n,d,v,True)
    hit(27.004,'bass2',.833,1.25,.021,.946)
    low(27.,24,.436,.863)
    chord(27.,.523,24,[52,55,60,67],.76)
    kit(27.5,.892,2,True)
    motor(27.5,29,[53,60,65,68],.927,1,.92)
    chord(27.5,1.449,29,[53,60,65,68],.727,True)
    for at,n,d in [(27.5,65,.603),(28.25,68,.461),(28.752,72,.212),(29.,76,.721)]:
        call(at,n,d,.771)
    drive(29.5,24,.343,.812)
    roll(29.,.837,.892,12)
    hit(29.87,'susp',.628,1.911,.611,.86,True)
    lift(29.863,2.439,.788)


def straight():
    boom(30.,29,.812,2.017)
    crash(30.,.993)
    lift(30.,1.493,.662,True)
    for j,(base,ch) in enumerate([(29,[53,60,65,68]),(25,[53,56,61,68]),(27,[51,58,63,67])]):
        at=30.+2*j
        motor(at,base,ch,.974,[0,3,2][j],1.084)
        kit(at,.931+.049*j,[1,2,3][j],True)
        chord(at,1.884,base,ch,.867,j!=2)
        low(at,base,.716,.826)
        low(at+1.363,base,.377,.647)
        for k in range(16):
            index=[0,2,1,3,2,1,3,2][k%8]
            when=at+.125*k
            spark(when,ch[index]+12,.362,.088 if k%2 else .157,
                  (-1)**k*.67)
            if k in (2,6,10,14):
                hit(when,'rim',.573,.39,-.31,.67)
    for at,n,d in [(30.,65,.619),(30.747,72,.967),(31.743,68,.249),
        (32.,73,.673),(32.756,72,.481),(33.245,68,.629),(34.,70,.716),
        (34.754,75,.69),(35.502,74,.422)]:
        call(at,n,d,.892,True)
    roll(35.011,.922,.799,11)
    hit(35.964,'crash',.511,1.229,-.39,.688,True)
    # Brake-pedal rhythm is half time with four offbeat taiko answers.
    kick(36.,1.05,.925,True)
    boom(36.011,24,.832,1.571)
    chord(36.,1.78,24,[48,55,60,64],.714,True)
    for j,at in enumerate((36.,36.5,37.,37.754,38.254,38.621)):
        drive(at,24 if j<3 else 29,.245,.861,.778)
        low(at,24 if j<3 else 29,.284,.764)
        hit(at+.039,'large1' if j%2 else 'large2',1.673,.613,
            (-1)**j*.442,.734+j*.05)
        if j in (1,3,4):
            snare(at,.831,True)
    note('strings','vlntrem',37.49,77,1.357,.523,-.366)
    lift(38.926,1.59,.577)
    boom(39.,29,.584,2.142)
    sub(39.,29,2.481,.418,.059,.619)
    halo(39.,[41,48,53,60],2.793,.457,True)
    note('strings','cellosus',39.178,41,2.499,.414,.341)
    for at,n in [(39.241,65),(39.98,72),(40.762,68),(41.291,67),(41.527,65)]:
        spark(at,n,1.38,.142,-.322)
    lift(41.928,1.24,.593)
    roll(41.031,.89,.68,10)


def duel():
    boom(42.,25,.691,2.141)
    crash(42.,.926)
    for j,(base,ch) in enumerate([(25,[53,56,61,68]),(27,[51,58,63,67]),(24,[52,55,60,64])]):
        at=42.+2*j
        kit(at,.932-.041*j,3-j,j<2)
        motor(at,base,ch,.972-.042*j,1+j,1.031)
        chord(at,1.954,base,ch,.863,j==2)
        low(at,base,.683,.831)
        for k in (2,5,7,9,11,14):
            spark(at+.125*k,ch[k%4]+12,.422,.136,.53*(-1)**k)
    for at,n,d in [(42.,65,.68),(42.748,72,.496),(43.254,73,.658),
        (44.,75,.93),(45.,70,.724),(45.752,67,.223),(46.,64,.878),
        (47.,67,.479),(47.531,72,.364)]:
        call(at,n,d,.886,at<46)
    roll(46.98,.867,.761,12)
    lift(47.918,1.969,.711)
    hit(47.898,'crash',.42,1.335,.241,.823,True)
    # Duel. Carry just the pulse from 48 until the open fifth at 51.
    sub(48.043,24,2.398,.512,.093,.169)
    note('strings','vlntrem',48.082,67,2.577,.429,-.43)
    note('strings','vlntrem',48.429,76,2.116,.348,.411)
    for i,at in enumerate((48.126,48.814,49.401,49.826,50.154,50.4)):
        kick(at,.501+.054*i,.878)
        hit(at+.109,'bass3',.794,.224,.071,.581)
        spark(at,[65,72,68,67,64,72][i],.678,.201,.128*(-1)**i)
    lift(50.692,2.601,.793)
    hit(50.704,'susp',.533,2.481,.51,.78,True)
    # The overtake resolves the opening ascent. The finish changes its
    # final minor third into a major third over the original F pedal.
    crash(51.,1.04)
    boom(51.,25,.945,2.286)
    lift(51.,1.471,.791,True)
    for j,(base,ch) in enumerate([(25,[53,56,61,68]),(27,[51,58,63,67])]):
        at=51.+2*j
        kit(at,1.037,j,True)
        motor(at,base,ch,1.024,3-j,1.047)
        chord(at,2.055,base,ch,1.066,False)
        low(at,base,1.411,.928)
        for k in range(16):
            index=[0,1,2,3,2,1,3,2][k%8]
            spark(at+.125*k,ch[index]+12,.527,.138+.041*(k%2==0),
                  .65*sine(k/9))
    for at,n,d in [(51.,65,.703),(51.75,72,.686),(52.5,73,.464),
         (53.,75,.883),(53.99,79,.471),(54.517,75,.315)]:
        call(at,n,d,.981,True)
    roll(54.,.796,.864,12)
    lift(54.857,1.871,.579)
    hit(54.862,'crash',.611,1.781,-.194,.88,True)
    kick(55.,1.182,.954,True)
    boom(55.,29,1.147,3.38)
    crash(55.,1.27)
    lift(55.,2.376,.841,True)
    chord(55.,2.967,29,[53,60,65,69,72],1.149)
    sub(55.,29,2.497,.781,.041,.971)
    low(55.,29,2.61,.994)
    call(55.,77,2.15,1.004,True)
    # Short repeated fragments open out across stereo; the last three
    # notes answer the grid motif in the title card.
    for i,n in enumerate([53,60,65,69,72,77,81,84]):
        spark(55.012+.053*i,n,2.323,.174+.034*(i%3),.74*(-1)**i)
    note('strings','vlnsus',56.581,81,1.206,.511,.282)
    spark(57.165,72,1.216,.188,-.245)
    spark(57.567,77,1.341,.164,.218)
    kick(58.,.845,.928)
    boom(58.009,29,.68,1.974)
    low(58.019,29,.597,.687)
    hit(58.,'brake',.371,.967,-.031,.672)
    halo(57.943,[41,53,60,69],1.61,.753,True)
    for k,n in enumerate((65,72,81)):
        spark(58.014+k*.096,n,1.641,.259,.23*(k-1))


def render():
    global A,DUCK
    rng.bit_generator.state=np.random.default_rng(639455).bit_generator.state
    A={n:blank(DUR) for n in NAMES}
    DUCK=np.ones(idx(DUR),np.float32)
    intro()
    launch()
    first_sector()
    straight()
    duel()
    duck=ndimage.uniform_filter1d(DUCK,idx(.016))
    rooms={'perc':(.942,.143,156,7102),'pulse':(1.46,.139,197,6249),
           'brass':(2.29,.187,187,5183),'strings':(2.87,.231,206,5386),
           'synth':(3.69,.251,232,5914),'accents':(2.09,.174,181,5362)}
    amounts={'bass':.882,'brass':.254,'pulse':.221,'strings':.325,'synth':.376,'accents':.473}
    cut={'perc':59,'pulse':84,'brass':68,'strings':96,'synth':103,'accents':29}
    for name,x in A.items():
        if name in cut:
            x=hp(x,cut[name])
        if name in ('brass','pulse'):
            x=peak_eq(x,3290,-2.2,1.16)
        if name=='synth':
            echo=lp(hp(x,422),4142)
            for k in [1,2,3]:
                delay_n=idx(k*.375)
                x[delay_n:]+=echo[:-delay_n,::-1]*(.287**k)
        if name in rooms:
            x=room(x,*rooms[name])
        if name in amounts:
            x*=1.-(1.-duck[:,None])*amounts[name]
        save(CACHE/(name+'.wav'),x)
        summarize(name,x)
    A={}
    sample.cache_clear()


if __name__=='__main__':
    render()
