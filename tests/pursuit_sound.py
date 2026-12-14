"""Independent checks of the 48-second pursuit soundtrack.

Run from Pole63R2 with python -B tests/pursuit_sound.py. Only the WAVs,
the published mix report, local sample bank and the 24 Hz camera track
are required. AAC verification is audio-only and creates no video.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from math import cos, sin
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
for name in ("OPENBLAS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","OMP_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np
from scipy import signal
from scipy.spatial.transform import Rotation
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import race
import route

OUT = ROOT/"build"/"pursuit-audio"
TRAJECTORY = ROOT/"build"/"pursuit-path.json"
LIB = ROOT/"assets"/"sound"
FF = os.getenv("FFMPEG",shutil.which("ffmpeg"))
PROBE = os.getenv("FFPROBE",shutil.which("ffprobe"))
SR,N,PCM = 48000,2304000,8388608
STEMS = ("engine","foley","sfx","music","mix")
EVENTS = dict(launch=2,level=43,finish=47)
BEATS = np.arange(96)*24000
BRIDGES = [13.4,501.4,2113.4,2713.4]
ARCHES = [1230.+i*6.25 for i in range(17)]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def level(x):
    return round(float(10.*np.log10(max(np.mean(x*x),1.e-20))),4)


def loudness(path):
    cmd = [FF,"-nostdin","-hide_banner","-nostats","-threads","1","-filter_threads","1",
           "-i",str(path),"-vn","-map","0:a:0","-af","loudnorm=I=-14.6:TP=-1.7:LRA=11:print_format=json","-f","null","-"]
    log = subprocess.run(cmd,check=True,capture_output=True,text=True).stderr
    data = json.loads(log[log.rfind("{"):log.rfind("}")+1])
    return dict(integrated_lufs=float(data["input_i"]),true_peak_dbtp=float(data["input_tp"]),
                lra_lu=float(data["input_lra"]))


def files(folder):
    result,waves = {},{}
    for k in STEMS:
        path = folder/(k+".wav")
        info = sf.info(path)
        assert (info.format,info.subtype,info.channels,info.frames,info.samplerate)==(
            "WAV","PCM_24",2,N,SR)
        pcm,rate = sf.read(path,dtype="int32")
        assert rate==SR and pcm.shape==(N,2) and not np.any(pcm&255)
        pcm >>= 8
        assert np.max(abs(pcm))<PCM and not np.any(pcm[[0,-1]])
        waves[k] = pcm
        x = pcm/PCM
        r = float(np.corrcoef(x.T)[0,1])
        mono = level(x.mean(axis=1))-level(x)
        lr = level(x[:,1])-level(x[:,0])
        blocks = x.reshape(-1,4800,2)
        floor = float(10.*np.log10(np.min(np.mean(blocks*blocks,axis=(1,2)))))
        assert r>.35 and mono>-2. and floor>-53.,(k,r,mono,floor)
        assert abs(lr)<1.5
        met = loudness(path)
        assert met["true_peak_dbtp"]<-1.5
        result[k] = dict(path=path.name,frames=N,sample_rate=SR,channels=2,bits=24,
                         sha256=digest(path),rms_dbfs=level(x),min_100ms_dbfs=round(floor,3),
                         peak_sample_dbfs=round(float(20.*np.log10(np.max(abs(x)))),3),
                         stereo_correlation=round(r,5),right_minus_left_db=round(lr,3),
                         mono_fold_delta_db=round(mono,3),**met)
    assert abs(result["mix"]["integrated_lufs"]+14.6)<.11
    assert abs(result["mix"]["right_minus_left_db"])<.65
    e = int(np.max(abs(waves["engine"]+waves["foley"]-waves["sfx"])))
    m = int(np.max(abs(waves["music"]+waves["sfx"]-waves["mix"])))
    assert e==m==0
    result["integer_null_test"] = dict(engine_plus_foley_minus_sfx_lsb=e,
                                        sfx_plus_music_minus_mix_lsb=m)
    print("Five 24-bit stereo stems, exact 2,304,000-frame null test",flush=True)
    return result,waves


def score(scene,pcm):
    # Check the score against a time-domain measurement. The short-window
    # envelope estimate does not use the composer's list of note onsets.
    notes = scene["score"]
    assert notes["bpm"]==120 and notes["beats"]==96 and notes["seconds"]==48.
    assert notes["pulse_samples"]==BEATS.tolist()
    assert notes["beats_per_measure"]==[4]*21+[2,4,4,2]
    assert notes["principal_accents"]=={k:s*SR for k,s in EVENTS.items()}
    manifest = json.loads((LIB/"sample-sources.json").read_text())
    assert len(manifest["sources"])==notes["bank_sources_verified"]==74
    for asset in manifest["sources"]:
        assert digest(LIB/asset["sample"])==asset["sha256"]
    music = pcm["music"].mean(axis=1)/PCM
    hi = signal.sosfilt(signal.butter(2,1780.,btype="highpass",fs=SR,output="sos"),music)
    env = np.sqrt(np.mean(hi.reshape(-1,240)**2,axis=1))
    rise = np.maximum(np.diff(np.log(.062+env)),0.)
    p = np.abs(np.fft.rfft(rise,n=131072))
    bpm = np.fft.rfftfreq(131072,.005)*60.
    k = (bpm>70.)&(bpm<172.)
    tempo = float(bpm[k][np.argmax(p[k])])
    assert abs(tempo-120.)<.25,tempo
    beats = [level(music[n:n+2400]) for n in BEATS]
    assert min(beats)>-52.
    impacts = {}
    for key,sec in EVENTS.items():
        n = sec*SR
        row = dict(seconds=sec,sample=n,trajectory_frame=1+sec*24,picture_frame=1+sec*60)
        for name in ("music","mix"):
            x = pcm[name]
            delta = level(x[n:n+3792]/PCM)-level(x[n-6384:n-1584]/PCM)
            row[name+"_rise_db"] = round(delta,3)
            assert delta>dict(launch=9.,level=5.,finish=3.)[key],(key,name,delta)
        impacts[key] = row
    lamps = []
    for n in (20000,52000):
        row = dict(seconds=round(n/SR,7),sample=n,picture_frame=n//800+1)
        for name in ("foley","mix"):
            def bell(i):
                a = pcm[name][i:i+3840].mean(axis=1)/PCM
                z = np.exp(2j*np.pi*1046.502*np.arange(len(a))/SR)@a
                return 20.*np.log10(max(abs(z)/len(a),1.e-9))
            diff = float(bell(n)-bell(n-4800))
            assert diff>16.,(name,n,diff)
            row[name+"_lamp_attack_db"] = round(diff,3)
        lamps.append(row)
    assert [a["sample"] for a in scene["field"]["lamps"]]==[20000,52000]
    print("Tempo",round(tempo,3),"BPM, 96 quarter notes, impacts",
          [x["mix_rise_db"] for x in impacts.values()],flush=True)
    return dict(measured_bpm=round(tempo,4),quietest_50ms_beat_dbfs=min(beats),
                library_sha256=digest(LIB/"sample-sources.json"),impacts=impacts,lamps=lamps)


def geometry(scene):
    field = scene["field"]
    assert digest(TRAJECTORY)==field["path_sha256"]
    rows = json.loads(TRAJECTORY.read_text())["rows"]
    assert len(rows)==1152 and field["trajectory_hz"]==24
    assert all(r["frame"]==n+1 and abs(r["t"]-8.-n/24.)<1.e-8 for n,r in enumerate(rows))
    eye = np.array([r["eye"] for r in rows])
    for car in range(13):
        at = race.coords(car,8.)
        assert all(race.coords(car,8.+n/60.)==at for n in range(121))
    assert field["locked_grid"]==dict(max_grid_speed_mps=0.,tyre_peak_before_start=0.)
    assert 2.<field["launch"]["first_tire_sound_s"]<2.15
    assert field["propulsion"]["type"]=="virtual FPV"
    assert field["propulsion"]["motors"]==4
    assert field["propulsion"]["rms_db"]<-32.
    finish = race.coords(12,55.)[0]
    assert abs(finish+2.948-route.LENGTH)<1.e-6
    travel = race.coords(12,56.)[0]-finish
    assert 85.<travel<91.
    for key,sec in EVENTS.items():
        marker = field[key]
        assert marker["sample"]==sec*SR and marker["trajectory_frame"]==sec*24+1
    assert field["lead"]["frame_60fps"]==2582 and field["lead"]["sample"]==2064800

    # Check geometric position directly on the 24 Hz trajectory. For a
    # non-integral pass instant use the two bracketing positions. The
    # acoustic pan includes the retarded direct path, so check the other
    # car's position relative to the hero, not relative to centre screen.
    def optical(j,i):
        row = rows[j]
        p = np.asarray(route.road(*race.coords(i,row["t"]),.48))-eye[j]
        rot = Rotation.from_quat(np.roll(row["q"],-1))
        x,y,z = rot.inv().apply(p)
        assert z<0.
        return .5-row["lens"]*x/(36.*z),np.linalg.norm(p)
    cars = field["vehicles"]
    assert len(cars)==len(scene["motors"])==13
    pass_times = []
    for i,unit,motor in zip(range(12,-1,-1),cars,scene["motors"],strict=True):
        assert unit["name"]==race.CARS[i]["name"]==motor["name"]
        assert unit["number"]==race.CARS[i]["number"]==motor["number"]
        assert 0.<unit["doppler"][0]<1.<unit["doppler"][1]<1.4
        gear = 1
        for change in motor["shifts"]:
            assert 2.<change["seconds"]<48.
            gear += 1 if change["direction"]=="up" else -1
            assert 1<=gear==change["gear"]<=8
        if i==12:
            continue
        entry = unit["pass_event"]
        physical = race.PASS[i]
        elapsed = physical-8.
        at = int(round(elapsed*SR))
        assert entry["sample"]==at
        assert entry["first_ahead_60fps"]==at//800+2
        assert entry["first_ahead_sampled_24hz"]==at//2000+2
        def lead(t):
            return race.coords(12,t)[0]-race.coords(i,t)[0]
        assert abs(lead(physical))<1.e-6 and lead(physical-1/60.)<0.<lead(physical+1/60.)
        j,f = divmod(at,2000)
        def projection(index):
            a = np.asarray(optical(j,index))
            return a+f/2000.*(np.asarray(optical(j+1,index))-a)
        sx,dist = projection(i)
        hx = projection(12)[0]
        assert abs(sx-entry["screen_x"])<.001 and abs(hx-entry["hero_screen_x"])<.001
        assert abs(dist-entry["distance_m"])<.01
        assert abs(entry["relative_pan"]-entry["own_pan"]+entry["hero_pan"])<.00003
        assert (sx-hx)*entry["relative_pan"]>0.
        pass_times.append(at)
    assert pass_times==sorted(pass_times) and pass_times[-1]==43*SR
    # A bridge plane uses the local tangent as its normal. This separate
    # intersection does not call the sound generator's track projection.
    errors = []
    for name,track in (("bridges",BRIDGES),("light_arch_passes",ARCHES)):
        for r,s in zip(field[name],track,strict=True):
            assert r["track_m"]==s and 5.<r["reflection_ms"]<45.
            u = route.angle(s)
            j = int(24*r["seconds"])
            sep = (eye[j:j+2]-route.road(s))@np.array([sin(u),cos(u),0.])
            assert sep[0]<=0.<sep[1]
            sample = (j+np.interp(0.,sep,[0.,1.]))*2000.
            errors.append(abs(sample-r["sample"]))
    assert max(errors)<5.
    print("13 continuous paths, 12 passes, 21 overhead reflections, final travel",
          round(travel,3),"m",flush=True)
    return dict(registered_pass_samples=pass_times,pass_directions_checked=len(pass_times),
                overhead_crossings_checked=len(errors),max_plane_error_samples=round(float(max(errors)),3),
                distance_in_final_second_m=round(travel,5))


def audio_codec(folder,reference,field):
    with TemporaryDirectory(dir=OUT,prefix="codec-") as tmp:
        path = Path(tmp)/"audio.m4a"
        cmd = [FF,"-nostdin","-v","error","-y","-threads","1","-filter_threads","1","-i"]
        subprocess.run(cmd+[str(folder/"mix.wav"),"-vn","-map","0:a:0","-c:a","aac",
                     "-b:a","320k","-ar","48000","-movie_timescale","48000","-t","48",str(path)],
                     check=True)
        result = inspect_audio(path,reference,field)
        result["movie_timescale"] = SR
        return result


def inspect_audio(path,reference,field):
    # This also accepts the final mux. Map only its first audio stream to
    # inspect the AAC priming edit and alignment without decoding pictures.
    cmd = [FF,"-nostdin","-v","error","-threads","1","-filter_threads","1","-i"]
    info = subprocess.check_output([PROBE,"-v","error","-select_streams","a:0","-of","json",
            "-show_entries","stream=time_base,start_pts,duration_ts,channels,codec_name",str(path)])
    s = json.loads(info)["streams"][0]
    assert (s["time_base"],s["start_pts"],s["duration_ts"],s["channels"],s["codec_name"])==(
        "1/48000",0,N,2,"aac")
    raw = subprocess.check_output(cmd+[str(path),"-vn","-map","0:a:0","-c:a","pcm_f32le","-f","f32le","-"])
    z = np.frombuffer(raw,dtype="<f4").reshape(-1,2)
    assert np.isfinite(z).all() and 0<=len(z)-N<1024
    tests = {2400,20000,52000,2*SR,43*SR,47*SR,round(47.72*SR)}
    tests.update(v["pass_event"]["sample"] for v in field["vehicles"][1:])
    tests.update(d["sample"] for k in ("bridges","light_arch_passes") for d in field[k])
    offsets = []
    for i in sorted(tests):
        sl = slice(max(i-3600,0),min(i+10800,N))
        x = reference[sl].mean(axis=1)/PCM
        y = z[sl].mean(axis=1).astype("float64")
        cross = signal.correlate(x,y,method="fft")
        lag = int(np.argmax(cross)-len(y)+1)
        corr = float(np.max(cross)/(np.linalg.norm(x)*np.linalg.norm(y)))
        assert lag==0 and corr>.98,(i,lag,corr)
        offsets.append(dict(sample=i,lag_samples=lag,correlation=round(corr,6)))
    result = loudness(path)
    assert result["true_peak_dbtp"]<-.9
    result.update(alignment=offsets,track_duration_samples=N,
                  decoded_tail_padding_samples=len(z)-N)
    return result


def verify(folder,stage,media=None):
    if not __debug__:
        raise RuntimeError("Run without -O to enable the tests.")
    if not FF or not PROBE:
        raise RuntimeError("The media interpreter needs FFmpeg and FFprobe.")
    if stage:
        scene = json.loads((folder/"scene.json").read_text())
    else:
        released = json.loads((folder/"mix-report.json").read_text())
        scene = released["scene"]
    position = geometry(scene)
    stats,pcm = files(folder)
    score_metrics = score(scene,pcm)
    aac = audio_codec(folder,pcm["mix"],scene["field"])
    assert abs(aac["integrated_lufs"]-stats["mix"]["integrated_lufs"])<.23
    result = dict(title="AI大奖赛 · 低空追逐 · 一镜到底",score="破风",bpm=120,quarter_notes=96,
                  duration=48.,fps=60,picture_frames=2880,samples_per_picture_frame=800,
                  trajectory_hz=24,trajectory_samples=1152,samples_per_trajectory_step=2000,
                  frame_numbering="1-based picture frames and trajectory rows, 0-based PCM samples",
                  clock="physical race time = 8 + sample/48000, no time remapping",
                  sample_rate=SR,channels=2,bits=24,pcm_frames=N,
                  stem_sum="engine + foley = sfx, sfx + music = mix",
                  scene=scene,checks=dict(geometry=position,score=score_metrics),
                  aac_320k_check=aac,**stats)
    if stage:
        (folder/"mix-report.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    else:
        for k in STEMS:
            assert released[k]["sha256"]==result[k]["sha256"]
        for k in ("checks","integer_null_test","pcm_frames","fps","picture_frames","trajectory_hz"):
            assert released[k]==result[k],k
    print("WAV",stats["mix"],flush=True)
    print("AAC",aac["integrated_lufs"],"LUFS",aac["true_peak_dbtp"],"dBTP,",
          len(aac["alignment"]),"zero-lag comparisons,",
          aac["decoded_tail_padding_samples"],"extra decoded samples",flush=True)
    if media:
        encoded = inspect_audio(media,pcm["mix"],scene["field"])
        assert abs(encoded["integrated_lufs"]-stats["mix"]["integrated_lufs"])<.23
        print("External AAC stream",media,encoded["integrated_lufs"],"LUFS",
              encoded["true_peak_dbtp"],"dBTP,",len(encoded["alignment"]),
              "zero-lag comparisons, min correlation",
              min(x["correlation"] for x in encoded["alignment"]),flush=True)
    print("Verified",folder,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage",action="store_true")
    parser.add_argument("--movie",type=Path,help="Also inspect the first AAC stream in the given 48 s release")
    options = parser.parse_args()
    verify(OUT/"staging" if options.stage else OUT,options.stage,options.movie)
