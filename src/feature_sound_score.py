"""Late Apex / 破风, feature score. 66 bars, 123 BPM, 264 independent beat marks.

All notes are scheduled in beats on an absolute sample clock. No source
picture time is used as an oscillator phase, playback speed, sustain length,
or metronome clock. The old cue's original melody returns in new voicings.
"""
import numpy as np
from scipy import ndimage

import sound_score as orch
from sound_dsp import (idx,time,freq,sine,env,rand,hp,lp,noise,peak_eq,room,put)
from feature_sound_timeline import (N,BEAT,BAR,BEATS,BARS,D,STRIPE,LEAD,plane,
                curve,width,gain,cache_write,cache_read,reset,bank_check)

# Pedal tone plus upper desks. A, G and D stand for Ab, Gb and Db in this
# score table only. F remains minor until the finish-line Picardy third.
HARMONY={
 'open': (29,[53,60,65,67]),
 'f':    (29,[53,60,65,68]),
 'f9':   (29,[53,56,60,67]),
 'f7':   (29,[56,60,63,65]),
 'df':   (25,[53,56,61,68]),
 'd9':   (25,[53,56,60,63]),
 'dbb':  (25,[53,58,61,68]),
 'eb':   (27,[51,58,63,67]),
 'ebs':  (27,[51,58,65,68]),
 'ef':   (27,[53,56,60,63]),
 'bb':   (34,[53,58,61,65]),
 'bb9':  (34,[53,56,60,61]),
 'ab':   (32,[51,56,60,63]),
 'a9':   (32,[55,60,63,70]),
 'cm':   (24,[51,55,60,67]),
 'cs':   (24,[53,55,60,67]),
 'c':    (24,[52,55,60,64]),
 'c7':   (24,[52,58,60,67]),
 'gb':   (30,[54,58,61,66]),
 'major':(29,[53,60,65,69]),
 'fm9':  (29,[53,60,67,69]),
}
# bar, chord, orchestral weight, bow density, drum intensity, color
# Each row has its own arrangement. Some turns arrive in the second half
# of the preceding bar, while the accent grid continues at one speed.
ARRANGEMENT=[
    ('open',.36,.08,.49,'grid'),   ('f9',.39,.19,.46,'grid'),
    ('df',.48,.32,.51,'grid'),     ('ebs',.46,.29,.48,'grid'),
    ('f',.54,.48,.59,'grid'),      ('bb9',.51,.46,.63,'grid'),
    ('d9',.58,.53,.69,'grid'),     ('cs',.57,.58,.67,'lights'),
    ('c7',.46,.63,.64,'lights'),
    ('f',.93,.94,1.02,'charge'),   ('open',.88,.91,.93,'charge'),
    ('bb',.64,.68,.79,'steel'),    ('c7',.75,.77,.87,'steel'),
    ('df',.69,.71,.82,'steel'),    ('eb',.78,.83,.88,'steel'),
    ('f',.91,.96,.97,'charge'),    ('ab',.73,.87,.83,'steel'),
    ('eb',.86,.91,.94,'charge'),   ('d9',.76,.81,.83,'aero'),
    ('c7',.88,.91,.92,'aero'),     ('open',.48,.31,.57,'pass'),
    ('f7',.67,.63,.82,'spray'),    ('df',.78,.75,.82,'spray'),
    ('bb',.88,.88,.93,'spray'),    ('c7',.93,.94,.98,'charge'),
    ('f',.91,.89,.96,'charge'),    ('ef',.78,.79,.90,'steel'),
    ('dbb',.75,.85,.86,'steel'),   ('eb',.87,.96,.94,'charge'),
    ('ab',1.,.62,.77,'air'),       ('cm',.82,.59,.76,'air'),
    ('df',.84,.69,.77,'air'),      ('eb',.98,.81,.92,'air'),
    ('f9',.88,.97,.98,'drive'),    ('f7',.74,.81,.89,'drive'),
    ('bb9',.76,.87,.91,'drive'),   ('c7',.96,1.01,1.,'drive'),
    ('d9',.85,.75,.88,'aero'),     ('eb',.88,.72,.89,'aero'),
    ('a9',.98,.94,.99,'drive'),    ('f9',.88,.93,1.,'drive'),
    ('ef',.76,.78,.88,'drive'),    ('df',.84,.79,.95,'drive'),
    ('gb',.94,.9,1.,'fire'),       ('c7',.96,1.,1.03,'fire'),
    ('f',.91,.88,.99,'brake'),     ('f7',.73,.71,.83,'brake'),
    ('dbb',.78,.67,.83,'brake'),   ('eb',.89,.79,.91,'brake'),
    ('cs',.72,.64,.84,'brake'),    ('c7',.51,.29,.58,'pass'),
    ('df',.73,.73,.83,'spray'),    ('ab',.76,.75,.88,'spray'),
    ('bb',.87,.87,.92,'charge'),   ('c7',.94,1.,.99,'charge'),
    ('f9',.96,.91,.97,'charge'),   ('df',.76,.69,.86,'shadow'),
    ('ab',.79,.67,.86,'shadow'),   ('eb',.87,.78,.92,'shadow'),
    ('cs',.76,.69,.79,'duel'),     ('c7',.85,.83,.89,'duel'),
    ('d9',1.12,1.02,1.07,'win'),   ('eb',1.13,1.04,1.06,'win'),
    ('cs',1.02,.95,1.03,'stripe'), ('major',1.09,.67,.89,'coda'),
    ('fm9',.77,.32,.68,'card')]
