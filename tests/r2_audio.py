"""Streamed release checks. Run with python -B tests/r2_audio.py.

Independently measure the rendered files, not intermediate float caches.
In staging mode this writes the new delivery report only after all tests pass.
Normal mode is read-only apart from temporary codec files in build/audio-lab.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
            "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
import film

SR, FPS, SPF, N, PCM = 48000, 24, 2000, 6182000, 8388608
STEMS = ("engine", "foley", "sfx", "music", "mix")
LAB = ROOT/"build"/"audio-lab"
BASE = ROOT/"build"/"originalsound"
ORIGINAL = "ed3080d4affdc1ea1da9add33318cac05b5f5dc0bfa7927284f7ea37bb4b83e6"
MUSIC = "3a5feba6f10c16d22e0ec6658ac91c73d49326dae9457a450df0d9a983d1c758"
CLOCK = "6ba9a8f32f8ab37104dc78fdb5b325f5a80b227831725e9883ff5479ac7b7efc"
RANGES = ((224,281), (326,350), (945,998), (1348,1399),
          (2222,2275), (2324,2395), (2530,2613))
SPANS = tuple(((a-1)*SPF, b*SPF) for a,b in RANGES)
FFMPEG = os.environ.get("FFMPEG", shutil.which("ffmpeg"))
FFPROBE = os.environ.get("FFPROBE", shutil.which("ffprobe"))
BEATS = np.arange(264)*60./123.


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def db(v, digits=3):
    return round(float(20.*np.log10(max(1.e-16, v))), digits)


def level(x):
    return db(np.sqrt(np.mean(x*x)))


def balance(x):
    left, right = np.sum(x*x, axis=0)
    return db(np.sqrt(right/left))


def segment(root, name, a, b):
    y, rate = sf.read(root/(name+".wav"), start=int(a), stop=int(b))
    assert rate == SR and y.shape == (b-a, 2)
    return y


def secs(root, name, a, b):
    return segment(root, name, round(a*SR), round(b*SR))


def measure(path):
    # FFmpeg's loudnorm performs a 192 kHz peak scan. Only input statistics
    # are used, and none of the measured gain is applied to the master.
    cmd = [FFMPEG, "-nostdin", "-hide_banner", "-nostats", "-threads", "1",
           "-filter_threads", "1", "-i", str(path), "-af",
           "loudnorm=I=-14.6:TP=-1.7:LRA=11:print_format=json", "-f", "null", "-"]
    log = subprocess.run(cmd, check=True, capture_output=True, text=True).stderr
    values = json.loads(log[log.rfind("{"):log.rfind("}")+1])
    return {k: float(values["input_"+k]) for k in ("i", "tp", "lra", "thresh")}


def meter(path, stats):
    info = sf.info(path)
    assert (info.samplerate, info.channels, info.subtype, info.format, info.frames) == (
        SR, 2, "PCM_24", "WAV", N)
    avg, powers, cross, peak = stats[:2]/N, stats[2:4]/N, stats[4]/N, stats[5]
    corr = (cross-avg[0]*avg[1])/np.sqrt(np.prod(powers-avg**2))
    loss = db(np.sqrt(.5+cross/powers.sum()))
    result = measure(path)
    print(f"{path.stem:6} {result['i']:6.2f} LUFS  {result['tp']:5.2f} dBTP  "
          f"fold {loss:.2f} dB  corr {corr:.3f}", flush=True)
    assert 0.<peak<.9999 and result["tp"]<-.5
    assert loss>-2.5 and corr>.25 and np.max(abs(avg))<.00015
    if path.stem=="mix":
        assert result["tp"]<-1.5 and abs(result["i"]+14.6)<.15
        assert abs(db(np.sqrt(powers[1]/powers[0])))<1.
    return dict(path=path.name, sample_rate=SR, channels=2, bits=24, frames=N,
                duration=info.duration, sha256=digest(path), peak_sample_dbfs=db(peak),
                integrated_lufs=result["i"], true_peak_dbtp=result["tp"], lra_lu=result["lra"],
                stereo_correlation=round(float(corr),5), mono_fold_delta_db=loss,
                mean_dc=[round(float(v),8) for v in avg])


def stems(root, original):
    # Evaluate both exact integer equations and ensure edits never spilled
    # into other cameras, even at the two samples bordering each splice.
    assert digest(BASE/"mix.wav")==ORIGINAL
    assert digest(root/"music.wav")==digest(BASE/"music.wav")==MUSIC
    sums = {k: np.zeros(6) for k in STEMS}
    changes = {k: [0]*len(RANGES) for k in STEMS}
    delta_fx = delta_mix = 0
    quiet = 10.
    with contextlib.ExitStack() as ctx:
        wav = {k: ctx.enter_context(sf.SoundFile(root/(k+".wav"))) for k in STEMS}
        old = {k: ctx.enter_context(sf.SoundFile(BASE/(k+".wav"))) for k in STEMS}
        for k in STEMS:
            assert digest(BASE/(k+".wav"))==original[k]["sha256"]
        for i in range(0,N,SR):
            j = min(N, i+SR)
            y = {k: h.read(j-i, dtype="int32") >> 8 for k,h in wav.items()}
            delta_fx = max(delta_fx, int(abs(y["engine"]+y["foley"]-y["sfx"]).max()))
            delta_mix = max(delta_mix, int(abs(y["sfx"]+y["music"]-y["mix"]).max()))
            for k,x in y.items():
                prev = old[k].read(j-i, dtype="int32") >> 8
                changed = np.any(x != prev, axis=1)
                for q,(a,b) in enumerate(SPANS):
                    if i<b and j>a:
                        section = slice(max(i, a+1)-i, min(j, b-1)-i)
                        changes[k][q] += int(np.count_nonzero(changed[section]))
                        changed[section] = False
                assert not np.any(changed), (k, i+np.flatnonzero(changed)[:5])
                if i==0:
                    assert np.all(x[0]==0)
                if j==N:
                    assert np.all(x[-1]==0)
                z = x/PCM
                sums[k][:2] += z.sum(axis=0)
                sums[k][2:4] += np.sum(z*z, axis=0)
                sums[k][4] += float(np.sum(z[:,0]*z[:,1]))
                sums[k][5] = max(sums[k][5], np.max(abs(z)))
                if k=="mix":
                    block = z[:len(z)//480*480].reshape(-1,960)
                    window = np.arange(len(block))*480+i
                    mask = (window>=9600) & (window< N//480*480-21600)
                    quiet = min(quiet, float(np.sqrt(np.mean(block[mask]**2,axis=1)).min()))
    assert delta_fx==delta_mix==0 and db(quiet)>-55.
    assert not any(changes["music"])
    assert changes["foley"][1]==0  # keep every grid lamp untouched
    for q,(a,b) in enumerate(SPANS):
        assert changes["sfx"][q]>(b-a)*.71
    print("Exact sums and all locked samples OK", flush=True)
    meters = {k: meter(root/(k+".wav"), sums[k]) for k in STEMS}
    boundaries = {i*SPF for i,_ in film.CUTS if 0<i<film.N}
    boundaries.update(v for pair in SPANS for v in pair)
    highest = max(np.max(np.abs(np.diff(segment(root,"mix",a-1,a+1),axis=0)))
                  for a in boundaries)
    assert highest<.21
    meters["mix"].update(max_boundary_step=round(float(highest),5),
                         midfilm_quietest_10ms_db=db(quiet))
    meters["integer_null_test"] = dict(engine_plus_foley_minus_sfx_lsb=delta_fx,
                                       sfx_plus_music_minus_mix_lsb=delta_mix)
    return meters, changes


def clock(path):
    # Independent spectral estimate from 5 ms transient-energy windows. The
    # song is never retimed or restarted inside a slow-motion portrait.
    sos = signal.butter(2, 1780., fs=SR, btype="highpass", output="sos")
    zi = np.zeros((len(sos),2))
    envelope, levels, starts = [], [], []
    with sf.SoundFile(path) as wav:
        for x in wav.blocks(blocksize=SR):
            hi, zi = signal.sosfilt(sos, x.mean(axis=1), zi=zi)
            y = hi[:len(hi)//240*240].reshape(-1,240)
            envelope.extend(np.sqrt(np.mean(y*y,axis=1)))
            z = x[:len(x)//4800*4800].reshape(-1,9600)
            levels.extend(np.sqrt(np.mean(z*z,axis=1)))
        attacks = []
        for sec in BEATS:
            n = round(sec*SR)
            assert abs(n-sec*SR)<=.5
            wav.seek(n)
            starts.append(level(wav.read(2400)))
            if n:
                wav.seek(n-1920)
                z = signal.sosfilt(sos, wav.read(2592).mean(axis=1))
                attacks.append(level(z[1920:])-level(z[912:1584]))
    x = np.maximum(np.diff(np.log(.062+np.asarray(envelope))),0.)
    size = 2**20
    f = np.fft.rfftfreq(size,d=.005)*60.
    power = np.abs(np.fft.rfft(x, n=size))
    band = (f>=70.) & (f<=172.)
    estimated = f[band][power[band].argmax()]
    ratio = power[band].max()/np.median(power[band])
    assert abs(estimated-123.)<.2 and ratio>4.
    assert len(starts)==264 and min(starts)>-35.
    return dict(estimated_bpm=round(float(estimated),4),
                spectral_prominence_over_median=round(float(ratio),3),
                evaluated_quarters=len(starts), quietest_first_50ms_db=min(starts),
                median_high_attack_rise_db=round(float(np.median(attacks)),3),
                quietest_full_100ms_db=db(min(levels)))


def events(root):
    def tone(y):
        x = y.mean(axis=1)
        p = np.exp(-2j*np.pi*1046.5*np.arange(len(x))/SR)
        return db(abs(np.dot(x,p))/len(x))
    lamps = []
    for instant in (6.3,7.,7.7,8.4,9.1):
        t = film.outtime(instant)
        row = dict(seconds=round(t,6), sample=round(t*SR))
        for stem in ("foley","mix"):
            before = tone(secs(root,stem,t-.10,t-.02))
            after = tone(secs(root,stem,t,t+.08))
            assert after-before>10. and after>-35.
            row[stem+"_1046hz_rise_db"] = round(after-before,3)
        lamps.append(row)
    passes = []
    for frame, direction in ((968,-1), (2363,1)):
        sec = (frame-1)/24.
        row = dict(frame=frame, seconds=round(sec,6), direction="L to R" if direction>0 else "R to L")
        for stem in ("sfx", "mix"):
            first,last = (945,998) if direction<0 else (2324,2395)
            ends = [balance(segment(root,stem,(n-1)*SPF,n*SPF)) for n in (first,last)]
            assert direction*ends[0]<-.1 and direction*ends[1]>.1, (frame,stem,ends)
            row[stem+"_right_minus_left_db_first_last_frame"] = ends
            for ms in (50,180):
                sides = [balance(secs(root,stem,sec+i*ms*.001-.022,sec+i*ms*.001+.022))
                         for i in (-1,1)]
                assert direction*sides[0]<-.45 and direction*sides[1]>.45, (row,stem,ms,sides)
                row[f"{stem}_right_minus_left_db_{ms}ms_before_after"] = sides
        print("Stereo", frame, row["direction"], row["mix_right_minus_left_db_50ms_before_after"])
        passes.append(row)
    impacts = {}
    for key, s in (("launch",10.), ("lead",51.), ("finish",55.), ("card",58.)):
        t = film.outtime(s)
        rise = level(secs(root,"mix",t,t+.079))-level(secs(root,"mix",t-.133,t-.033))
        assert rise>(6. if key in ("launch","lead") else 1.)
        impacts[key] = dict(sec=round(t,6), sample=round(t*SR), rise_db=round(rise,3))
    assert impacts["lead"]["sample"]==5714000 and impacts["finish"]["sample"]==5942000
    return dict(signal_lamps=lamps, trackside_passes=passes, impacts=impacts,
                overtakes={c["name"]:round(film.outtime(c["pass_s"]),6)
                           for c in reversed(film.CARS) if c["pass_s"] is not None})


def cutlist(root, baseline):
    data = np.asarray([fr.src for fr in film.FRAMES]+[60.*24.],dtype="<f8")*SPF
    assert hashlib.sha256(data.tobytes()).hexdigest()==CLOCK
    assert (film.FPS, film.N, film.BPM)==(24,3091,123)
    assert len(film.PORTRAITS)==len(film.CARS)==13
    shots = []
    for (i,title),(j,_) in zip(film.CUTS, film.CUTS[1:]+[(film.N, "")]):
        row = dict(title=title, from_sec=round(i/FPS,6), to_sec=round(j/FPS,6))
        for k in ("music","sfx","mix"):
            row[k+"_rms_db"] = level(segment(root,k,i*SPF,j*SPF))
        shots.append(row)
    assert len(shots)==len(film.CUTS)
    assert {224,326,945,1348,2240,2324,2530} <= {k+1 for k,_ in film.CUTS}
    poses_file = ROOT/"build"/"profile-poses.json"
    poses = json.loads(poses_file.read_text()) if poses_file.is_file() else {}
    portraits = []
    for p,record in zip(film.PORTRAITS,baseline["portraits"], strict=True):
        assert (record["car"], record["first_frame"], record["last_frame"])==(
            p.name, p.first, p.first+p.length-1)
        a = p.first*SPF
        b = a+p.length*SPF
        assert not any(a<d and b>c for c,d in SPANS)
        side = 1 if record["car_side"]=="R" else -1
        for j in range(p.length):
            expected = p.start_original+p.offset(j)/FPS
            assert abs(data[p.first+j]-expected*SR)<1.e-6
            if poses:
                pose = poses[str(p.first+j+1)]
                assert pose["name"]==p.name and side==pose["side"]
                assert (pose["cx"]-.5)*side>.05
        fx = segment(root, "sfx", a+SR//2, b-SR//2)
        mx = segment(root, "mix", a+SR//2, b-SR//2)
        mu = segment(root, "music", a, b)
        floor = min(level(row) for row in mu[:len(mu)//4800*4800].reshape(-1,9600))
        width = level(fx[:,0]-fx[:,1])-level(fx[:,0]+fx[:,1])
        beats = int(np.count_nonzero((BEATS>=p.start)&(BEATS<p.end)))
        assert width<-12. and side*balance(fx)>.7 and side*balance(mx)>.08
        assert floor>-36. and beats>=8
        portraits.append(dict(record,quarter_notes=beats, music_quietest_100ms_db=floor,
                              mix_right_minus_left_db=balance(mx), sfx_right_minus_left_db=balance(fx),
                              sfx_side_to_center_db=round(width,3)))
    return dict(shots=shots,portraits=portraits,camera_poses_checked=bool(poses))


def camera_checks(root, cues):
    expected = [[961,965,968,971,975],[2355,2360,2363,2367,2371]]
    for (a,b),cue in zip(RANGES, cues, strict=True):
        assert (cue["first_frame"],cue["last_frame"])==(a,b)
        assert (cue["start_sample"],cue["end_sample_exclusive"])==((a-1)*SPF,b*SPF)
        x,y = (a-1)*SPF,b*SPF
        for k in ("sfx","music","mix"):
            assert abs(level(segment(root,k,x,y))-cue[k+"_rms_db"])<=.002
        assert cue["local_peak_control"]["peak_reduction_db"]<2.
        if a in (1348,2530):
            expected_shifts = [1383] if a==1348 else [2540,2584,2605]
            assert [round(f) for f in cue["hero_shift_frames"]]==expected_shifts
            assert cue["height_m"][0]>cue["height_m"][1]
        if a in (945,2324):
            rows = cue["closest"]
            assert set(expected[int(a>1000)]) <= {r["frame"] for r in rows}
            assert all(r["tangent_doppler_at_one_radius"][0]>1.>
                       r["tangent_doppler_at_one_radius"][1] for r in rows)
            assert all(r["range_m"]>0 for r in rows)
    def foley(i,j):
        return segment(root,"foley",(i-1)*SPF,j*SPF)
    static = balance(foley(227,268))
    mobile = balance(foley(2240,2273))
    assert static>1. and mobile<-1.
    def tail(path):
        x = segment(path,"engine",325*SPF,337*SPF)
        sos = signal.butter(3,[58.,218.],btype="bandpass",fs=SR,output="sos")
        return level(signal.sosfilt(sos,x,axis=0))
    near = round(tail(root)-tail(BASE),3)
    assert 0.<near<2.7
    rotor = []
    for a,b in ((1348,1399),(2530,2613)):
        # Periodicity is measured from the air's amplitude modulation in
        # the printed foley. A quiet rotor should still be distinguishable.
        z = foley(a+4,b-5).mean(axis=1)
        sos = signal.butter(3,[90.,1500.],btype="bandpass",fs=SR,output="sos")
        env = np.abs(signal.sosfilt(sos,z))
        spec = np.abs(np.fft.rfft((env-env.mean())*np.hanning(len(env)),n=2**18))
        freq = np.fft.rfftfreq(2**18,d=1./SR)
        band = (freq>15.) & (freq<23.)
        peak = float(freq[band][np.argmax(spec[band])])
        ratio = db(np.max(spec[band])/np.median(spec[(freq>10.)&(freq<33.)]))
        assert 17.5<peak<19.2 and ratio>8., (a, peak, ratio)
        rotor.append(dict(first_frame=a, blade_passage_hz=round(peak,3),
                          modulation_prominence_db=ratio))
    return dict(static_caliper_right_minus_left_db=static, brake_right_minus_left_db=mobile,
                tailpipe_58_to_218hz_rise_db=near, measured_rotors=rotor)


def codec(root):
    with TemporaryDirectory(prefix="aac-",dir=LAB) as d:
        dest = Path(d)/"test.m4a"
        raw = Path(d)/"decoded.wav"
        base = [FFMPEG, "-nostdin", "-v","error","-y","-threads","1","-filter_threads","1","-i"]
        subprocess.run(base+[str(root/"mix.wav"),"-c:a","aac","-b:a","320k","-threads","1",
                        "-ar","48000","-movie_timescale","48000","-movflags","+faststart",
                        "-t",f"{N/SR:.6f}",str(dest)],check=True)
        log = subprocess.run([FFPROBE,"-v","error","-select_streams","a:0","-show_entries",
                              "stream=duration_ts,start_pts,time_base","-of","json",str(dest)],
                              check=True,capture_output=True,text=True)
        stream = json.loads(log.stdout)["streams"][0]
        assert (stream["time_base"],stream["start_pts"],stream["duration_ts"])==("1/48000",0,N)
        subprocess.run(base+[str(dest),"-c:a","pcm_f32le","-ar","48000","-ac","2",str(raw)],check=True)
        extra = sf.info(raw).frames-N
        assert 0<=extra<1024
        loud = measure(dest)
        assert loud["tp"]<-.5 and abs(loud["i"]+14.6)<.4
        lags = []
        for sec in sorted([1.9,film.outtime(10.),64.,film.outtime(51.),film.outtime(55.),
                           N/SR-1.7]+[(i-1)/FPS for i in (224,326,968,1348,2240,2363,2530)]):
            ref = segment(root,"mix",round(sec*SR),round(sec*SR)+SR).mean(axis=1)
            dec = segment(raw.parent,"decoded",round(sec*SR)-2048,round(sec*SR)+SR+2048).mean(axis=1)
            assert np.isfinite(dec).all()
            delta = int(np.argmax(signal.correlate(dec,ref,mode="valid",method="fft")))-2048
            assert delta==0, (sec,delta)
            lags.append(dict(sec=round(sec,6),lag_samples=delta))
        passes = []
        for frame,direction in ((968,-1),(2363,1)):
            t = (frame-1)/FPS
            b = balance(secs(raw.parent,"decoded",t-.072,t-.028))
            a = balance(secs(raw.parent,"decoded",t+.028,t+.072))
            assert direction*b<-.45 and direction*a>.45
            passes.append(dict(frame=frame,right_minus_left_db_50ms_before_after=[b,a]))
        print("AAC track",N,"samples. All",len(lags),"lags zero.",flush=True)
        return dict(movie_timescale=SR, track_duration_samples=N, integrated_lufs=loud["i"],
                    true_peak_dbtp=loud["tp"], lra_lu=loud["lra"],
                    decoded_tail_padding_samples=extra, alignment=lags, trackside_passes=passes)


def verify(root, stage):
    assert FFMPEG and FFPROBE, "Install or expose ffmpeg and ffprobe in the media environment."
    if not __debug__:
        raise RuntimeError("Run without -O to enable assertions.")
    original = json.loads((BASE/"mix-report.json").read_text())
    report = root/"mix-report.json"
    if stage:
        cues = json.loads((root/"camera-sound.json").read_text())
    else:
        published = json.loads(report.read_text())
        cues = published["circuit_edition"]["shots"]
    result = {k:original[k] for k in ("score","stem_sum","fps","picture_frames","pcm_frames",
              "samples_per_picture_frame","bpm","bars","quarter_notes","score_duration_sec",
              "post_bar_66_release_ms","bar_62_to_lead_ms","picture_clock_sha256",
              "macro_shots","other_slow_motion_shots")}
    assert result["score"]=="破风"
    values, changed = stems(root, original)
    result.update(values)
    for k in ("music","mix"):
        result[k]["tempo_check"] = clock(root/(k+".wav"))
    result.update(events(root))
    result.update(cutlist(root,original))
    detail = camera_checks(root,cues)
    result["circuit_edition"] = dict(name="赛道特别版", shots=cues, checks=detail,
            frame_numbering="one-based inclusive in circuit_edition only",
            unchanged_outside_edits=True, source_mix_sha256=ORIGINAL,
            source_music_sha256=MUSIC, frame_clock_sha256=CLOCK,
            changed_pcm_frames=changed, score_byte_identical=True, direct_sound="synthesized")
    reduction = max(c["local_peak_control"]["peak_reduction_db"] for c in cues)
    result["mastering"] = dict(clock_sha256=result["picture_clock_sha256"],
             mix_sha256=result["mix"]["sha256"], integrated_target_lufs=-14.6,
             linear_gain=1., max_gain_reduction_db=reduction,
             continuous_chase=original["mastering"]["continuous_chase"],
             process="Stereo-linked local effects peak control. Printed score untouched.")
    result["aac_320k_check"] = codec(root)
    if stage:
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    else:
        for k in STEMS:
            assert result[k]["sha256"]==published[k]["sha256"]
            assert abs(result[k]["integrated_lufs"]-published[k]["integrated_lufs"])<.06
        for k in ("integer_null_test","trackside_passes","shots","circuit_edition"):
            assert result[k]==published[k], k
    print("Verified", report, flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    LAB.mkdir(parents=True,exist_ok=True)
    verify(LAB/"staging" if args.stage else ROOT/"build"/"audiofinal", args.stage)
