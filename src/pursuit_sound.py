"""Low-altitude pursuit • original continuous 48-second soundtrack.

Run with nice -n 16 python -B src/pursuit_sound.py. Rebuilds only files in
build/pursuit-audio. The uncut camera uses a 24 Hz trajectory interpolated
for a 60 fps release. Every audio time is measured in 48 kHz samples.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np
from scipy import ndimage,signal
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import pursuit_sound_music as score
import pursuit_sound_motor as motor
import pursuit_sound_field as spatial
from r2_audio import SR,at_level,level,gate,digest,smooth

OUT = ROOT/"build"/"pursuit-audio"
WORK = OUT/"work"
STEMS = ("engine","foley","sfx","music","mix")
PEAK,PCM,N,TARGET = .756,2**23,2304000,-14.6
FF = os.getenv("FFMPEG",shutil.which("ffmpeg"))


def measure(path):
    args = [FF,"-nostdin","-nostats","-hide_banner","-threads","1","-filter_threads","1",
            "-i",str(path),"-af","loudnorm=I=-14.6:TP=-1.7:LRA=11:print_format=json","-f","null","-"]
    text = subprocess.run(args,check=True,capture_output=True,text=True).stderr
    data = json.loads(text[text.rfind("{"):text.rfind("}")+1])
    return {k:float(data["input_"+k]) for k in ("i","tp","lra","thresh")}


def read(k):
    x,rate = sf.read(WORK/(k+".wav"),dtype="float32")
    assert len(x)==N and rate==SR and x.shape==(N,2)
    return x


def color(x,f,q,db):
    b,a = signal.iirpeak(f,q,fs=SR)
    x += (10.**(db/20.)-1.)*signal.lfilter(b.astype("float32"),a.astype("float32"),x,axis=0)


def buses():
    t = np.arange(N,dtype="float32")/SR
    music = read("score")
    engine = spatial.band32(read("field"),46,9081)
    foley = spatial.band32(read("action"),41,12960)
    color(engine,148.,1.05,1.74)
    color(engine,591.,1.81,-1.99)
    color(engine,1143.,1.32,-1.54)
    color(engine,3119.,1.14,-1.62)
    color(foley,3187.,1.04,-1.31)
    color(music,656.,1.02,-1.31)
    color(music,104.,.81,-.67)
    color(music,1934.,1.24,.587)
    # A modest reduction in mid-range density as the camera rises opens
    # the bowed counterline. The path and music clocks are both continuous.
    engine = at_level(engine,-21.94)
    foley = at_level(foley,-25.86)
    music = at_level(music,-19.76)
    exposure = gate(t,.021,.178)
    engine *= exposure[:,None]
    foley *= exposure[:,None]
    music *= gate(t,.016,.125)[:,None]
    return engine,foley,music


def linked(e,f,m,scale):
    # Protect the integer stem identities by governing the three source
    # buses with a single stereo-linked envelope. Never delay a beat.
    peak = np.zeros(N,dtype="float32")
    for array in (e,f,m,e+f,e+f+m):
        np.maximum(peak,np.maximum(abs(array[:,0]),abs(array[:,1])),out=peak)
    peak *= scale
    hold = ndimage.maximum_filter1d(peak,round(.017*SR)+1,mode="nearest")
    desired = np.minimum(1.,PEAK/np.maximum(hold,1.e-5))
    gain = ndimage.uniform_filter1d(desired,round(.014*SR)+1,mode="nearest")
    assert np.max(peak*gain)<PEAK+.001
    return gain


def master(folder):
    folder.mkdir(exist_ok=True,parents=True)
    e,f,m = buses()
    base = e+f+m
    scale = 1.
    passes = []
    measure_file = WORK/"measurement.wav"
    for _ in range(5):
        gain = linked(e,f,m,scale)
        sf.write(measure_file,base*(scale*gain[:,None]),SR,subtype="FLOAT")
        current = measure(measure_file)
        passes.append(current)
        print("Master pass",current,flush=True)
        error = TARGET-current["i"]
        if abs(error)<.03:
            break
        scale *= 10.**(error/20.)
    assert abs(current["i"]-TARGET)<.1 and current["tp"]<-1.6
    mult = scale*PCM*gain[:,None].astype("float64")
    def quant(x):
        return np.rint(x*mult).astype("int32")
    ei,fi,mu = map(quant,(e,f,m))
    fx = ei+fi
    mix = mu+fx
    for k,y in zip(STEMS,(ei,fi,fx,mu,mix),strict=True):
        assert np.max(abs(y))<PCM and not np.any(y[[0,-1]])
        sf.write(folder/(k+".wav"),y<<8,SR,subtype="PCM_24")
    met = dict(target_lufs=TARGET,linear_gain=round(scale,7),passes=passes,
               max_reduction_db=round(float(-20.*np.log10(gain.min())),4),
               over_1db_percent=round(float(np.mean(gain<10.**(-1./20.))*100),5))
    result = {k:json.loads((WORK/(k+".json")).read_text()) for k in ("score","motors","field")}
    assert result["field"]["path_sha256"]==digest(spatial.PATH)
    result["mastering"] = met
    (folder/"scene.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print("Printed",folder,"engine, foley, music, mix dB RMS",
          [level(x.astype("float32")/PCM) for x in (ei,fi,mu,mix)],flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--draft",action="store_true",help="Audition in build/pursuit-audio/draft")
    p.add_argument("--project",action="store_true",help="Reproject the existing score and engines onto a new path")
    p.add_argument("--mix-only",action="store_true",help="Reprint only from the current work buses")
    p.add_argument("--verify",action="store_true",help="Retest the existing master and AAC round trip")
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks.")
    check = [sys.executable,"-B",str(ROOT/"tests"/"pursuit_sound.py")]
    if args.verify:
        subprocess.run(check,cwd=ROOT,check=True)
        return
    if not args.mix_only:
        if not args.project:
            score.build(WORK)
            motor.build(WORK)
        spatial.build(WORK)
    destination = OUT/("draft" if args.draft else "staging")
    master(destination)
    if args.draft:
        return
    subprocess.run(check+["--stage"],check=True,cwd=ROOT)
    for name in (*[s+".wav" for s in STEMS],"mix-report.json"):
        os.replace(destination/name,OUT/name)
    print("Published",OUT/"mix.wav",flush=True)


if __name__=="__main__":
    main()