assert len(ARRANGEMENT)==BARS

STEMS='kick perc pulse bass brass strings synth accents'.split()
PULSE_MARKS=[]


def sec(bar,beat=0.):
    return (bar*4.+beat)*BEAT


def beat_clock(i,strength,mode):
    """A dry felt tip plus drum cavity on every quarter, even in the title.

    The offbeat kit and melody can breathe without losing the 123 BPM meter.
    The clock's leading edge is constant; its color follows the section.
    """
    at=i*BEAT
    pulse=1. if i%4==0 else .89 if i%2==0 else .78
    v=strength*pulse
    metallic=mode in ('steel','charge','brake','drive','fire','win')
    dark=mode in ('lights','grid','shadow','duel','pass','card')
    # A low head crosses smaller speakers through the first two overtones.
    t=time(.331)
    q=t*(71.3 if dark else 76.6)-.451*np.exp(-t*129)-.657*np.exp(-49*t)
    core=sine(q)+.43*sine(q*2+.079)+.253*sine(q*3+.017)*np.exp(-t*8)
    core=np.tanh(core*1.39)*np.exp(-t*24.8)
    core+=.445*noise(t,427.,2111.)*np.exp(-147.*t)
    core+=.229*noise(t,3441.,10611.)*np.exp(-275.*t)
    if metallic:
        core+=.245*sine(933.*t+.248*sine(1234.*t))*np.exp(-90.*t)
    strike=core*env(t,.00085,.031)
    put(orch.A['kick'],strike,at,v*(.431 if dark else .387))
    # A broad transient paired with the cavity keeps the beat audible on small speakers.
    if i%2==1:
        orch.hit(at+.004,'rim',.39*v,.169,.113,.681 if dark else .787)
    else:
        orch.hit(at+.004,'large1' if i%4==0 else 'large2',.63*v,.253,-.083,.904)
    PULSE_MARKS.append(idx(at))


def guitars(at,n,d,v,edge=.61):
    """Short resonant string pulses with a pick transient and two detuned courses."""
    t=time(d+.041)
    f=freq(n)
    for side in (-1.,1.):
        p=t*f*(1.+side*.00231)-.024*np.exp(-49*t)
        x=np.zeros_like(t)
        for k in range(1,9):
            h=k*np.sqrt(1.+.000212*k*k)
            x+=sine(h*p+.025*side*k)*np.exp(-t*(2.51+k*k*.49))/(k**.714)
        pick=noise(t,718,5174)*np.exp(-121*t)*.39
        amp=np.tanh(2.29*(x+pick))
        chest=lp(amp,581.)
        y=chest+(lp(amp,2843.)-chest)*(.16+.54*edge)
        y=hp(y,114.)*env(t,.002,min(.114,d*.42))
        put(orch.A['pulse'],y,at,v*.49,side*.77)


