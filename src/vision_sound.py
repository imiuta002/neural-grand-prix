"""Director's cut · original stereo mix for the 526-frame closing film.

Use the released music and racing stems as the sole recording source.
Retain the score, ignition, overtaking sting and finish on the same clock.
Only the six alternate cameras between frames 2752 and 2977 change the
listening position. No Blender, decoded video or frame renders required.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
             "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np
import soundfile as sf
from scipy import ndimage
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize_scalar

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import film
import race
import vision
from r2_audio import (at_level, band, body, cloud, diffuse, digest, drift,
                      gate, helicopter, lag, level, mono, sin, smooth, stereo,
                      terrace_crowd)

SOURCE = ROOT/"build"/"audiofinal"
OUT = ROOT/"build"/"vision-audio"
STEMS = ("engine","foley","sfx","music","mix")
FIRST, LAST = 2566, 3091
SR, FPS, SPF, PCM = 48000, 24, 2000, 8388608
OFFSET = (FIRST-1)*SPF
SAMPLES = (LAST-FIRST+1)*SPF
FADE = 960
# Absolute positions from the fixed stations in finish_terrace.py.
SEATS = {2893: ((16.,-177.,9.55),1.), 2951: ((-15.9,-2.,7.45),-1.)}
# Flight telemetry from replay-air. Sampled every 8 frames plus the last.
# Frame, altitude, #63 screen x and range, #52 screen x and range.
AIR = {
    2752: ((2752,14.5,.45,52.8,.56,42.7), (2760,15.3,.44,49.7,.58,40.4),
           (2768,16.2,.43,46.6,.59,38.2), (2776,17.0,.42,43.5,.59,36.2),
           (2784,17.8,.43,40.5,.59,34.1), (2786,18.0,.43,39.8,.59,33.6)),
    2928: ((2928,17.3,.53,52.1,.44,41.3), (2936,16.5,.52,55.1,.46,42.5),
           (2944,15.7,.51,58.2,.48,43.9), (2950,15.2,.50,60.7,.50,45.1))
}


def spans():
    """Keep source EDL semantics, including the return to feed 1 at 2978."""
    start = FIRST
    current = vision.montage(start)
    for n in range(FIRST+1,LAST+2):
        if n==LAST+1 or vision.montage(n)!=current:
            yield start,n-1,current
            start,current = n,vision.montage(n)


def clock(first,last):
    return np.arange((last-first+1)*SPF)/SR


def width(x, multiplier):
    center = mono(x)[:,None]
    return center+(x-center)*multiplier


def timed_car(first,t,car=12):
    frames = np.arange(first,first+int(np.ceil(t[-1]*FPS))+1)
    seconds = np.array([film.FRAMES[f-1].t for f in frames])
    speed = np.array([(race.coords(car,u+.01)[0]-race.coords(car,u-.01)[0])/.02
                      for u in seconds])
    axle = np.array([race.position(car,u) for u in seconds])
    yaw = np.unwrap([race.heading(car,u) for u in seconds])
    # The white car's left front and the rival's right front. Match the
    # rolling-distance correction of the axle in shoot.key_all.
    x = -.8395 if car==12 else .8395
    dd = np.linalg.norm(np.diff(axle[:,:2],axis=0),axis=1)-x*np.diff(yaw)
    rotations = np.r_[0., np.cumsum(dd)]/(2.*np.pi*.36)
    f = first+t*FPS
    return np.interp(f,frames,speed),CubicSpline(frames,rotations)(f)


def tire_air(t,rng,velocity,wheel):
    """Near-field wheel hiss, a turbulent pocket and a subdued wet wake."""
    tilt = velocity/72.
    gust = 1.+.212*drift(t,rng,8.)+.147*drift(t,rng,81.)
    edge = 1.+.111*sin(wheel)+.058*sin(2.*wheel+.14)+.039*sin(12.*wheel+.052)
    slap = cloud(t,rng,60,214)*(.57+.074*sin(wheel+.12))
    wake = .54*cloud(t,rng,172,1122)+.366*cloud(t,rng,980,6040)*tilt
    water = cloud(t,rng,1777,8791)*(.19+.11*drift(t,rng,165.))
    return at_level((slap+wake+water)*gust*edge*tilt**1.67)


def fly(first,t,engine,foley,rng):
    knots = np.array(AIR[first])
    alt,x63,d63,x52,d52 = CubicSpline(knots[:,0],knots[:,1:],axis=0)(first+t*FPS).T
    incoming = first==2752
    # Camera moves ahead of the two cars, then follows them on the straight.
    # Both engines remain in the original take. The first lens looks back.
    projected = engine[:,::-1] if incoming else engine
    gain = (np.mean(d63)/d63)**.63
    m = width(projected,.35 if incoming else .26)
    m = band(m,54,3060 if incoming else 2740,aligned=True)
    mid = (x63+x52-1.)*.79
    m *= (gain[:,None]*stereo(np.ones_like(t),mid))
    e = at_level(m, -22.58 if incoming else -22.96)
    # Staggered three-blade helicopter, wind and a short diffuse road return.
    bank = (.135 if incoming else -.16)*sin(.51*t+.074)
    rotor,rate = helicopter(t,rng,alt,bank)
    rotor = at_level(rotor,-28.38 if incoming else -28.27)
    air = stereo(cloud(t,rng,187,2471),bank)
    air += .577*stereo(cloud(t,rng,67,581),-bank)
    air *= (1.+.19*drift(t,rng,6.))[:,None]
    far = band(width(foley,.81),73,3615,aligned=True)
    f = far*(.75 if incoming else .868)+rotor+at_level(air,-36.2)
    return e,f,dict(type="air",height_m=[float(alt[0]),float(alt[-SPF])],
                    rotor_rms_db=level(rotor),blade_passage_hz=rate,
                    range_63_m=[float(d63[0]),float(d63[-SPF])],
                    range_52_m=[float(d52[0]),float(d52[-SPF])])


def mirror(first,t,engine,foley,rng):
    # #63 left mirror. The near left-front tire is on the image RIGHT
    # throughout the shot. The orange car sits farther away at centre.
    v,wheel = timed_car(first,t)
    u = t/t[-1]
    pan = .435+.213*smooth(.08,.91,u)
    rubber = tire_air(t,rng,v,wheel)
    f = .788*foley+stereo(at_level(rubber,-28.99),pan)
    hiss = cloud(t,rng,413,3240)
    # A shallow cavity note moves with local air speed. Keep it irregular
    # so it reads as a bluff-body resonance rather than a warning tone.
    oscillation = np.cumsum((8.61*v+13.*drift(t,rng,21))/SR)
    lip = .64*at_level(body(hiss,674.,3.2))+hiss*.46
    lip += .278*sin(oscillation+.082*drift(t,rng,121))
    lip *= (.77+.29*drift(t,rng,13))*(v/v[0])**1.47
    f += stereo(at_level(lip,-34.12),-.235)
    pipe = band(mono(engine),89,367,aligned=True)
    e = width(engine,.833)+stereo(.138*pipe,.23)
    e = at_level(e,level(engine)+.24)
    return e,f,dict(type="mirror",mount="63 LF mirror",wheel_side="right",
                    tire_pan=[round(float(pan[0]),3),round(float(pan[-1]),3)])


def across(first,t,engine,foley,rng):
    # #52 front axle. The two tire centres line up at the original
    # overtaking accent and cross in opposite directions in a single take.
    n = first+FPS*t
    q = (n-2858.)/FPS
    v,w = timed_car(first,t,12)
    other_v,other_w = timed_car(first,t,0)
    white = tire_air(t,rng,v,w)
    orange = tire_air(t,rng,other_v,other_w)
    pan = -.564*np.tanh(q/.482)
    near_pan = -.619*pan-.074
    pressure = np.exp(-((q-.027)/.302)**2)
    approach = .705+.204*smooth(-.93,-.066,q)+.279*pressure
    # Preserve the score and the timing hit. Pull down only the new wheel
    # layers at the instant the original low-frequency hit opens.
    clear = 1.-.47*np.exp(-((q-.059)/.081)**2)
    tires = stereo(white*approach*clear,pan)
    tires += .647*stereo(orange*clear,near_pan)
    f = foley+at_level(tires,-27.84)
    bow = cloud(t,rng,52,378)+.431*cloud(t,rng,328,2259)
    bow *= np.exp(-((q+.058)/.267)**2)*clear
    f += stereo(at_level(bow,-34.63),-.653*np.tanh((q+.035)/.175))
    # Paint the white intake across the axle, keeping the orange car's
    # low crank orders close to the microphone. No restart of either engine.
    bright = band(mono(engine),378,3191,aligned=True)
    close = band(mono(engine),75,367,aligned=True)
    e = width(engine,.80)
    e += stereo(.121*bright*(.862+.197*pressure),pan)+stereo(.074*close,near_pan)
    e *= stereo(np.ones_like(t),pan*.194)
    e = at_level(e,level(engine)+.18)
    return e,f,dict(type="axle",mount="52 front axle",alignment_frame=2858,
                    alignment_sample=(2858-FIRST)*SPF,
                    white_tire_pan=[round(float(pan[0]),4),0.,round(float(pan[-1]),4)],
                    wet_wheel_rms_db=-27.84)


def car_path(first,x,car,seat):
    # Evaluate the same path as the film in presentation frames. This
    # includes the continuous ramp out of the final corner and the shutter
    # change just after the finish. Sound travels on its own physical clock.
    frames = np.arange(int(np.floor(first+x[0]*FPS))-1,
                       int(np.ceil(first+x[-1]*FPS))+2)
    coords = np.array([race.position(car,film.FRAMES[i-1].t) for i in frames])
    path = CubicSpline(frames,coords+[0.,0.,.46],axis=0)
    # Only the local stationary microphone can choose its own event time.
    guess = {(2893,12):2923.,(2893,0):2927.,(2951,12):2972.,(2951,0):2978.}[first,car]
    nearest = minimize_scalar(lambda n: np.linalg.norm(path(n)-seat),
                              bounds=(guess-3.,guess+3.),method="bounded")
    assert nearest.success and abs(nearest.x-guess)<.8
    focus = path(nearest.x)
    axis = path(nearest.x,1)
    axis /= np.linalg.norm(axis)
    pos = path(first+x*FPS)
    dist = np.linalg.norm(pos-seat,axis=1)
    travel = (pos-focus)@axis
    return dist,travel,float(nearest.fun),float(nearest.x)


def passby(first,t,car,rng,film_engine):
    seat,direction = SEATS[first]
    # Emission handles include the extra propagation time for the far cars.
    off = (first-FIRST)*SPF
    lower = off-round(.63*SR)
    upper = off+len(t)+round(.357*SR)
    x = (np.arange(lower,upper)-off)/SR
    dist,travel,radius,closest = car_path(first,x,car,np.array(seat))
    # The original track contains both cars. During the final push the
    # white intake occupies the left channel. The right-biased return is
    # slightly lower in pitch, consistent with the trailing orange car.
    front = car==12
    left,right = (film_engine[lower:upper]/PCM).T
    if front:
        source = .722*left+.278*right
    else:
        raw = .306*left+.694*right
        point = (closest-first)/FPS
        source = np.interp(point+.932*(x-point)-.0193,x,raw)
    level_curve = np.sqrt(np.maximum(.0003,ndimage.uniform_filter1d(source**2,3120)))
    # The original score opens at the timing line. Retain room for that
    # transient by only partially restoring the receding engine envelope.
    source /= level_curve**.696
    # Tame the thin transmission partials on the long broadcast lens.
    source -= .19*body(source,706.,.98)
    source += .267*band(source,104.,412.,aligned=True)
    source = at_level(source)
    dark = band(source,53,1680)
    fence = band(source,154,2923)
    h = cloud(x,rng,125,1468)
    spray = .691*cloud(x,rng,1212,7892)+.51*h+.51*cloud(x,rng,56,326)
    wake = np.exp(-((travel-2.7)/8.2)**2)
    spray *= (.68+.6*wake)*(1.+.173*drift(x,rng,42.))
    engine = np.zeros((len(t),2))
    weather = np.zeros_like(engine)
    # Relative propagation time, referenced to the closest acoustic point.
    # Both ears use their own non-linear time map. The opposite side of
    # the fence returns a shorter, darker image underneath the direct sound.
    closest_pitch = None
    for ear,sign in enumerate((-1.,1.)):
        d = np.sqrt(dist**2+.089**2-2.*.089*direction*sign*travel)
        arrival = x+(d-radius)/343.
        assert arrival[0]<0.<t[-1]<arrival[-1] and np.min(np.diff(arrival))>0.
        brightness = np.clip(1.-.0049*d,.32,.956)
        dry = dark+(source-dark)*brightness
        gain = (radius/d)**(.834 if first==2893 else .906)
        pan = direction*.782*np.tanh(2.42*travel/radius)
        gain *= np.sqrt(1.+sign*pan)*(.94+.114*travel/d)
        engine[:,ear] = np.interp(t,arrival,dry*gain)
        weather[:,ear] = np.interp(t,arrival,spray*gain*(radius/d)**.24)
        ext = 5.8 if first==2893 else 4.33
        wall = np.sqrt(d**2+2.*radius*ext+ext**2)
        delayed = x+(wall-radius)/343.
        reflected = fence*(radius/wall)**1.16*np.sqrt(1.-sign*pan*.57)
        engine[:,ear] += .282*np.interp(t,delayed,reflected)
        if not ear:
            event = (closest-first)/FPS
            ratio = 1./(np.gradient(arrival)*SR)
            closest_pitch = [round(float(np.interp(event+s,arrival,ratio)),4)
                             for s in (-.112,.112)]
    report = dict(number=63 if front else 52,nearest_frame=round(closest,3),
                  radius_m=round(radius,3),doppler_ratio_112ms=closest_pitch)
    return engine,weather,report


def terrace(first,t,film_engine,foley,rng):
    early = first==2893
    e = np.zeros_like(foley)
    f = np.zeros_like(e)
    cars = []
    for car,weight in ((12,1.),(0,.543 if early else .474)):
        block,spray,trace = passby(first,t,car,rng,film_engine)
        e += block*weight
        f += spray*weight
        cars.append(trace)
    # The near catch fence colors the spray and returns a weak, displaced
    # copy of the engine. Keep individual upright reflections very short.
    rail = lag(band(e[:,::-1],229,1831),.0094 if early else .0073)
    e += .109*rail
    e = diffuse(e,rng,.034 if early else .026,.73 if early else 1.05,.15)
    # Catch the low, less directional exhaust under the moving reflections.
    start = (first-FIRST)*SPF
    under = film_engine[start:start+len(t)]/PCM
    under = band(mono(under),65,563,aligned=True)
    e = at_level(e,-20.28 if early else -22.12)
    e = .529*np.tanh(e/.529)
    e += stereo(at_level(under,-33.2 if early else -34.2))
    spray = at_level(f,-29.73 if early else -30.79)
    near = terrace_crowd(np.arange(SR*3)/SR,rng,not early)
    start = round((.052 if early else 1.62)*SR)
    crowd = near[start:start+len(t)]
    d = (cars[0]["nearest_frame"]-first)/FPS
    duck = 1.-.55*np.exp(-((t-d)/.248)**2)
    voices = at_level(crowd,-29.58 if early else -29.3)*duck[:,None]
    # Keep the victory transient, spectator roar and the music's downbeat
    # at the approved sample. The last camera yields to the original tail.
    f = foley*(.815 if early else .982)+voices+spray
    # The broad pressure hit already belongs to the original finish.
    # Fold it across the stationary mic as #63 goes by. Do not move
    # the neighbouring spectators or change the underlying music.
    if not early:
        q = t-d
        motion = -.459*np.tanh(q/.056)*np.exp(-((q-.061)/.205)**2)
        f += (stereo(np.ones_like(t),motion)-1.)*foley
    return e,f,dict(type="stand",camera_xyz=SEATS[first][0],
                    direction="L to R" if early else "R to L",cars=cars,
                    near_crowd_rms_db=level(voices),spray_rms_db=level(spray))


def protect(base,e,f,music):
    """Hold the printed music and existing gain law. In the changed
    samples only, remove the tiny excess of isolated composite peaks.
    Avoid momentary crossfades to a different microphone at loud beats."""
    full = e+f+music
    knee = .716
    head = np.maximum(abs(full)-knee,0.)
    correction = (.048*np.tanh(head/.048)-head)*np.sign(full)
    change = abs(full-base)
    correction *= smooth(0.,.004,change)
    correction[[0,-1]] = 0.
    share = abs(e)/(abs(e)+abs(f)+.001)
    stats = dict(changed_percent=round(float(np.mean(abs(correction)>1./PCM)*100.),5),
                 residual_rms_db=level(correction))
    return e+correction*share,f+correction*(1.-share),stats


def delayed_stand(origin,frames,target):
    # The first wide camera change is less than five frames after closest
    # approach. A short real-time reflection bridges the two microphones.
    # Both sides stay in the altered intervals selected by vision.montage.
    end = (frames-FIRST)*SPF
    source = origin[end-round(.174*SR):end]/PCM
    tap = band(source[:,::-1],132,1924)
    response = np.zeros_like(target)
    for seconds,weight in ((.054,.201),(.078,.169),(.113,.126),(.164,.085)):
        n = round(seconds*SR)
        env = smooth(1.,.19,np.arange(n)/n)
        response[:n] += weight*tap[-n:]*env[:,None]
    return target+response


def read(stem):
    data,rate = sf.read(SOURCE/(stem+".wav"),start=OFFSET,frames=SAMPLES,dtype="int32")
    assert rate==SR and data.shape==(SAMPLES,2)
    return data>>8


def revoice(stage):
    if not __debug__:
        raise RuntimeError("Run without -O so the release checks are active.")
    assert (film.FPS,film.N,film.BPM)==(24,LAST,123)
    assert SAMPLES==1052000 and OFFSET==5130000
    stage.mkdir(parents=True,exist_ok=True)
    baseline = json.loads((SOURCE/"mix-report.json").read_text())
    for k in STEMS:
        assert digest(SOURCE/(k+".wav"))==baseline[k]["sha256"]
    printed_e,printed_f,music = read("engine"),read("foley"),read("music")
    engine,foley = printed_e.copy(),printed_f.copy()
    titles = {frame:name for frame,_,name in vision.CUTS}
    rows = []
    for a,b,camera in spans():
        if camera==1:
            continue
        sec = slice((a-FIRST)*SPF,(b-FIRST+1)*SPF)
        t = clock(a,b)
        rng = np.random.default_rng(6300520+a)
        pe,pf,mu = (x[sec]/PCM for x in (printed_e,printed_f,music))
        if camera==2:
            e,f,info = fly(a,t,pe,pf,rng)
            head,tail = (.069,.032) if a==2752 else (.042,.043)
        elif camera==3:
            e,f,info = terrace(a,t,printed_e,pf,rng)
            head,tail = (.047,.073) if a==2893 else (.049,.079)
        elif camera==4 and a==2787:
            e,f,info = mirror(a,t,pe,pf,rng)
            head,tail = .026,.066
        elif camera==4 and a==2834:
            e,f,info = across(a,t,pe,pf,rng)
            head,tail = .069,.04
        else:
            raise ValueError((camera,a,b))
        if a==2928:
            e = delayed_stand(engine,a,e)
            f = delayed_stand(foley,a,f)
        w = gate(t,head,tail)[:,None]
        if camera==3:
            # Doppler paths are independent of the original microphone,
            # so the two engine perspectives need a constant-power splice.
            e = np.sin(w*np.pi*.5)*e+np.cos(w*np.pi*.5)*pe
        else:
            e = pe+w*(e-pe)
        f = pf+w*(f-pf)
        e,f,control = protect(pe+pf+mu,e,f,mu)
        ei = np.rint(e*PCM).astype("int32")
        fi = np.rint(f*PCM).astype("int32")
        engine[sec] = ei
        foley[sec] = fi
        assert np.array_equal(ei[[0,-1]],printed_e[sec][[0,-1]])
        assert np.array_equal(fi[[0,-1]],printed_f[sec][[0,-1]])
        row = dict(first_frame=a,last_frame=b,feed=camera,title=titles[a],
                   start_sample=sec.start,end_sample_exclusive=sec.stop,
                   original_mix_rms_db=level(pe+pf+mu),mix_rms_db=level((ei+fi)/PCM+mu),
                   sfx_rms_db=level((ei+fi)/PCM),local_peak_control=control,**info)
        rows.append(row)
        print(a,b,titles[a],row["original_mix_rms_db"],"→",row["mix_rms_db"],control,flush=True)
    # Linear 20 ms fade matches the championship edit. Round the master
    # once and assign the single-LSB residual to effects, never to music.
    fade = np.arange(FADE)[:,None]/float(FADE)
    first_mix = np.rint((engine[:FADE]+foley[:FADE]+music[:FADE])*fade).astype("int32")
    music[:FADE] = np.rint(music[:FADE]*fade).astype("int32")
    engine[:FADE] = np.rint(engine[:FADE]*fade).astype("int32")
    foley[:FADE] = first_mix-music[:FADE]-engine[:FADE]
    fx = engine+foley
    for key,pcm in zip(STEMS,(engine,foley,fx,music,fx+music),strict=True):
        assert np.max(abs(pcm))<PCM
        assert not np.any(pcm[[0,-1]])
        sf.write(stage/(key+".wav"),pcm<<8,SR,subtype="PCM_24")
    (stage/"positions.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft",action="store_true",help="Audition in build/vision-audio/draft")
    parser.add_argument("--verify",action="store_true",help="Verify the published short only")
    args = parser.parse_args()
    check = [sys.executable,"-B",str(ROOT/"tests"/"vision_sound.py")]
    if args.verify:
        subprocess.run(check,check=True,cwd=ROOT)
        return
    stage = OUT/("draft" if args.draft else "staging")
    revoice(stage)
    if args.draft:
        return
    subprocess.run(check+["--stage"],check=True,cwd=ROOT)
    for name in (*[k+".wav" for k in STEMS],"mix-report.json"):
        os.replace(stage/name,OUT/name)
    print("Published",OUT/"mix.wav")


if __name__=="__main__":
    main()
