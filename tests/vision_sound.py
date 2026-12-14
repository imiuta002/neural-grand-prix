"""Independent, audio-only checks of the 4K director's-cut soundtrack.

Run from the Pole63R2 project with python -B tests/vision_sound.py.
No player, render device, project video or scene files are required.
"""
from __future__ import annotations

import argparse
import hashlib
import json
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
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import film
import race
import vision

BASE = ROOT/"build"/"audiofinal"
OUT = ROOT/"build"/"vision-audio"
FF = os.getenv("FFMPEG",shutil.which("ffmpeg"))
PROBE = os.getenv("FFPROBE",shutil.which("ffprobe"))
SR, SPF, N, START, PCM = 48000,2000,1052000,5130000,8388608
FIRST, LAST = 2566,3091
FADE = 960
STEMS = ("engine","foley","sfx","music","mix")
CUES = ((2752,2786,2),(2787,2809,4),(2834,2892,4),
        (2893,2927,3),(2928,2950,2),(2951,2977,3))
SOURCE_HASH = "b2343c205980c0fa686ff932080eb63ba85399b971cb12c3300ff065cfbd58d8"
SCORE_HASH = "3a5feba6f10c16d22e0ec6658ac91c73d49326dae9457a450df0d9a983d1c758"
PASSES = ((2858.,-1),(2923.45,1),(2972.27,-1))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def level(y):
    return round(float(10.*np.log10(max(np.mean(y*y),1.e-20))),3)


def balance(y):
    return round(level(y[:,1])-level(y[:,0]),3)


def index(n):
    return round((n-FIRST)*SPF)


def read(root,k,start=0):
    a,rate = sf.read(root/(k+".wav"),start=start,frames=N,dtype="int32")
    assert rate==SR and a.shape==(N,2)
    return a>>8


def loudness(path,segment=False):
    cmd = [FF,"-nostdin","-hide_banner","-nostats","-threads","1","-filter_threads","1"]
    if segment:
        cmd += ["-ss",str(START/SR)]
    chain = "afade=t=in:ss=0:ns=960," if segment else ""
    chain += "loudnorm=I=-14.6:TP=-1.7:LRA=11:print_format=json"
    cmd += ["-i",str(path),"-af",chain,"-f","null","-"]
    log = subprocess.run(cmd,check=True,capture_output=True,text=True).stderr
    values = json.loads(log[log.rfind("{"):log.rfind("}")+1])
    return dict(integrated_lufs=float(values["input_i"]),true_peak_dbtp=float(values["input_tp"]),
                lra_lu=float(values["input_lra"]))


def files(root):
    source = json.loads((BASE/"mix-report.json").read_text())
    assert source["mix"]["sha256"]==SOURCE_HASH and source["music"]["sha256"]==SCORE_HASH
    assert film.FPS==24 and film.BPM==123 and film.N==LAST
    assert N==SPF*(LAST-FIRST+1) and START==(FIRST-1)*SPF
    assert int(round(film.outtime(51)*SR))-START==index(2858)==584000
    assert int(round(film.outtime(55)*SR))-START==index(2972)==812000
    selected = np.array([vision.montage(n) for n in range(FIRST,LAST+1)])
    expected = np.ones(LAST-FIRST+1,dtype=int)
    allowed = np.zeros(N,dtype=bool)
    for a,b,c in CUES:
        expected[a-FIRST:b-FIRST+1] = c
        allowed[index(a):index(b+1)] = True
    assert np.array_equal(selected,expected)
    assert allowed.sum()==202*SPF
    metrics,pcm = {},{}
    for k in STEMS:
        path = root/(k+".wav")
        info = sf.info(path)
        assert (info.subtype,info.channels,info.format,info.frames,info.samplerate)==(
            "PCM_24",2,"WAV",N,SR)
        assert digest(BASE/(k+".wav"))==source[k]["sha256"]
        old,new = read(BASE,k,START),read(root,k)
        delta = np.any(old!=new,axis=1)
        assert not delta[FADE:][~allowed[FADE:]].any(),k
        if k=="music":
            assert not delta[FADE:].any()
        if k in ("music","mix","engine"):
            ramp = np.rint(old[:FADE]*(np.arange(FADE)[:,None]/FADE))
            assert np.array_equal(new[:FADE],ramp)
        if k=="mix":
            for a,b,_ in CUES:
                sl = slice(index(a),index(b+1))
                assert delta[sl].mean()>.97
                assert not delta[sl.start] and not delta[sl.stop-1]
        assert abs(new).max()<PCM and not np.any(new[[0,-1]])
        x = new/PCM
        corr = float(np.corrcoef(x.T)[0,1])
        fold = level(x.mean(axis=1))-level(x)
        peak = float(20.*np.log10(np.abs(x).max()))
        assert corr>.25 and fold>-2.5
        metrics[k] = dict(path=path.name,frames=N,sample_rate=SR,channels=2,bits=24,
                sha256=digest(path),source_sha256=source[k]["sha256"],
                changed_frames_after_fade=int(delta[FADE:].sum()),
                peak_sample_dbfs=round(peak,3),mono_fold_delta_db=round(fold,3),
                stereo_correlation=round(corr,5))
        pcm[k] = new
    fx = int(np.max(abs(pcm["engine"]+pcm["foley"]-pcm["sfx"])))
    mix = int(np.max(abs(pcm["sfx"]+pcm["music"]-pcm["mix"])))
    assert fx==mix==0
    metrics["integer_null_test"] = dict(engine_plus_foley_minus_sfx_lsb=fx,
                                         sfx_plus_music_minus_mix_lsb=mix)
    # Every original quarter-note in the excerpt has exactly its source
    # samples, including all the alternate camera angles.
    beats = np.rint(SR*np.arange(264)*60./123.).astype(int)-START
    beats = beats[(beats>=0)&(beats<N)]
    assert len(beats)==44
    metrics["music"].update(bpm=123,whole_quarter_note_onsets=len(beats),
            unchanged_from_sample=960,last_beat_sample=int(beats[-1]))
    mx = pcm["mix"]/PCM
    boundaries = sorted({i for a,b,_ in CUES for i in (index(a),index(b+1))})
    step = max(float(abs(mx[i]-mx[i-1]).max()) for i in boundaries)
    assert step<.18 and abs(balance(mx))<1.
    metrics["mix"].update(max_cut_step=round(step,6))
    print("24-bit stereo. Exact music, source locks, 44 beats, zero stem residual.",flush=True)
    return metrics,pcm