def kit(b,level,mode):
    """Constant meter, different walking accents and fills for each stretch."""
    for n in range(4):
        beat_clock(4*b+n,level,mode)
    patterns={
        'grid':((0,8),(0,6,10),(0,8,14)),
        'lights':((0,6,8,14),(0,4,8,12,15)),
        'charge':((0,3,6,8,14),(0,6,7,10,14),(0,3,7,8,11,14)),
        'steel':((0,3,8,11,14),(0,6,8,10,14)),
        'spray':((0,4,6,10,12),(0,3,8,10,13)),
        'aero':((0,4,8,11,14),(0,4,8,12,15)),
        'air':((0,6,12),(0,3,8,14)),
        'pass':((0,8,14),),
        'drive':((0,4,7,8,12,14),(0,3,4,8,11,12),(0,4,8,10,12,15)),
        'fire':((0,3,6,8,11,14),(0,4,7,10,12,14,15)),
        'brake':((0,6,8,12),(0,3,7,11,14)),
        'shadow':((0,6,8,14),(0,3,8,10,14)),
        'duel':((0,4,8,12),(0,3,4,8,10,12,14)),
        'win':((0,3,6,8,12,14),(0,4,7,8,11,14)),
        'stripe':((0,4,6,8,12),),
        'coda':((0,8,14),),
        'card':((0,8),),
    }[mode]
    pattern=patterns[b%len(patterns)]
    wide=mode in ('charge','drive','fire','win','stripe')
    sparse=mode in ('grid','pass','card','lights')
    for step in pattern:
        weight=(1. if step==0 else .874 if step%4==0 else .704)*level
        if sparse:
            weight*=.81
        heavy=step==0 and b in (2,4,6,9,12,15,18,21,24,25,29,33,36,39,43,45,49,
                                   51,54,55,59,61,62,63,65)
        orch.kick(sec(b,step/4),weight,rand(.949,1.013),heavy)
    snares=([8] if mode in ('grid','pass','air','card','lights','coda','duel') else [4,12])
    for step in snares:
        weight=level*(.567 if sparse else .921 if step==12 else .79)
        if mode in ('fire','win'):
            weight*=1.1
        if b==0:
            weight*=.496
        orch.snare(sec(b,step/4),weight,wide)
    if mode=='brake':
        for j,k in enumerate((1.375,2.125,3.5)):
            orch.hit(sec(b,k),'large1' if j%2 else 'large2',level*1.224,
                     .48,(-1)**j*.49,.721+.117*j)
    if mode in ('steel','drive','fire','shadow','win'):
        for j,k in enumerate((.75,1.5,2.75,3.5)):
            orch.hit(sec(b,k)+rand(-.005,.008),'large1' if j%2 else 'large2',
                level*rand(.681,.939),.479,(-1)**j*.41,rand(.74,1.157))
    for k in range(16):
        if sparse and k%4!=2:
            continue
        if k%2 and rand()>(.71 if wide else .28):
            continue
        intensity=1.08 if k%4==2 else .473 if k%2==0 else .36
        t=sec(b,k/4)+rand(-.003,.004)
        orch.hats(t,level*intensity,(-1)**k*rand(.22,.64),k in (6,14) and not sparse)
    if wide and b%2==1:
        orch.hit(sec(b,.75),'brake',level*.203,.48,.24,.551)
        orch.hit(sec(b,2.75),'anvil',level*.151,.436,-.48,.658)


