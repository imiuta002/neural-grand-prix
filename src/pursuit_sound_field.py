"""One uninterrupted listening position for the 48-second flying lap.

The scene uses one physical clock. Vehicle centres are always route.road
of race.coords, including the second after the stripe. Acoustic delay is
computed for a moving listener, not by retiming the score or the picture.
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from scipy import signal,ndimage
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
import soundfile as sf

import race,route
from r2_audio import (SR,ROOT,at_level,band,body,cloud,drift,digest,gate,lag,level,
                      mono,sin,smooth,stereo,terrace_crowd)
from pursuit_sound_motor import WORK,MARGIN
from pursuit_sound_music import add,seconds

N = 2304000
PATH = ROOT/"build"/"pursuit-path.json"
T = np.linspace(0.,48.,4609)
TICK = SR//96
SPEED = 343.
GANTRIES = (13.4,501.4,2113.4,2713.4)
ARCHES = tuple(1230.+6.25*j for j in range(17))
# Start in metres, number of 12 m bays, inside edge, number of seats high.
# The final row uses the home straight once more after a full lap.
STANDS = ((-162.,24,16.12,29),(540.,16,22.3,14),(1400.,13,16.73,17),
          (2010.,13,22.3,14),(2538.,24,16.12,29))


def xyz(car,physical):
    positions = np.array([race.coords(car,float(s)) for s in physical])
    return positions,np.asarray([route.road(a,b,.48) for a,b in positions],float)


def norm(x):
    return np.linalg.norm(x,axis=1)


def direction(x):
    return x/np.maximum(1.e-9,norm(x)[:,None])


def dot(a,b):
    return np.einsum("ij,ij->i",a,b)


def path_s(eye,hint):
    """Project the moving eye to the track centreline, retaining lap count."""
    guess = hint.copy()
    for _ in range(7):
        line = np.array([route.road(a) for a in guess])
        angle = np.array([route.angle(a) for a in guess])
        guess += np.sum((eye-line)[:,:2]*np.column_stack((np.sin(angle),np.cos(angle))),axis=1)
    return guess


def chunks(seconds_per_piece=5):
    for a in range(0,N,seconds_per_piece*SR):
        b = min(N,a+seconds_per_piece*SR)
        yield slice(a,b),np.arange(a,b)/SR


def curve(values,x):
    return np.interp(x,T,values)


def curve_f32(values):
    g = np.empty(N,dtype="float32")
    for section,x in chunks():
        g[section] = curve(values,x)
    return g


def band32(x,lo,hi,order=2):
    mode,corners = ("bandpass",(lo,hi)) if lo and hi else (
        ("highpass",lo) if lo else ("lowpass",hi))
    sos = signal.butter(order,corners,btype=mode,fs=SR,output="sos").astype("float32")
    return signal.sosfilt(sos,x.astype("float32",copy=False),axis=0)


def noise(n,rng,lo,hi):
    return at_level(band32(rng.standard_normal(n,dtype="float32"),lo,hi))


def phase(freq):
    return (np.cumsum(curve_f32(freq),dtype="float64")/SR%1.).astype("float32")


def point(t):
    return round(float(t)*SR)


def report_point(t):
    return dict(seconds=round(float(t),7),sample=point(t),trajectory_frame=round(float(t)*24+1,4))


class Flight:
    def __init__(self):
        raw = json.loads(PATH.read_text())
        self.source_hash = digest(PATH)
        rows = raw["rows"]
        assert len(rows)==1152 and raw["fps"]==24
        assert [r["frame"] for r in rows]==list(range(1,1153))
        assert np.max(abs(np.array([r["t"] for r in rows])-8.-np.arange(1152)/24.))<1.e-9
        ts = np.arange(len(rows))/24.
        def sample(k):
            return CubicSpline(ts,np.array([r[k] for r in rows]))(T)
        self.eye = sample("eye")
        self.lens = sample("lens")
        q = np.array([r["q"] for r in rows])
        for i in range(1,len(q)):
            if np.dot(q[i],q[i-1])<0:
                q[i] *= -1.
        stereo_axes = Rotation.from_quat(np.roll(CubicSpline(ts,q)(T),-1,axis=1))
        self.right = stereo_axes.apply([1.,0.,0.])
        self.front = stereo_axes.apply([0.,0.,-1.])
        self.alt = self.eye[:,2]
        self.speed = norm(np.gradient(self.eye,axis=0)*96.)
        self.bank = np.arcsin(np.clip(self.right[:,2],-1.,1.))
        hero,self.car = xyz(12,T+8.)
        self.road = hero[:,0]
        self.track = path_s(self.eye,self.road)
        self.pace = np.gradient(self.road)*96.
        self.pace[T<=2.] = 0.
        self.yaw = np.array([route.angle(q) for q in self.track])
        self.accel = ndimage.gaussian_filter1d(np.gradient(self.pace)*96.,8.)
        self.orbit = direction(self.car-self.eye)
        self.radius = norm(self.car-self.eye)
        assert np.min(self.pace)>=-1.e-6 and abs(self.road[47*96]+2.948-2700)<.001
        assert np.min(np.diff(self.track[T>5.]))>0.
        self.trace = dict(path_sha256=self.source_hash,trajectory_hz=24,trajectory_samples=len(rows),
                          physical_time_s=[8.,56.],lens_mm=extent(self.lens),
                          altitude_m=extent(self.alt),camera_speed_mps=extent(self.speed),
                          range_63_m=extent(self.radius),vehicles=[],stand_passes=[],bridges=[],
                          light_arch_passes=[],clock="t = 8 + audio_sample/48000")

    def locate(self,s):
        k = np.arange(len(self.track))>=5*96
        assert self.track[k][0] < s < self.track[-1]
        return float(np.interp(s,self.track[k],T[k]))

    def aim(self,position):
        vector = position-self.eye
        unit = direction(vector)
        x = dot(unit,self.right)
        forward = dot(unit,self.front)
        projection = .5+self.lens*x/(36.*np.maximum(.16,forward))
        pan = .839*np.tanh(x*(1.33+self.lens/19.))
        return pan,projection,forward

    def arrival(self,index):
        # Image and microphone share the same continuous pose. At reception
        # time t, solve |car(t-delay) - ear(t)| = c * delay for each ear.
        grid = np.arange(-96,len(T))/96.
        coords,sources = xyz(index,8.+grid)
        path = CubicSpline(grid,sources,axis=0)
        visible = sources[96:]
        pan,sx,front = self.aim(visible)
        rel = visible-self.eye
        off = norm(rel)/SPEED
        for _ in range(9):
            emitted = path(T-off)
            off = norm(emitted-self.eye)/SPEED
        delayed = path(T-off)
        center = norm(delayed-self.eye)
        assert np.max(abs(center/SPEED-off))<1.e-5
        ear_clock = []
        for k in (-1.,1.):
            ear = self.eye+self.right*(.087*k)
            delay = off
            for _ in range(4):
                delay = norm(path(T-delay)-ear)/SPEED
            emission = T-delay
            assert emission.min()>-MARGIN and np.all(np.diff(emission)>0.)
            ear_clock.append(emission)
        # Retain visual side even when the microphone has just passed a
        # car and can no longer see it. Do not flip channels behind the lens.
        source_pan = self.aim(delayed)[0]
        p = .67*pan+.33*source_pan
        v = np.gradient(coords[96:,0])*96
        v[T<=2.] = 0.
        forward = direction(np.gradient(visible,axis=0))
        active = smooth(.2,8.,v)
        rear = .5+.5*dot(forward,direction(visible-self.eye))*active
        # Expose the white car's exhaust when the camera drops behind it.
        # Neighbouring cars remain quieter even when the lens passes close.
        if index==12:
            focus = (.879+.166*rear)*np.clip((14./center)**.54,.761,1.165)
            focus *= (1.-.183*smooth(5.,12.,self.alt))
            focus *= np.interp(T,[0.,.51,1.72,1.978,2.062,2.82,7.8,15.,20.,
                         25.,28.,34.,37.,41.,42.98,43.09,46.8,47.04,47.94,48.],
                        [.704,.813,.837,.756,1.153,1.118,1.05,1.015,.978,
                         1.057,.99,1.01,1.02,1.047,1.023,1.102,1.036,.86,.538,.381])
            p *= .792
            self.hero_pan = p
        else:
            at = race.PASS[index]-8.
            close = np.exp(-((T-at)/(1.43 if index>1 else 1.946))**2)
            in_frame = smooth(-.15,.75,front)
            trail = np.exp(-((T-at-1.67)/2.11)**2)
            focus = (.047+.363*close+.134*trail+.095*in_frame)
            focus *= np.clip((14./center)**.784,.133,1.458)
            focus *= (1.-.38*smooth(6.,12.,self.alt))*(.86+.153*rear)
            focus *= 1.-.552*smooth(at+2.4,at+4.8,T)
            focus *= .19+.81*smooth(at-9.7,at-3.9,T)
            if index==0:
                focus *= 1.143
            focus *= .674+.326*smooth(1.97,2.4,T)
        timbre = np.clip((12./center)**.414,.264,1.)*(.59+.363*rear)
        timbre *= 1.-.199*smooth(6.,12.,self.alt)
        doppler = np.gradient(T-off)*96.
        details = dict(name=race.CARS[index]["name"],number=race.CARS[index]["number"],
                  range_m=extent(norm(rel)),doppler=extent(doppler),max_gain=round(float(focus.max()),5))
        if index!=12:
            _,hero_x,_ = self.aim(self.car)
            at = race.PASS[index]-8.
            attr = report_point(at)
            attr.update(first_ahead_sampled_24hz=int(np.floor(at*24.+.0001))+2,
                        first_ahead_60fps=int(np.floor(at*60.+.0001))+2,
                        screen_x=round(float(curve(sx,at)),5),
                        hero_screen_x=round(float(curve(hero_x,at)),5),
                        relative_pan=round(float(curve(p-self.hero_pan,at)),5),
                        hero_pan=round(float(curve(self.hero_pan,at)),5),
                        own_pan=round(float(curve(p,at)),5),distance_m=round(float(curve(norm(rel),at)),4))
            details.update(pass_event=attr)
        self.trace["vehicles"].append(details)
        return ear_clock,p,focus,timbre,v,rear


def extent(x):
    return [round(float(np.min(x)),5),round(float(np.max(x)),5)]


def render_car(folder,scene,car,engine,tire):
    rng = np.random.default_rng(660050+car*51)
    source,sr = sf.read(folder/f"motor-{car:02}.wav",dtype="float32")
    assert sr==SR and len(source)==N+SR
    et,p,focus,tone,v,rear = scene.arrival(car)
    # Low-mid intake and exhaust travel farther than turbine and valve
    # overtones. Use true source-domain time for the pressure and spray.
    dark = band32(source,0,1343)
    core = .64*dark+.36*source
    hs = source-core
    if car==12:
        hero = np.zeros((N,2),dtype="float32")
    air = noise(len(source),rng,167,1146)*.588+noise(len(source),rng,1179,7281)*.461
    air += noise(len(source),rng,55,277)*.377
    air *= np.interp(np.linspace(0.,1.,len(air)),np.linspace(0.,1.,1543),
                     rng.uniform(.658,1.223,1543)).astype("float32")
    air = at_level(air)
    if car==12:
        turbulence = .0248*(np.maximum(v,0.)/73.)**1.28
        turbulence *= (.918+.174*rear)*(.89+.109*drift(T,rng,6.14))
    else:
        at = race.PASS[car]-8.
        turbulence = .0142*(np.maximum(v,0.)/71.)**1.04
        turbulence *= 1.+1.782*np.exp(-((T-at-.19)/.397)**2)
    # No tyre contact motion before lights-out. Airborne camera wash has a
    # separate bus. The launch transient cannot start in a pre-roll handle.
    turbulence[T<=2.] = 0.
    floor = .19 if car==12 else .174
    for section,t in chunks():
        pan = curve(p,t)
        level_ = curve(focus,t)
        high = curve(tone,t)
        spray = curve(turbulence,t)
        for channel,k in enumerate((-1.,1.)):
            position = (curve(et[channel],t)+MARGIN)*SR
            i = position.astype(np.int32)
            w = position-i
            def sample(src):
                return src[i]*(1.-w)+src[i+1]*w
            y = (sample(core)+high*sample(hs))*floor*level_*np.sqrt(1.+k*pan)
            if car==12:
                hero[section,channel] = y
            engine[section,channel] += y
            tire[section,channel] += sample(air)*spray*level_*np.sqrt(1.+k*pan)
    if car==12:
        sf.write(folder/"hero.wav",hero,SR,subtype="FLOAT")
    return scene.trace["vehicles"][-1]


def track_reverb(scene,e,f):
    # Each fixed bridge returns the same engine a few milliseconds later.
    # Sound decays smoothly around a physical crossing. The 17 light arches
    # are separate glints of reflected road noise rather than impact clicks.
    for group,centres in (("bridges",GANTRIES),("light_arch_passes",ARCHES)):
        big = group=="bridges"
        for s in centres:
            at = scene.locate(s)
            speed = float(curve(scene.speed,at))
            height = float(curve(scene.alt,at))
            width = (4.71 if big else 1.51)/speed
            extent_s = .146+3.68*width
            a,b = max(0,point(at-extent_s)),min(N,point(at+extent_s))
            t = np.arange(a,b)/SR
            q = t-at
            roof = 8.58 if big else 8.06
            extra = 2.*max(.863,roof-height)
            # Height and obliquity move both the reflection time and body.
            delay = max(.0052,extra/SPEED)
            gate_ = np.exp(-((q-.004)/width)**2)
            halo = np.exp(-((q-.018)/(width*1.813))**2)
            for channel,k in enumerate((-1.,1.)):
                d = round((delay+.000417*k)*SR)
                ref = band32(e[a-d:b-d,1-channel],136,3689 if big else 5271)
                e[a:b,channel] += ref*gate_*(.309 if big else .19)
                d2 = round((.014+delay+.00127*k)*SR)
                hiss = band32(f[a-d2:b-d2,1-channel],298,5961)
                f[a:b,channel] += hiss*halo*(.333 if big else .207)
            scene.trace[group].append(dict(track_m=s,camera_height_m=round(height,3),
                                 reflection_ms=round(1000.*delay,3),**report_point(at)))


def grounds(scene,e,f,rng):
    for j,(s,bays,inner,rows) in enumerate(STANDS):
        end = s+bays*12.
        mask = (scene.track>s-131.) & (scene.track<end+128.)
        indices = np.flatnonzero(mask)
        a,b = indices[0]*TICK,min(N,(indices[-1]+1)*TICK)
        section = slice(a,b)
        if b<=a:
            continue
        t = np.arange(a,b)/SR
        # One source follows the closest occupied bay. A broad stereo bed
        # covers the rest of the spectators so no single listener is static.
        corner = np.clip(scene.track+3.,s,end)
        seat = np.asarray([route.road(c,-inner-4.1,4.3) for c in corner])
        meter = norm(seat-scene.eye)
        pan = scene.aim(seat)[0]*.49
        dist_to_car = norm(seat-scene.car)
        bounced = (meter+dist_to_car-scene.radius)/SPEED
        x = curve(1./np.maximum(meter/23.,.62)**.91,t)
        x *= curve(smooth(s-114.,s+5.,scene.track)*smooth(end+114.,end-5.,scene.track),t)
        focus = curve(pan,t)
        home = j in (0,4)
        voices = np.zeros((len(t),2),dtype="float32")
        # Different independent near and far groups around each bend.
        for start in np.arange(-1.276,t[-1]-t[0],1.993):
            u = np.arange(3*SR)/SR
            wave = terrace_crowd(u,rng,j%2==1)
            wave *= gate(u,.694,.948)[:,None]
            if rng.random()<.5:
                wave = wave[:,::-1]
            add(voices,start,wave,.896)
        voices = at_level(voices,-27.4 if home else -30.5)
        if not j:
            x *= .369+.493*smooth(2.022,2.654,t)+.177*smooth(4.5,5.861,t)
        elif j==4:
            x *= .803+1.017*smooth(46.14,47.26,t)
        else:
            x *= .816
        for channel,k in enumerate((-1.,1.)):
            f[section,channel] += voices[:,channel]*x*np.sqrt(1.+focus*k)
            g = curve(bounced,t)+.0053*k
            arr = np.arange(a,b)-g*SR
            y = np.interp(arr,np.arange(a,b),e[section,1-channel],left=0.,right=0.)
            y = band32(y,124,2682)
            reflection = (.212 if home else .163)*x*np.sqrt(1.+focus*k)
            e[section,channel] += reflection*y
        scene.trace["stand_passes"].append(dict(first_m=s,last_m=end,
            first_second=round(float(t[0]),4),last_second=round(float(t[-1]),4),
            nearest_m=round(float(meter.min()),3),level_db=level(voices*x[:,None])))


def propellers(scene,rng):
    # Four small, lightly detuned two-blade rotors. The air and motor
    # wash follow bank and thrust demand, never the starting grid lamps.
    dz = np.gradient(scene.alt)*96.
    bank = scene.bank
    airspeed = scene.speed
    thrust = 95.8+.22*airspeed+1.195*dz+.084*np.abs(scene.accel)
    thrust += 1.83*drift(T,rng,2.)
    air = np.zeros((N,2),dtype="float32")
    for j,scale in enumerate((.948,1.022,.982,1.051)):
        side = (-1.)**j
        turn = thrust*scale+side*bank*(18.2 if j<2 else 7.7)
        turn += .713*drift(T,rng,14.)+.312*drift(T,rng,63.)
        q = phase(turn)
        blades = sin(2.*q+.063*sin(q))
        y = (.521+.187*blades)*noise(N,rng,144,1398)
        y += .224*blades+.084*sin(4.*q+.035)+.031*sin(6.*q+.126)
        y += .24*noise(N,rng,68,344)+.188*noise(N,rng,890,3153)
        pan = .563*side+bank*.867
        for channel,k in enumerate((-1.,1.)):
            air[:,channel] += y*curve_f32(np.sqrt(1.+k*pan))
    amp = .732+.23*smooth(3.,65.,airspeed)+.103*drift(T,rng,4.8)
    amp += .117*smooth(7.,2.,scene.alt)
    air *= curve_f32(amp)[:,None]
    scene.trace["propulsion"] = dict(type="virtual FPV",motors=4,blades_per_motor=2,
                 nominal_rotor_hz=extent(thrust),rms_db=-36.46)
    return at_level(air,-36.46)


def turbulence(scene,rng):
    # Distinguish free air at the travelling microphone from tyre spray
    # tied to the car. Pre-launch there is only a quiet camera wind bed.
    pulse = 1.+.132*drift(T,rng,3.9)+.118*drift(T,rng,29.)
    lift = .029+.971*(scene.speed/76.)**1.38
    gain = pulse*lift*(.81+.178*smooth(9.,3.,scene.alt))
    air = np.zeros((N,2),dtype="float32")
    down = noise(N,rng,51,261)
    for channel,k in enumerate((-1.,1.)):
        y = .444*down+.549*noise(N,rng,96,731)
        y += .3*noise(N,rng,497,3362)+.182*noise(N,rng,1821,7778)
        y *= curve_f32(gain*(1.+k*.681*scene.bank))
        air[:,channel] += y
    return at_level(air,-32.77)


def lamp(target,frame,pan,rng):
    t = seconds(.317)
    pressure = cloud(t,rng,349,3478)*np.exp(-91.*t)
    phase = 1046.502*t-.012*np.exp(-72.*t)
    bell = sin(phase)+.49*sin(2.003*phase)+.196*sin(3.11*phase)
    y = .874*pressure+.897*bell*np.exp(-t*13.8)
    add(target,(frame-1)/24,y*gate(t,.0008,.071),.156,pan)


def impact(target,t0,strength,root,rng,pan):
    t = seconds(.936)
    p = root*t-.95*np.exp(-t*53.)-.77*np.exp(-t*18.)
    y = .873*sin(p)+.462*sin(2.*p+.063)+.321*cloud(t,rng,51,239)
    y *= np.exp(-t*6.9)
    y += .45*cloud(t,rng,146,1240)*np.exp(-t*29.)
    y += .27*cloud(t,rng,1127,8215)*np.exp(-t*64.)
    add(target,t0,y*gate(t,.0016,.081),strength,pan)
    for side in (-1.,1.):
        bloom = .47*cloud(t,rng,94,547)+.261*cloud(t,rng,581,4137)
        bloom *= gate(t,.018,.164)*np.exp(-t*4.49)
        add(target,t0+.009,bloom,.476*strength,.697*side)


def stings(scene,dst,rng):
    # The camera enters at three red lights. Only the two remaining
    # contacts are sounded, at exactly the two visible light changes.
    lamp(dst,11,-.033,rng)
    lamp(dst,27,.031,rng)
    for at in (1.49,1.727):
        t = seconds(.188)
        y = sin(62.*t-.493*np.exp(-t*67.))+.439*cloud(t,rng,55,137)
        add(dst,at,y*gate(t,.008,.081)*np.exp(-t*23.),.068)
    impact(dst,2.,.246,47.,rng,0.)
    impact(dst,43.,.202,45.,rng,.013)
    impact(dst,47.,.267,44.,rng,-.026)
    # The clutch bites after the signal. No skid or rolling rumble is
    # allowed to spill into the two-second stationary prelude.
    t = seconds(1.087)
    q = np.cumsum(398.+175.*smooth(.016,.29,t)-123.*smooth(.419,.969,t)+21.*drift(t,rng,21))/SR
    slip = .31*sin(q+.037*drift(t,rng,249))+.176*sin(2.013*q+.12)
    slip += .516*cloud(t,rng,159,851)+.38*cloud(t,rng,917,4541)
    slip *= smooth(.001,.148,t)*smooth(t[-1],.327,t)*(.631+.287*drift(t,rng,16.))
    add(dst,2.082,slip,.083,-.183)
    add(dst,2.112,lag(slip,.0013),.063,.274)
    scene.trace["lamps"] = [report_point((k-1)/24.) for k in (11,27)]
    scene.trace["launch"] = dict(**report_point(2.),first_tire_sound_s=2.082)
    scene.trace["level"] = report_point(43.)
    scene.trace["lead"] = dict(seconds=round(43.+1./60.,7),sample=2064800,frame_60fps=2582)
    scene.trace["finish"] = report_point(47.)


def wake(scene,dst,rng):
    # Air displaced by the outgoing wheels remains on the correct side
    # of the frame, including the orbit where the track direction reverses.
    for i in range(11,-1,-1):
        event = race.PASS[i]-8.
        _,opponent = xyz(i,8.+T)
        own = scene.aim(scene.car)[0]
        other = scene.aim(opponent)[0]
        spread = .393 if i==0 else .257 if i>8 else .336
        a,b = point(event-1.08),point(event+1.216)
        t = np.arange(a,b)/SR
        relative = np.clip((other-own)*1.34,-.829,.829)
        p = curve(relative,t)
        # The displaced pressure expands near the front wheels, then
        # the brighter wet wake falls back toward the screen edge.
        q = t-event
        bow = np.exp(-((q-.031)/spread)**2)
        spray = np.exp(-((q-.188)/(spread*1.18))**2)
        wave = bow*(.649*cloud(t,rng,57,262)+.527*cloud(t,rng,179,1498))
        wave += spray*(.387*cloud(t,rng,911,4870)+.186*cloud(t,rng,2708,8898))
        wave *= .941+.204*drift(t,rng,51.)
        gain = .0413 if i not in (0,10,11) else .0519
        if i==0:
            # At the last pass they share the optical column. The tyres
            # alone cross it. Keep the victory accent in the centre.
            gain = .056
            p = np.clip(p*.89,-.683,.683)
        dst[a:b] += stereo(wave*gate(t,.109,.182)*gain,p)
    for at,length,v in ((10.98,.56,.022),(14.77,.47,.019),
                        (28.53,1.21,.029),(37.58,.684,.022),(39.44,.477,.017)):
        t = seconds(length)
        brake = cloud(t,rng,339,3399)+.593*cloud(t,rng,110,689)
        brake += .41*at_level(body(brake,903.,6.18))
        brake += .219*sin(914*t-104.*t*t+.048*drift(t,rng,114))
        add(dst,at,brake*gate(t,.122,length*.594),v,.121*float(rng.choice((-1.,1.))))


def final_roar(scene,dst,rng):
    # Open a second tier at the finish. Keep the car accelerating beneath
    # the crowd for the entire final second, without a pitch freeze.
    for start,level_,side in ((42.81,-25.9,-.113),(45.98,-24.2,-.21),(46.39,-23.65,.166)):
        t = np.arange(SR*3)/SR
        cloud_ = terrace_crowd(t,rng,start<46.)
        cloud_ = at_level(cloud_,level_)
        if start<44.:
            shape = smooth(.177,.464,t)*smooth(2.81,.922,t)
        else:
            shape = .21+.817*smooth(46.81-start,47.332-start,t)
        signal_ = cloud_*shape[:,None]*stereo(np.ones_like(t),side)
        add(dst,start,signal_)


def build(folder=WORK):
    scene = Flight()
    rng = np.random.default_rng(631224)
    engine = np.zeros((N,2),dtype="float32")
    tire = np.zeros_like(engine)
    for car in range(12,-1,-1):
        render_car(folder,scene,car,engine,tire)
    assert not tire[:2*SR].any()
    scene.trace["locked_grid"] = dict(tyre_peak_before_start=float(abs(tire[:2*SR]).max()),
                                      max_grid_speed_mps=float(np.max(scene.pace[T<=2.])))
    print("Flight",scene.source_hash,"13 motor paths",level(engine),"dB",flush=True)
    # Short early asphalt return, moving naturally with the dry signal.
    engine += .118*lag(band32(engine[:,::-1],113,2921),.01046)
    engine += .069*lag(band32(engine,89,1633),.02712)
    track_reverb(scene,engine,tire)
    f = at_level(tire,-31.05)
    f += turbulence(scene,rng)
    f += propellers(scene,rng)
    grounds(scene,engine,f,rng)
    stings(scene,f,rng)
    wake(scene,f,rng)
    final_roar(scene,f,rng)
    for k,y in (("field",engine),("action",f)):
        print(k,level(y),"dB RMS",flush=True)
        sf.write(folder/(k+".wav"),y,SR,subtype="FLOAT")
    (folder/"field.json").write_text(json.dumps(scene.trace,ensure_ascii=False,indent=2)+"\n")
    return scene.trace


if __name__=="__main__":
    build()