def panning(x):
    rows = []
    for n,sign in PASSES:
        center = index(n)
        row = dict(frame=n,direction="L to R" if sign>0 else "R to L")
        for ms in (50,110):
            positions = [center+u*ms*48 for u in (-1,1)]
            pair = [balance(x[i-1056:i+1056]) for i in positions]
            assert sign*pair[0]<-.125 and sign*pair[1]>.125, (n,ms,pair)
            row[f"right_minus_left_db_{ms}ms_before_after"] = pair
        rows.append(row)
    return rows


def pictures(root,pcm,cues):
    mx = pcm["mix"]/PCM
    fx = pcm["sfx"]/PCM
    checks = dict(mix_panning=panning(mx),sfx_panning=panning(fx))
    print("Mix R-L at ±50 ms",
          [(r["frame"],r["right_minus_left_db_50ms_before_after"]) for r in checks["mix_panning"]])
    impacts = {}
    for n,key,minrise in ((2858,"level",5.7),(2972,"finish",3.5)):
        i = index(n)
        rise = level(mx[i:i+3792])-level(mx[i-6384:i-1584])
        assert rise>minrise, (key,rise)
        impacts[key] = dict(frame=n,seconds=round(i/SR,6),sample=i,rise_db=round(rise,3))
    rotor = []
    for (first,last,feed),cue in zip(CUES,cues,strict=True):
        assert (first,last,feed)==(cue["first_frame"],cue["last_frame"],cue["feed"])
        a,b = index(first),index(last+1)
        assert (a,b)==(cue["start_sample"],cue["end_sample_exclusive"])
        assert abs(level(mx[a:b])-cue["mix_rms_db"])<.002
        assert abs(cue["mix_rms_db"]-cue["original_mix_rms_db"])<.6
        assert cue["local_peak_control"]["residual_rms_db"]<-45.
        if feed==3:
            eye = np.array(cue["camera_xyz"])
            # Independent frame-by-frame distance check of the two front
            # cars. The orange tail continues after the cut to the portrait.
            grid = np.arange(first-1,last+4)
            arrivals = []
            for row,i in zip(cue["cars"],(12,0),strict=True):
                xyz = np.array([race.position(i,film.FRAMES[n-1].t) for n in grid])
                distance = np.linalg.norm(xyz+[0.,0.,.46]-eye,axis=1)
                k = int(np.argmin(distance))
                assert abs(grid[k]-row["nearest_frame"])<.52
                assert abs(distance[k]-row["radius_m"])<.125
                arrivals.append(row["nearest_frame"])
            assert arrivals[1]-arrivals[0]>3.
            assert abs(arrivals[0]-(2923.45 if first==2893 else 2972.27))<.04
            lo,hi = cue["cars"][0]["doppler_ratio_112ms"]
            assert lo>1. and hi<1.
        if feed==2:
            # The three-bladed rotor has a low modulation rate even when
            # the listener cannot reproduce sub-bass.
            x = (pcm["foley"][a+2500:b-2500]/PCM).mean(axis=1)
            sos = signal.butter(3,[83.,1140.],btype="bandpass",fs=SR,output="sos")
            env = abs(signal.sosfilt(sos,x))
            size = 262144
            power = np.abs(np.fft.rfft(np.hanning(len(x))*(env-env.mean()),n=size))
            freq = np.fft.rfftfreq(size,1./SR)
            region = (freq>15.)&(freq<23.)
            hz = float(freq[region][np.argmax(power[region])])
            assert 17.22<hz<19.32,(first,hz)
            rotor.append(dict(first_frame=first,blade_passage_hz=round(hz,3)))
    side = balance(pcm["foley"][index(2789):index(2808)]/PCM)
    assert side>1.
    checks.update(impacts=impacts,rotors=rotor,mirror_right_minus_left_db=side)
    return checks