def bow_section(b,root,ch,density,mode):
    """The lower and upper string desks play interlocking 3+3+2 figures."""
    rhythmic=mode in ('drive','fire','win','charge','steel','spray','brake')
    sparse=mode in ('grid','pass','card','lights','duel')
    light=mode in ('air','aero','shadow','coda')
    down=(0,3,6,8,11,14)
    root_motion=[
      (0,0,7,12,0,7,12,7,0,7,12,7,12,7,12,7),
      (0,7,12,7,0,12,7,12,0,0,7,12,7,12,7,0),
      (0,0,12,7,0,7,12,7,0,7,12,0,7,0,12,7),
      (0,7,12,12,0,7,7,12,0,12,7,12,0,7,12,7)]
    grouping=[0,2,1,3,2,1,3,2] if b%3 else [0,3,2,1,0,2,1,2]
    for k,step in enumerate(root_motion[b%4]):
        if b==63 and k>=7:
            break
        at=sec(b,k/4)
        accented=k in down
        if sparse and k%2:
            continue
        if light and k%2 and not accented:
            continue
        if mode=='brake' and k%2 and k not in (3,11):
            continue
        weight=(1. if accented else .643 if k%2==0 else .416)*rand(.93,1.05)
        note=root+12+step
        alt=(k+b)%3==2 and 39<note<56
        if note>60:
            note-=12
        orch.note('pulse','cellosp2' if alt else 'cellosp',at+rand(-.007,.007),note,
                  BEAT*(.351 if accented else .243),density*weight*.874,rand(.115,.471))
        if accented and rhythmic:
            orch.note('pulse','cellosp',at+.011,root+12+7*(k in (3,11)),
                      .173,density*.531,-.298)
        if (accented or k%4==2) and b>1:
            index=grouping[(k+b)%8]
            pitch=ch[index]
            while pitch<55:
                pitch+=12
            orch.note('pulse','vlnsp',at+rand(-.006,.009),pitch,.19,
                        density*(.643 if accented else .331),-.508)
        if mode in ('aero','air','win','drive','coda','fire','spray'):
            pitch=ch[grouping[k%8]]+12
            volume=.151 if accented else .063
            orch.spark(at,pitch,.512 if light else .281,density*volume,.59*sine((k+b)/7))
        if mode in ('drive','fire','brake','win') and k in (0,3,6,8,11,14):
            guitars(at,root+12+(7 if k in (3,11) else 0),.194,density*.34,.86)
    if mode in ('air','pass','grid','lights','card','coda','duel','shadow','aero'):
        orch.sub(sec(b),root,BEAT*3.89,.581 if b>4 else .377,.023,.149)
        if mode in ('duel','shadow','aero'):
            for i in (.75,1.5,2.75,3.5):
                orch.drive(sec(b,i),root+12,.172,density*.58,.36)
    else:
        if mode in ('drive','fire','win'):
            hits=(0,2,3,6,8,10,11,14)
        elif mode=='brake':
            hits=(0,4,7,10,14)
        else:
            hits=down
        for step in hits:
            if b==63 and step>=7:
                break
            length=.246 if step in (0,8) else .143 if step in (2,10) else .173
            level=.858 if step in (0,8) else .624 if step in down else .462
            pitch=root+(12 if step in (3,11) and b%2 else 0)
            orch.drive(sec(b,step/4),pitch,length,density*level,.78)


def score_bar(b,key,weight,density,kit_level,mode):
    root,ch=HARMONY[key]
    kit(b,kit_level,mode)
    bow_section(b,root,ch,density,mode)
    at=sec(b)
    if b==63:
        d=STRIPE-at
        orch.chord(at,d*.9,root,ch,.88,True)
        orch.low(at,root,.491,.88)
        return
    trem=mode in ('lights','drive','fire','duel','shadow','brake')
    if mode in ('grid','pass','lights','card'):
        orch.halo(at,ch,BAR*.972,weight*.964,True)
        orch.note('strings','cellosus',at,root+12,BAR*.981,weight*.739,.277)
        if b in (1,3,5,7,8,20,50,65):
            orch.note('strings','vlntrem',at+.157,ch[2]+12,BAR*.871,weight*.487,-.349)
    else:
        orch.chord(at,BAR*.956,root,ch,weight*.922,trem)
    if mode in ('air','aero','coda','win'):
        orch.low(at,root,BEAT*2.787,weight*.831)
    elif mode in ('charge','steel','spray','drive','fire','brake','shadow'):
        orch.low(at,root,BEAT*(1.52 if b%2 else 1.14),weight*.889)
        if b%3!=2:
            orch.low(sec(b,2.75),root,BEAT*.627,weight*.494)
    elif mode=='grid' and b in (2,4,6):
        orch.low(at,root,BEAT*1.43,weight*.976)
    elif mode=='duel':
        orch.low(at,root,BEAT*1.237,weight*.668)
    elif mode=='card':
        orch.low(at,root,.679,.639)
    if b in (6,7,8,19,22,28,32,35,39,42,44,48,54,58,59,60):
        n=ch[2]+(12 if ch[2]<64 else 0)
        orch.note('strings','vlntrem',at+.067,n,BAR*.911,weight*.443,-.439)
        orch.note('strings','vlntrem',at+.196,n+7,BAR*.771,weight*.278,.487)


