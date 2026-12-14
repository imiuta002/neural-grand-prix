"""破风 / Flying lap. A new performance of the original theme for one shot.

Clock independent of the car telemetry: 120 BPM, 96 exact quarter notes.
Twenty-one bars of four, a two-beat pickup, two full bars of victory and
a two-beat major cadence. The key accents are on samples 96000, 2064000
and 2256000. No time stretching, song excerpt or recorded phrase is used.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from fractions import Fraction

import numpy as np
from scipy import ndimage, signal
import soundfile as sf
from r2_audio import (SR,ROOT,at_level,band,body,cloud,digest,drift,gate,
                      level,mono,sin,smooth,stereo)

DURATION,N,BEAT = 48.,2304000,24000
BANK = ROOT/"assets"/"sound"
OUTPUT = ROOT/"build"/"pursuit-audio"
SAMPLES = {}
for source in sorted(BANK.glob("*.flac")):
    voice,code = source.stem.split("_")
    pitch = code if voice=="perc" else (
        24+12*int(code[-1])+dict(C=0,D=2,E=4,F=5,G=7,A=9,B=11)[code[0]]+int("s" in code))
    SAMPLES.setdefault(voice,{})[pitch] = source

# Harmonic vocabulary of the 123 BPM feature. This arrangement starts on
# the dominant and leaves room for the two red lamp contacts still to come.
HARMONY = {
    "C7": (24,(52,58,60,67)), "Cs":(24,(53,55,60,67)),
    "Fm": (29,(53,60,65,68)), "F9":(29,(53,56,60,67)), "F7":(29,(56,60,63,65)),
    "Db": (25,(53,56,61,68)), "D9":(25,(53,56,60,63)),
    "Eb": (27,(51,58,63,67)), "Es":(27,(51,58,65,68)),
    "Ab": (32,(51,56,60,63)), "A9":(32,(55,60,63,70)),
    "Bb": (34,(53,58,61,65)), "Gb":(30,(54,58,61,66)),
    "F":  (29,(53,60,65,69)),
}
# First beat, chord, profile, short-bow energy, percussion, sustained desk.
BARS = (
    (0, "C7","grid", .37,.51,.46),
    (4, "Fm","launch",1.03,1.04,.91), (8,"F7","drive",.91,.92,.79),
    (12,"Db","steel",.80,.88,.73), (16,"Eb","drive",.98,1.01,.86),
    (20,"Fm","cut",.78,.79,.71), (24,"Bb","spray",.79,.82,.85),
    (28,"C7","spray",.93,.94,.84), (32,"Db","turn",.66,.75,.92),
    (36,"Ab","turn",.81,.81,.97), (40,"Eb","drive",.93,.95,.85),
    (44,"F9","drive",.98,.98,.88), (48,"C7","steel",1.,1.02,.93),
    (52,"Fm","arch",1.02,1.04,.96), (56,"Gb","cut",.77,.82,.84),
    (60,"Bb","cut",.73,.84,.77), (64,"Db","spray",.74,.84,.91),
    (68,"Eb","drive",.94,.98,.88), (72,"Fm","turn",.78,.87,.88),
    (76,"Db","shadow",.61,.73,.73), (80,"Cs","shadow",.66,.78,.81),
    (84,"C7","pickup",.87,.81,.72),
    (86,"D9","victory",1.03,1.11,1.06), (90,"Eb","victory",1.04,1.13,1.12),
    (94,"F","line",.68,.89,1.19)
)
# The original rising fifth F-C and a descending answer return in a new
# register through the hairpin. The last A natural resolves the F minor.
THEME = (
  (4, .84, False, ((0,65,1.32),(1.5,72,1.85),(3.5,68,.43),(4,67,1.73),(6,65,1.49))),
  (12,.72,False, ((0,65,1.5),(2,68,1.36),(3.5,72,.38),(4,75,1.78),(6,70,1.28))),
  (23,.73,False, ((0,60,.68),(1,65,1.34),(2.5,70,1.24),(4,73,.84),(5,72,1.33),(7,67,1.24))),
  (32,.90,True, ((0,68,1.84),(2.5,72,1.18),(4,75,1.91),(6,70,1.12),(7.5,67,.39),
                   (8,63,1.39),(9.5,67,1.13),(11,70,.89))),
  (44,.84,False, ((0,65,1.4),(1.5,72,1.64),(3.5,75,.38),(4,76,1.61),(6,72,1.49))),
  (52,.97,True, ((0,77,1.38),(1.5,75,.89),(2.5,72,1.19),(4,70,1.29),(5.5,73,1.71))),
  (60,.72,False, ((0,65,1.85),(2.5,61,.83),(3.5,65,.35),(4,68,1.65),(6,73,1.37))),
  (68,.86,True, ((0,75,1.31),(1.5,70,1.29),(3,67,.79),(4,65,1.53),(6,72,1.52))),
  (76,.58,False, ((0,60,1.41),(2,61,1.17),(4,60,1.4),(6,55,1.17))),
  (86,1.,True, ((0,65,1.34),(1.5,72,1.35),(3,75,.93),(4,79,1.83),
                 (6,75,.82),(7,70,.73),(8,77,1.75))),
)


def frequency(n):
    return 440.*2.**((n-69)/12.)


def seconds(d):
    return np.arange(round(SR*d))/SR


def add(buf,when,signal_,amp=1.,pan=0.):
    start = round(when*SR)
    a,b = max(start,0),min(start+len(signal_),len(buf))
    if b<=a:
        return
    y = signal_[a-start:b-start]*amp
    if y.ndim==1:
        buf[a:b,0] += y*np.sqrt(1.-pan)
        buf[a:b,1] += y*np.sqrt(1.+pan)
    else:
        buf[a:b] += y


def verify_library():
    files = json.loads((BANK/"sample-sources.json").read_text())["sources"]
    assert len(files)==74
    for item in files:
        assert digest(BANK/item["sample"])==item["sha256"]
    return len(files)


@lru_cache(78)
def read_note(inst,n):
    pool = SAMPLES[inst]
    key = n if inst=="perc" else min(pool,key=lambda k:abs(k-n))
    x,hz = sf.read(pool[key],dtype="float32")
    speed = 1. if inst=="perc" else 2.**((n-key)/12.)
    fraction = Fraction(SR/hz/speed).limit_denominator(762)
    x = signal.resample_poly(x,fraction.numerator,fraction.denominator)
    w = 384
    mag = np.sqrt(np.mean(x[:len(x)//w*w].reshape(-1,w)**2,axis=1))
    attack = float(np.argmax(mag>.214*mag.max())*.008)
    if inst=="perc":
        scale = .185/max(.064,float(mag.max()))
        attack = min(attack,.065)
    elif inst.endswith(("sp","sp2","st")):
        scale = .347/float(mag.max())
        attack += .021
    else:
        scale = .296/max(.074,float(np.percentile(mag,61)))
        attack += .024
    return (band(x,34,0)*scale).astype("float32"),attack


class Orchestra:
    def __init__(self):
        self.rng = np.random.default_rng(631152)
        self.rand = self.rng.uniform
        self.groups = {name:np.zeros((N,2),dtype="float32")
                       for name in ("drums","kit","bass","ostinato","bows","horns","air")}
        self.duck = np.ones(N,dtype="float32")
        self.clock = []
        self.notes = 0

    def note(self,bus,inst,beat,pitch,duration,vol,pan,rate=1.,reverse=False):
        source,onset = read_note(inst,pitch)
        dur = duration*.5
        tail = min(.112 if inst.endswith(("sp","sp2","st")) else .249,dur*.397)
        t = seconds(min(dur+onset+tail*.39,(len(source)-1)/SR/rate))
        if rate==1.:
            y = source[:len(t)]
        else:
            y = np.interp(t*rate*SR,np.arange(len(source)),source)
        y = y*gate(t,.0016,tail)
        add(self.groups[bus],beat*.5-(t[-1] if reverse else onset),y[::-1] if reverse else y,vol,pan)
        self.notes += 1

    def hit(self,b,n,v,d,p=0.,speed=1.,reverse=False):
        self.note("kit","perc",b,n,d,v,p,speed,reverse)

    def quarter(self,beat,v):
        # A compact pitched head and a felt mallet. One continuous clock
        # under both the dark pickup and the last two beats of the coda.
        self.clock.append(round(beat*BEAT))
        t = seconds(.261)
        q = t*73.4-.476*np.exp(-t*142.)-.622*np.exp(-t*49.)
        head = sin(q)+.39*sin(q*2+.066)+.22*sin(q*3)*np.exp(-t*9.)
        head = np.tanh(1.36*head)*np.exp(-t*26.)
        head += .449*cloud(t,self.rng,476,2438)*np.exp(-t*141.)
        head += .261*cloud(t,self.rng,3106,11213)*np.exp(-t*239.)
        add(self.groups["drums"],beat*.5,head*gate(t,.00061,.056),v*.55)

    def kick(self,beat,v,massive):
        t = seconds(.55)
        q = self.rand(.968,1.014)*(47.2*t-.688*np.exp(-124.*t)-1.417*np.exp(-42.*t))
        x = np.tanh(1.67*(sin(q)+.28*sin(2.*q+.07)*np.exp(-8.*t)))
        x *= np.exp(-t*(11. if massive else 14.16))
        x += .42*cloud(t,self.rng,123,894)*np.exp(-t*42.)
        x += .32*cloud(t,self.rng,866,5851)*np.exp(-t*147.)
        add(self.groups["drums"],beat*.5,x*gate(t,.00078,.058),v*.865)
        i = round(beat*BEAT)
        shape = 1.-.716*smooth(.214,.019,t)**1.73*min(1.,v)
        m = min(len(t),N-i)
        self.duck[i:i+m] = np.minimum(self.duck[i:i+m],shape[:m])
        if massive:
            self.hit(beat+.009,"bass1",v*1.36,1.83,-.15,.88)
            self.hit(beat+.027,"bass2",v*1.17,2.09,.18,1.038)
            self.hit(beat+.014,"large1",v*1.28,.94,-.082,.834)

    def kit(self,b,count,style,level_):
        energy = style in ("launch","drive","arch","victory")
        sparse = style in ("grid","shadow","pickup","line")
        hits = dict(grid=(0,8),launch=(0,3,6,8,14),drive=(0,3,7,8,11,14),
                    steel=(0,6,8,11,14),spray=(0,4,6,10,12),turn=(0,6,8,14),
                    cut=(0,3,8,12),arch=(0,4,7,8,10,12,15),shadow=(0,6,8,14),
                    pickup=(0,3,5,6),victory=(0,3,6,8,12,14),line=(0,))[style]
        for j in range(count):
            self.quarter(b+j,level_*(1.,.761,.883,.77)[j])
        for step in hits:
            vol = level_*(1. if not step else .861 if step%4==0 else .694)
            self.kick(b+step/4.,vol,step==0 and b in (4,16,24,32,40,48,52,56,68,76,86,90,94))
        for step in ((8,) if style in ("grid","turn","cut","shadow") else (4,12)):
            if step>=count*4 or style in ("line","pickup"):
                continue
            t = seconds(.466)
            q = (157 if energy else 181)*t-.334*np.exp(-t*129.)
            x = (sin(q)+.627*sin(q*1.62))*np.exp(-t*35.)
            x += .69*cloud(t,self.rng,643,7593)*np.exp(-20.*t)
            at = b+step*.25
            v = level_*(.56 if sparse else .898 if step==12 else .778)
            add(self.groups["kit"],at*.5,np.tanh(x*1.86)*gate(t,.0013,.059),v*.396)
            self.hit(at,"snare1" if (step+b)%3 else "snare2",v*1.56,.98,-.127,self.rand(.73,.91))
            self.hit(at+.033,"snare3",v*1.06,.93,.168,.851)
            if energy:
                self.hit(at+.011,"large2",v*1.42,1.27,.238,.73)
                self.hit(at-.023,"rim",v*.62,.71,-.38,.804)
        for step in range(count*4):
            if style=="line" or (sparse and step%4!=2):
                continue
            if step%2 and self.rand()>(.722 if energy else .264):
                continue
            t = seconds(.219 if step in (6,14) and energy else .094)
            x = cloud(t,self.rng,5834,14192)*gate(t,.001,.016)*np.exp(-7.*t)
            g = (1.08 if step%4==2 else .51 if not step%2 else .384)*level_
            add(self.groups["kit"],.5*(b+step/4)+self.rand(-.002,.004),x,g*.099,(-1)**step*self.rand(.26,.56))
        if style in ("steel","drive","arch","shadow","victory"):
            for j,step in enumerate((.75,1.5,2.75,3.5)):
                self.hit(b+step+self.rand(-.013,.013),"large1" if j%2 else "large2",
                         level_*self.rand(.75,.98),.93,(-1)**j*.43,self.rand(.754,1.11))

    def motor(self,b,count,root,amount,style):
        d = count*.5
        t = seconds(d+.067)
        # Rotating two-phase eighth-note motor. Phase never resets against
        # wall time. The bass changes articulation with each part of the lap.
        cycle = (t+b*.5)*2.
        f = frequency(root+12)
        short = style not in ("grid","shadow","turn","line")
        for sign in (-1.,1.):
            q = np.cumsum(f/SR*(1.+sign*.003+.0012*sin(.38*cycle)))
            y = sin(2.*q+.157*sin(5.*q+.027*sin(cycle)))+.51*sin(3.*q+.064*sin(11.*q))
            y += .218*sin(6.*q+.026*sin(13.*q))
            y = np.tanh(1.83*(y+.35*sin(q)*sin(q*7.)))
            low = band(y,82,574)
            high = band(y,168,1773)
            tone = low+(high-low)*(.212+.374*amount+.123*sin(cycle*.125))
            pulse = .184+.816*(.68+.279*sin(cycle-.016))*(.5-.5*np.cos(4.*np.pi*cycle))**1.49
            add(self.groups["bass"],b*.5,tone*pulse*gate(t,.04,.07),
                amount*(.208 if short else .151),sign*.613)
        pattern = (0,3,6,8,11,14) if short else (0,8)
        for s in pattern:
            if s/4>=count or (style=="line" and s):
                continue
            duration = (d-.08 if style=="line" else
                       (.235 if s in (0,8) else .172) if short else min(.924,d-.04))
            u = seconds(duration)
            q = u*frequency(root)-.087*np.exp(-u*57.)
            sub = (sin(q)+.316*sin(2.*q+.06)+.11*sin(3.*q+.02))*gate(u,.006,min(.069,.32*duration))
            strength = (.76 if s in (0,8) else .58)*amount
            add(self.groups["bass"],b*.5+s*.125,sub,strength)
            if short:
                bark = np.tanh(1.49*sin(2.*q+.14*sin(3.*q))+.59*sin(5.*q+.087))
                bite = .249+.483*np.exp(-u*17.)
                add(self.groups["bass"],b*.5+s*.125,band(bark,87,1841)*bite*gate(u,.004,.052),
                    strength*.625,(-1)**s*.412)

    def strings(self,b,count,root,ch,density,weight,style):
        grouping = ((0,7,12,7,0,12,7,12),(0,0,12,7,0,7,12,0),
                    (0,0,7,12,0,7,12,7),(0,7,12,12,0,7,7,12))
        sparse = style in ("grid","shadow","turn","line")
        fast = style in ("drive","arch","victory","launch")
        pattern = grouping[(b//4)%len(grouping)]
        for s in range(count*4):
            accent = s in (0,3,6,8,11,14)
            if sparse and (s%2 or (style=="line" and s>3)):
                continue
            if style=="cut" and s%2 and not accent:
                continue
            k = (s+(3 if s>=8 and b%3 else 0))%8
            n = root+12+pattern[k]
            vol = density*(1. if accent else .652 if not s%2 else .442)*self.rand(.929,1.062)
            at = b+s*.25
            self.note("ostinato","cellosp2" if (b+s)%3==1 and n<55 else "cellosp",
                      at+self.rand(-.012,.012),n,.351 if accent else .243,vol*.998,self.rand(.147,.417))
            if accent and not sparse:
                self.note("ostinato","cellosp",at+.021,root+12+(7 if s in (3,11) else 0),.346,density*.585,-.276)
            top = ch[(0,2,1,3,2,1,3,2)[(b+s)%8]]
            if accent or s%4==2:
                self.note("ostinato","vlnsp",at+self.rand(-.011,.014),
                          top+(12 if top<55 else 0),.377,density*(.66 if accent else .334),-.49)
            if fast and accent:
                self.glass(at,top+12,.674,density*.129,(-1)**s*.53)
        self.note("bows","cellosus",b,root+12,count*.985,weight*.774,.311)
        for k in (0,1,2):
            n = ch[k]+12
            vol = weight*(.458 if k==2 else .351)
            self.note("bows","vlnsus",b+.019*k,n,count*(.96-.026*k),vol,(-.536,.58,-.137)[k])
        if style in ("shadow","turn","pickup","grid","arch","spray"):
            self.note("bows","vlntrem",b+.087,ch[-1]+7,count*.914,weight*.474,-.301)
        if style in ("turn","victory","line","drive"):
            self.note("horns","tuba",b+.018,root,count*.686,weight*.694,-.21)
            self.note("horns","tbn",b-.012,root+12,count*.63,weight*.695,.278)
        if not sparse:
            for j in ((0,2.75) if count==4 and b%3 else (0,)):
                self.note("horns","tbnst",b+j,root+12,.739,weight*(1.05 if not j else .53),.294)
                self.note("horns","tbnst",b+j+.027,root,.721,weight*.698,-.33)
        if style in ("cut","turn","shadow","arch","grid"):
            for j in range(count//2):
                self.note("bows","cellosus",b+2*j-.018,root+12+(7 if j else 0),
                          1.747,weight*.511,-.419,rate=1.+.0026*(-1)**j)

    def glass(self,b,n,d,v,pan):
        t = seconds(d*.5)
        q = t*frequency(n)
        x = sin(q+.217*sin(2.*q)*np.exp(-24.*t))
        x += .37*sin(2.006*q+.021)*np.exp(-6.83*t)+.135*sin(3.127*q+.09)*np.exp(-13.*t)
        x += .079*cloud(t,self.rng,1323,6710)*np.exp(-t*61.)
        add(self.groups["air"],.5*b,x*gate(t,.0019,min(.134,d*.13))*np.exp(-t*10.4/d),v,pan)

    def melody(self):
        for start,weight,open_ ,phrase in THEME:
            for j,(at,pitch,dur) in enumerate(phrase):
                b = start+at
                v = weight*(1. if j==0 else .826 if dur<1. else .933)
                self.note("horns","horn",b-.024,pitch-12,dur,v*.94,-.227)
                self.note("horns","tbn",b+.048,pitch-12,dur*.94,v*.497,.386)
                self.note("bows","vlnsus",b,pitch,dur,v*.489,-.386)
                if open_:
                    self.note("horns","trumpet",b+.026,pitch,dur*.97,v*.522,.059)
                    self.note("bows","vlnsus",b+.056,pitch+12,dur,v*.248,.411)
                t = seconds(dur*.5+.047)
                for side in (-1.,1.):
                    q = t*frequency(pitch)*(1.+side*.0027)-.089*np.exp(-47.*t)
                    q += .036*sin(5.47*t)*smooth(0.,.413,t)+self.rand()
                    y = sin(q)+.39*sin(2.*q+.059)+.167*sin(3.*q+.031)
                    y *= gate(t,.036,min(.135,.156*dur))
                    add(self.groups["air"],.5*b,y,v*.109,.56*side)
        for start,notes in ((0,(64,67,72)),(19,(75,72,68,65)),(29,(64,67,72)),
                           (41,(70,67,65)),(56,(78,73,70,65)),(79,(65,67,72,76))):
            for j,n in enumerate(notes):
                self.glass(start+1.43*j,n,2.12,.217,(-1)**j*.48)
        for j,n in enumerate((53,60,65,69,72,77,81,84)):
            self.glass(94.+.102*j,n,1.8,.19+.019*(j%3),.644*(-1)**j)

    def accents(self):
        for b,root,v in ((4,29,1.01),(16,27,.79),(24,34,.657),(32,25,.811),
                         (40,27,.721),(48,24,.738),(52,29,.763),(56,30,.687),
                         (68,27,.789),(76,25,.598),(86,29,1.08),(94,29,1.13)):
            t = seconds(1.887)
            q = frequency(root)*t-2.68*np.exp(-23.*t)
            y = sin(q)+.42*sin(2.02*q+.041)+.219*cloud(t,self.rng,46,168)
            y *= np.exp(-3.79*t)*gate(t,.011,.18)
            add(self.groups["air"],b*.5+.003,y,v*.845)
            self.hit(b,"crash",.591*v,4.11,-.601,.847)
            self.hit(b+.032,"susp",.474*v,4.67,.637,1.017)
            if b in (4,52,68,86,94):
                self.hit(b+.046,"anvil",.187*v,1.51,.216,.683)
        for end,duration,v in ((4,1.71,.61),(16,.96,.59),(24,.78,.41),(32,1.35,.55),
                               (40,1.41,.57),(48,1.21,.49),(52,1.28,.65),(56,.67,.43),
                               (68,1.24,.58),(76,1.14,.33),(86,2.24,.717),(94,1.08,.54)):
            t = seconds(duration)
            u = t/duration
            for side in (-1.,1.):
                y = .348*cloud(t,self.rng,137,677)+.15*cloud(t,self.rng,512,3764)
                y += .084*cloud(t,self.rng,2160,9184)*u
                for octave in range(5):
                    f = 27.5*2.**(octave-1.79+4.31*u)
                    y += .163*sin(np.cumsum(f)/SR+self.rand())*np.exp(-.5*(np.log2(f/373.)/.97)**2)
                y *= u**2.18*gate(t,.026,.024)
                add(self.groups["air"],end*.5-duration-.023,y,.415*v,.73*side)
            self.hit(end-.074,"susp",v*.614,duration*1.84,.33,.923,True)
            if end in (4,16,32,52,68,86,94):
                count = 9 if end!=86 else 13
                for i in range(count):
                    ramp = (i+1)/count
                    at = end-1.73*(1.-i/count)
                    self.hit(at,"snare2" if i%2 else "snare3",v*.464*ramp**1.9,
                             .398,.372*(-1)**i,.738+.177*ramp)

    def performance(self):
        for j,(start,key,style,energy,kit,weight) in enumerate(BARS):
            stop = BARS[j+1][0] if j+1<len(BARS) else 96
            count = stop-start
            root,chord = HARMONY[key]
            self.kit(start,count,style,kit)
            self.motor(start,count,root,energy,style)
            self.strings(start,count,root,chord,energy,weight,style)
        self.melody()
        self.accents()
        assert self.clock==list(range(0,N,BEAT))
        read_note.cache_clear()

    def print(self):
        # Each section gets a distinct room and a light pulse of reduction.
        # No tempo shift or editorial side-chain silence at a camera event.
        targets = {
            "drums":(-25.59,34,0.,0.), "kit":(-25.73,72,.132,.13),
            "bass":(-25.86,31,.018,.761), "ostinato":(-25.91,92,.162,.23),
            "bows":(-25.79,94,.241,.239), "horns":(-25.27,78,.186,.181),
            "air":(-27.21,34,.18,.329)}
        total = np.zeros((N,2),dtype="float32")
        duck = ndimage.uniform_filter1d(self.duck,round(.016*SR))
        info = {}
        for name,(target,low,space,amount) in targets.items():
            x = self.groups.pop(name)
            x = band(x,low,0).astype("float32")
            if name in ("ostinato","horns","bows"):
                x -= .212*body(x,3193.,1.18).astype("float32")
            if space>0:
                tail = 2.21 if name in ("horns","bows") else 1.29 if name!="kit" else .774
                t = seconds(tail)
                for c in range(2):
                    impulse = cloud(t,self.rng,159,5412)*np.exp(-6.37*t/tail)*smooth(.021,.114,t)
                    impulse /= np.linalg.norm(impulse)
                    for ms,g in ((32,.35),(46,-.22),(61,.23),(93,.14)):
                        impulse[round((ms+self.rand(-2.,2.))*.001*SR)] += g
                    src = x[:,c]*.68+x[:,1-c]*.32
                    x[:,c] += space*signal.oaconvolve(src,impulse.astype("float32"))[:N]
            x *= (1.-amount*(1.-duck))[:,None]
            x = at_level(x,target)
            total += x
            info[name] = level(x)
        t = np.arange(N,dtype="float32")/SR
        # Lift the last eight-beat phrase. Retain a pulse under the two
        # rising red lights and the final brief breath before the start.
        automation = np.interp(t,[0.,.48,1.24,1.81,1.974,2.,4.8,7.8,10.,14.,18.,
                21.,25.5,27.7,28.2,32.6,35.,37.,39.5,41.,42.64,42.946,43.,45.42,
                46.91,47.,47.491,47.91,48.],
                [.988,1.,1.07,.94,.838,1.062,1.,1.01,.964,.957,1.078,
                 1.,1.041,1.036,.991,1.,1.034,.97,.962,.989,.902,.85,1.134,
                 1.094,.961,1.127,1.052,.778,.372]).astype("float32")
        total *= automation[:,None]
        power = np.mean(total*total,axis=1)
        energy = np.sqrt(np.maximum(0.,ndimage.uniform_filter1d(power,round(.221*SR))))
        total *= np.maximum(1.,energy/.202)[:,None]**(-.38)
        total *= gate(t,.009,.195)[:,None]
        return at_level(total,-19.70),info


def build(folder):
    folder.mkdir(parents=True,exist_ok=True)
    count = verify_library()
    ensemble = Orchestra()
    ensemble.performance()
    wave,groups = ensemble.print()
    sf.write(folder/"score.wav",wave,SR,subtype="FLOAT")
    info = dict(title="破风 · 一镜到底",bpm=120,beats=96,seconds=DURATION,
        pulse_samples=ensemble.clock,bank_sources_verified=count,played_notes=ensemble.notes,
        buses_rms_db=groups,beats_per_measure=[4]*21+[2,4,4,2],
        principal_accents={"launch":96000,"level":2064000,"finish":2256000})
    (folder/"score.json").write_text(json.dumps(info,ensure_ascii=False,indent=2)+"\n")
    print("Score",ensemble.notes,"notes",level(wave),"dB RMS",flush=True)
    return info


if __name__=="__main__":
    build(OUTPUT/"work")