def audio_codec(root,reference):
    # Audio-only AAC, no video decode or encode. Force sample-accurate edit
    # lists rather than the MP4 millisecond default.
    with TemporaryDirectory(dir=OUT,prefix="codec-") as d:
        path = Path(d)/"q.m4a"
        command = [FF,"-nostdin","-v","error","-y","-threads","1","-filter_threads","1","-i"]
        subprocess.run(command+[str(root/"mix.wav"),"-vn","-map","0:a:0","-c:a","aac",
            "-b:a","320k","-ar","48000","-movie_timescale","48000","-t",f"{N/SR:.6f}",str(path)],
            check=True)
        log = subprocess.run([PROBE,"-v","error","-select_streams","a:0","-of","json",
                "-show_entries","stream=time_base,start_pts,duration_ts",str(path)],
                check=True,capture_output=True,text=True)
        a = json.loads(log.stdout)["streams"][0]
        assert (a["time_base"],a["start_pts"],a["duration_ts"])==("1/48000",0,N)
        raw = subprocess.check_output(command+[str(path),"-vn","-c:a","pcm_f32le","-f","f32le","-"])
        z = np.frombuffer(raw,dtype="<f4").reshape(-1,2)
        assert np.isfinite(z).all() and 0<=len(z)-N<1024
        tests = {2400,49000,193000,365000,520000,586000,805000,981000}
        tests.update(index(n) for n in (2752,2787,2810,2834,2858,2893,2923,2928,2951,2972,2978))
        offsets = []
        for i in sorted(tests):
            x = reference[i:i+26214].mean(axis=1)
            y = z[i:i+26214].mean(axis=1).astype("float64")
            cross = signal.correlate(x,y,method="fft")
            lag = int(np.argmax(cross)-len(y)+1)
            corr = float(np.max(cross)/(np.linalg.norm(x)*np.linalg.norm(y)))
            assert lag==0 and corr>.98,(i,lag,corr)
            offsets.append(dict(sample=i,lag_samples=lag,correlation=round(corr,6)))
        result = loudness(path)
        assert result["true_peak_dbtp"]<-.9
        result.update(alignment=offsets,track_duration_samples=N,movie_timescale=SR,
                      decoded_tail_padding_samples=len(z)-N,mix_panning=panning(z[:N]))
        return result


def verify(root,stage):
    if not __debug__:
        raise RuntimeError("The verification must run without -O.")
    if not FF or not PROBE:
        raise RuntimeError("The media interpreter needs FFmpeg and FFprobe.")
    if stage:
        rows = json.loads((root/"positions.json").read_text())
    else:
        published = json.loads((root/"mix-report.json").read_text())
        rows = published["shots"]
    files_checked,pcm = files(root)
    checked = pictures(root,pcm,rows)
    source_level = loudness(BASE/"mix.wav",segment=True)
    released = loudness(root/"mix.wav")
    assert abs(released["integrated_lufs"]-source_level["integrated_lufs"])<.18
    assert released["true_peak_dbtp"]<-1.6
    files_checked["mix"].update(released)
    aac = audio_codec(root,pcm["mix"]/PCM)
    assert abs(aac["integrated_lufs"]-released["integrated_lufs"])<.23
    title = "AI大奖赛 · 导播剪辑"
    result = dict(title=title,score="破风",fps=24,first_frame=FIRST,last_frame=LAST,
                  picture_frames=LAST-FIRST+1,pcm_frames=N,sample_rate=SR,channels=2,bits=24,
                  samples_per_picture_frame=SPF,duration=N/SR,source_offset=START,
                  frame_numbering="Absolute one-based frames, both endpoints inclusive",
                  fade_in_samples=FADE,fade_out_samples=0,alternate_camera_frames=202,
                  unchanged_except_opening_fade_and_selected_cameras=True,
                  stem_sum="engine + foley = sfx, sfx + music = mix",
                  shots=rows,checks=checked,original_excerpt=source_level,
                  aac_320k_check=aac,**files_checked)
    if stage:
        (root/"mix-report.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    else:
        for k in STEMS:
            assert result[k]["sha256"]==published[k]["sha256"]
        for k in ("checks","integer_null_test","shots","source_offset","pcm_frames"):
            assert result[k]==published[k],k
    print("WAV",released,flush=True)
    print("AAC",aac["integrated_lufs"],"LUFS",aac["true_peak_dbtp"],
          "dBTP,",len(aac["alignment"]),"zero-lag comparisons",flush=True)
    print("Verified",root,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage",action="store_true")
    args = parser.parse_args()
    verify(OUT/"staging" if args.stage else OUT,args.stage)