def phrase(bar,notes,v=.9,top=False):
    for start,pitch,length,weight in notes:
        orch.call(sec(bar,start),pitch,length*BEAT,v*weight,top)


def glass(bar,notes,v=.21):
    for j,(beat,pitch,d) in enumerate(notes):
        orch.spark(sec(bar,beat),pitch,d*BEAT,v*(.978-.11*(j%2)),(-1)**j*.297)


def melody():
    # A code of three pitches on the grid. Let the five light contacts carry
    # the register above the strings in the final bar before the start.
    glass(0,[(1.25,65,3.5),(3.25,72,2.9),(5.,68,2.3)],.174)
    glass(2,[(0,65,3.7),(2.5,72,2.8),(4.,70,3.),(6.5,68,2.3)],.211)
    glass(4,[(0,65,3.4),(1.5,72,2.3),(3.,68,2.8),(4.,70,2.7),(6.,65,1.8),
             (7.5,68,1.6),(8.,72,2.6),(10.,75,3.1)],.218)
    phrase(6,[(0,65,2.4,.81),(3.,68,.78,.68)],.572)
    # Four generations: progressively expose the fifth, third and answering
    # descent. The brass is intentionally short over the early exhaust.
    phrase(9,[(0,65,1.34,1.),(1.5,72,1.87,1.),(3.5,68,.41,.8),
              (4.,67,1.76,.86),(6.,65,1.45,.87)],.867)
    glass(11,[(0,70,1.56),(1.5,65,2.3),(3.,73,1.57),(4.,72,2.44),
              (5.5,67,2.09),(7.,64,2.33)],.218)
    phrase(12,[(2.5,64,.868,.804),(3.5,67,.395,.671),(4.,68,1.45,.88),
               (5.5,72,1.319,1.),(7.,73,.882,.921),(8.,75,1.414,.932),
               (9.5,70,.871,.812),(10.5,67,.872,.772),(11.5,65,.393,.753)],.811)
    phrase(15,[(0,65,1.379,1.),(1.5,72,2.138,.981),(4.,68,1.865,.927),
               (6.,72,.93,.884),(7.,75,.832,.953),(8.,70,1.338,.897),
               (9.5,67,.911,.867),(10.5,65,1.169,.792)],.872,True)
    phrase(18,[(0.,65,1.46,.872),(1.5,72,1.311,.915),(3.,75,.889,.84),
               (4.,76,1.69,.807),(6.,72,1.41,.852)],.823,True)
    glass(20,[(0.,65,2.51),(1.5,72,1.884),(3.,68,1.63)],.167)
    # Water: a descending response is split between high strings and glass.
    glass(21,[(0,77,2.5),(1.5,75,2.2),(3.,72,1.44),(4.,73,2.4),
              (6.,68,1.82),(7.,65,1.96)],.221)
    phrase(22,[(0,65,1.437,.893),(1.5,68,1.911,.943),(4.,70,1.41,.961),
               (5.5,73,.935,.879),(6.5,70,.972,.851),(8.,72,1.352,1.),
               (9.5,67,.867,.849),(10.5,64,.947,.804),(11.5,60,.392,.761)],.851)
    phrase(25,[(0.,65,1.383,.891),(1.5,72,1.91,.954),(3.5,68,.414,.833),
               (4.,65,1.363,.814),(5.5,63,1.756,.737)],.868)
    phrase(27,[(0.,70,1.828,.961),(2.,68,1.38,.821),(3.5,65,.379,.768),
               (4.,67,1.457,.872),(5.5,70,1.303,.941),(7.,75,.895,.894)],.864)
    # Wide hairpin. A new four-bar ascent is answered by the trumpet desk.
    phrase(29,[(0.,68,2.13,1.),(2.5,72,1.314,.937),(4.,75,1.903,1.),
               (6.,70,1.19,.841),(7.5,67,.416,.754),(8.,68,1.462,.937),
               (9.5,73,1.762,1.),(11.5,72,.399,.806),(12.,70,1.41,.918),
               (13.5,67,.871,.884),(14.5,63,1.131,.812)],.891,True)
    phrase(33,[(0.,65,1.438,.92),(1.5,72,1.688,.971),(3.5,68,.394,.827),
               (4.,63,1.462,.883),(5.5,65,1.68,.863)],.82)
    glass(35,[(0.,70,1.67),(1.,72,1.58),(1.75,73,2.),(3.,77,1.349),
              (4.,76,1.88),(5.5,72,1.86),(7.,67,1.3)],.234)
    phrase(36,[(0.,64,1.106,.88),(1.5,67,1.289,.986),(3.,72,.87,.862),
               (4.,75,1.433,.963),(5.5,72,1.145,.894),(7.,68,.853,.813),
               (8.,70,1.295,.916),(9.5,75,1.39,.929),(11.,79,.812,.887)],.884)
    # Back straight. A pedal on the fifth carries a second line above the
    # string ostinato, then breaks apart in the shower of titanium.
    phrase(39,[(0.,77,1.428,.931),(1.5,75,.921,.853),(2.5,72,1.187,.802),
               (4.,72,1.146,.952),(5.5,77,1.718,1.),(7.5,75,.432,.933),
               (8.,72,1.398,.887),(9.5,68,1.346,.82),(11.,65,.903,.807),
               (12.,68,1.36,.91),(13.5,73,1.289,.971),(15.,72,.861,.85)],.855,True)
    phrase(43,[(0.,70,1.42,.929),(1.5,73,1.21,.891),(3.,78,.753,.856),
               (4.,76,1.412,1.),(5.5,72,1.082,.933),(7.,70,.723,.845)],.898,True)
    # Braking. Short low responses, with a sustained upper figure [65, 63, 61].
    phrase(45,[(0.,65,2.38,.9),(2.5,60,1.176,.713),(4.,63,1.328,.873),
               (5.5,60,1.14,.761),(7.,56,.793,.709),(8.,61,1.426,.9),
               (9.5,65,.891,.839),(10.5,70,1.415,.929)],.791)
    phrase(48,[(0.,67,1.43,.917),(1.5,70,1.283,.873),(3.,75,.772,.809),
               (4.,72,1.456,.913),(5.5,67,1.445,.821)],.856)
    glass(50,[(0.,64,2.276),(1.5,67,1.479),(3.,72,1.753)],.179)
    # Twin lines at Gemini. Claude receives the low brass; the lead line
    # climbs out from underneath at the exit from the final turn.
    phrase(51,[(0.,65,1.415,.875),(1.5,72,1.824,.91),(3.5,73,.424,.854),
               (4.,75,1.396,.961),(5.5,72,1.214,.814),(7.,68,.861,.854)],.83)
    phrase(53,[(0.,70,1.49,.941),(1.5,73,1.866,.917),(3.5,70,.414,.813),
               (4.,67,1.427,.911),(5.5,64,.821,.859),(6.5,67,.883,.81),
               (7.5,72,.419,.846),(8.,77,1.417,1.),(9.5,72,1.461,.907),
               (11.,68,.867,.822)],.876,True)
    glass(56,[(0.,65,2.1),(1.5,68,2.2),(3.,73,2.),(4.,72,2.3),
              (5.5,68,1.68),(7.,63,1.78)],.214)
    phrase(57,[(0.,60,1.427,.813),(1.5,63,1.521,.853),(3.,68,.881,.831),
               (4.,67,1.443,.923),(5.5,70,1.341,.919),(7.,75,.876,.781)],.759)
    glass(59,[(0.,65,2.177),(1.5,67,1.523),(2.5,72,1.821),(4.,64,1.43),
              (5.,67,1.39),(6.,72,1.38),(7.,76,1.276)],.23)
    # The first attack on bar 61 is within a half frame of the overtake.
    phrase(61,[(0.,65,1.437,1.),(1.5,72,1.373,.994),(3.,75,.875,.943),
               (4.,79,1.917,1.),(6.,75,.878,.923),(7.,70,.857,.88),
               (8.,72,1.381,.914)],1.001,True)
    # The finish is a freely placed accent under a running clock. It does
    # not reset the downbeat; the following hit remains at 63.5 bars.
    orch.call(STRIPE,77,1.937,1.004,True)
    orch.low(STRIPE,29,1.913,1.)
    orch.chord(STRIPE,1.206,29,[53,60,65,69,72],1.034)
    orch.sub(STRIPE,29,.987,.697,.024,.183)
    for i,n in enumerate([53,60,65,69,72,77,81,84]):
        orch.spark(STRIPE+.051*i,n,1.913,.168+.031*(i%3),.691*(-1)**i)
    orch.note('strings','vlnsus',sec(64,1.),81,1.45,.538,.259)
    glass(64,[(1.,72,2.2),(2.5,77,2.481),(4.,65,2.379),(4.5,72,2.313),(5.,81,2.34)],.24)


def accents():
    # Keep the score continuous, but move away from the center during the
    # two trackside passes. These are dynamic changes, not transport edits.
    for b,vol in [(0,.422),(2,.503),(4,.573),(6,.611),(9,.857),(15,.792),
                  (18,.679),(21,.543),(24,.661),(29,.797),(33,.816),
                  (37,.723),(39,.764),(43,.832),(45,.681),(51,.63),
                  (54,.786),(55,.817),(59,.621),(61,.961),(65,.613)]:
        root=HARMONY[ARRANGEMENT[b][0]][0]
        orch.boom(sec(b)+.006,root,vol,1.743 if b!=0 else 2.03)
        if b in (9,15,18,24,29,33,39,43,45,54,55,61):
            orch.crash(sec(b),vol*1.08)
            orch.lift(sec(b),1.321,vol*.61,True)
    for b,d,v in [(2,.68,.267),(4,1.11,.331),(6,1.237,.472),(9,1.92,.559),
                  (12,.739,.417),(15,1.37,.524),(18,1.541,.657),(21,.683,.377),
                  (24,1.217,.613),(25,.481,.383),(29,1.47,.615),
                  (33,1.744,.698),(36,1.247,.641),(39,1.531,.692),(43,1.21,.706),
                  (45,1.213,.661),(49,.861,.482),(51,.968,.571),
                  (54,1.399,.636),(55,.829,.49),(59,1.167,.571),(61,2.237,.757)]:
        end=sec(b)-.04
        orch.lift(end,d,v)
        if b not in (2,4,12,21,25,49,51):
            orch.hit(end,'susp',v*.71,d,.482,.811,True)
    for b,start,dur,v,n in [(8,2.,1.867,.377,8),(11,3.,.914,.438,4),
           (14,2.,1.923,.612,8),(17,2.5,1.406,.57,6),(23,2.,1.918,.644,8),
           (28,1.5,2.419,.681,10),(32,2.,1.917,.619,10),(35,3.,.90,.524,6),
           (38,2.5,1.433,.691,8),(42,2.,1.918,.681,10),(44,2.5,1.433,.727,10),
           (48,3.,.904,.477,5),(53,2.,1.887,.71,10),(54,3.,.838,.616,6),
           (58,2.5,1.423,.534,6),(60,1.,2.831,.739,14),(63,.1,1.417,.703,8)]:
        orch.roll(sec(b,start),dur*BEAT,v,n)
    orch.boom(STRIPE+.001,29,1.079,3.153)
    orch.crash(STRIPE,.993)
    orch.lift(STRIPE,1.985,.741,True)
    orch.hit(STRIPE+.006,'bass2',1.138,1.331,.211,.984)
    orch.hit(STRIPE+.007,'large2',1.114,.618,-.093,.859)
    orch.hit(sec(65),'brake',.328,.877,.022,.681)


def arrange():
    reset(631231)
    bank_check()
    PULSE_MARKS.clear()
    orch.A={k:plane() for k in STEMS}
    orch.DUCK=np.ones(N,np.float32)
    for b,settings in enumerate(ARRANGEMENT):
        score_bar(b,*settings)
    melody()
    accents()
    assert PULSE_MARKS==[idx(a) for a in BEATS]
    print('Composed',len(ARRANGEMENT),'bars and',len(PULSE_MARKS),'quarter notes.',flush=True)


def buses():
    duck=ndimage.uniform_filter1d(orch.DUCK,idx(.016))
    spaces={'perc':(.947,.151,156,7108),'pulse':(1.382,.133,181,6249),
           'brass':(2.411,.184,167,5139),'strings':(2.6,.221,143,5623),
           'synth':(3.41,.252,235,5914),'accents':(2.263,.162,171,5397)}
    amounts={'bass':.806,'brass':.212,'pulse':.229,'strings':.276,'synth':.34,'accents':.5}
    cut={'perc':62,'pulse':82,'brass':67,'strings':99,'synth':107,'accents':31}
    for name in STEMS:
        x=orch.A.pop(name)
        if name in cut:
            x=hp(x,cut[name]).astype('float32')
        if name in ('pulse','brass'):
            x=peak_eq(x,3320.,-2.121,1.08).astype('float32')
        if name=='synth':
            echo=lp(hp(x,413.),4534.).astype('float32')
            for k in (1,2,3):
                n=idx(k*BEAT*.75)
                x[n:]+=echo[:-n,::-1]*(.284**k)
            del echo
        if name in spaces:
            x=room(x,*spaces[name])
        if name in amounts:
            x*=1.-(1.-duck[:,None])*amounts[name]
        cache_write('score-'+name,x)
    orch.sample.cache_clear()


def combine():
    weights={'kick':.889,'perc':1.235,'bass':.754,'pulse':.599,
             'brass':.388,'strings':.407,'synth':.611,'accents':.728}
    widths={'kick':1.,'perc':1.277,'bass':1.,'pulse':1.332,'brass':1.391,
            'strings':1.298,'synth':1.164,'accents':1.194}
    m=plane()
    for voice in STEMS:
        x=cache_read('score-'+voice)
        width(x,widths[voice])
        m+=x*weights[voice]
    m=hp(m,27.)
    m=peak_eq(m,252.,-1.321,1.05)
    m=peak_eq(m,3227.,-.84,1.07)
    m=lp(m,16800.).astype('float32')
    # Single musical transport through the entire edit, including all thirteen
    # portraits. The mild rides below affect dynamics and never pitch or tempo.
    level=curve([(0.,.683),(.015,.838),(4.11,.929),(6.599,.882),(7.662,.86),
         (11.619,.906),(13.672,.811),(16.929,.818),(17.17,.774),
         (17.49,.761),(sec(9),1.038),(18.719,1.),(20.247,.956),(21.3,.979),
         (23.861,1.024),(29.531,.993),(34.721,1.036),(36.88,1.),
         (39.257,.96),(39.681,.817),(40.261,.744),(41.023,.839),
         (41.587,1.),(47.22,1.035),(50.128,.99),(55.888,1.034),
         (57.044,1.117),(61.796,1.044),(64.276,1.061),(66.187,1.014),
         (71.147,.966),(73.671,1.029),(79.431,1.),(83.695,1.031),
         (86.944,1.014),(88.517,.957),(94.894,.99),(96.644,.961),
         (97.66,.817),(98.291,.727),(99.109,.886),(99.891,.976),
         (104.737,1.023),(108.692,1.019),(112.839,1.),(116.062,.941),
         (117.612,.986),(118.694,.911),(118.962,.868),(LEAD+.031,1.085),
         (119.964,1.053),(122.896,1.034),(STRIPE-.057,.929),
         (STRIPE+.006,1.073),(124.406,1.),(126.636,.922),(126.884,.981),
         (D-.639,.859),(D-.217,.638),(D-.003,0.)])
    gain(m,level)
    cache_write('score',m)
    return m


def render():
    arrange()
    buses()
    return combine()


if __name__=='__main__':
    render()
