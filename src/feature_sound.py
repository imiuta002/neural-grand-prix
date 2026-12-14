"""NEURAL GRAND PRIX, feature post-production and stem print.

Run from Pole63 using nice -n 12 python -B src/feature_sound.py.
Full production is offline and CPU-only. No other project's soundtrack is
read. The previous cut's Python instrument library and local CC0 note bank
are reused without modifying its code or output.
"""
import argparse
import json
import os

# Limit automatic BLAS thread pools on the shared render host.
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import numpy as np
import soundfile as sf
from scipy import ndimage
from sound_dsp import (SR,FF,save,measure,peak_eq,follow,idx,rms,db,lin,ease,filt)
from feature_sound_timeline import (OUT,WORK,D,N,CLOCK_HASH,BAR,LEAD,STRIPE,CARD,
        LAMPS,CLOSE,curve,width,gain,cache_read,stats,patch,file_hash)
import feature_sound_fx as fx
import feature_sound_motion as motion
import feature_sound_score as score
import feature_sound_chase as chase

TARGET=-14.60
B24=1<<23
CHANNELS=('engine','foley','sfx','music','mix')


def music_bus():
    m=motion.layer(cache_read('score'))
    # Low bow and transient control are independent, so a 35 Hz sustain
    # does not take the attack off a drum head in the next measure.
    m=peak_eq(m,96.,-.716,.972).astype('float32')
    m=peak_eq(m,311.,-.81,1.012).astype('float32')
    m=peak_eq(m,1717.,.623,1.13).astype('float32')
    peak=follow(m,.252)
    dynamics=np.maximum(peak/.398,1.)**(-.25)
    # Keep the opening pulse and low bow audible beneath the starter.
    level=curve([(0.,1.229),(.581,1.264),(3.699,1.327),(4.613,1.211),
           (6.581,1.158),(8.219,1.234),(9.673,1.007),
           (11.687,.974),(13.58,.949),(17.452,.928),(sec(9),1.014),
           (19.766,.959),(24.124,.951),(30.171,.993),(35.36,.966),
           (39.213,.997),(40.37,.92),(41.317,1.),(48.927,.998),
           (56.592,.982),(57.261,1.033),(58.457,1.),(66.37,.989),
           (72.392,.974),(80.124,1.029),(86.218,1.014),(89.861,.959),
           (96.613,.967),(98.311,.913),(100.21,1.),(109.06,1.),
           (114.27,1.009),(116.31,.961),(118.917,.868),
           (LEAD+.004,1.065),(120.13,1.018),(122.79,1.026),
           (STRIPE-.05,.932),(STRIPE+.018,1.007),(124.937,.991),
           (126.568,.951),(126.881,1.),(D-.569,.93),(D-.041,.742),(D-.003,0.)])
    return gain(m,dynamics*level)


def sec(bar):
    return bar*BAR


def split_band_control(m,engine,foley):
    """Engine activity only pulls a shallow notch on the score's midrange.
    There is never a duck on the quarter-note clock at a portrait boundary."""
    engine_band=filt(engine,[351.,1647.]).astype('float32')
    active=ease(.066,.38,follow(engine_band,.141))
    carved=peak_eq(m,659.,-2.81,1.).astype('float32')
    m+=(carved-m)*active[:,None]
    # A distinct slot for the five grid lamps. This is band-selective;
    # upright bass, the percussion clock and the harmony keep moving.
    carve=np.ones(N,np.float32)
    for t in LAMPS:
        patch(carve,t-.006,t+.109,.096,.082,.112)
    m+=(peak_eq(m,1047.,-3.6,2.1).astype('float32')-m)*(1.-carve)[:,None]
    # The main exhaust should leave the low strings their own register.
    engine=peak_eq(engine,249.,-1.14,1.2).astype('float32')
    engine=peak_eq(engine,451.,-.918,.887).astype('float32')
    foley=peak_eq(foley,2730.,-.687,1.31).astype('float32')
    score_width=np.ones(N,np.float32)
    for k,part in CLOSE.items():
        patch(score_width,part.a,part.b,.951,.427,.41)
    width(m,score_width)
    engine_level=curve([(0,1.029),(2.472,1.01),(5.908,1.046),(8.738,1.126),
         (13.38,1.07),(16.191,1.),(17.463,.981),(17.611,1.091),(20.243,1.064),
         (24.217,1.115),(29.385,1.142),(37.66,1.103),(39.116,1.068),
         (40.262,1.049),(42.273,1.137),(49.261,1.062),(52.616,1.121),
         (58.414,1.094),(62.247,1.108),(66.971,1.121),(71.029,1.063),
         (73.293,1.108),(79.073,1.105),(86.416,1.097),(89.842,1.124),
         (95.929,1.117),(98.27,1.03),(100.091,1.139),
         (105.4,1.064),(109.379,1.066),(114.837,1.124),
         (117.715,1.036),(118.823,.891),(LEAD,1.091),
         (120.481,1.137),(123.141,1.076),(STRIPE,.943),(126.71,1.036)])
    fx_level=curve([(0,.978),(.657,1.018),(3.717,.961),
         (6.159,1.165),(8.051,1.023),(9.359,1.267),(11.491,1.166),
         (13.69,1.103),(16.921,1.118),(17.1,.982),(17.586,1.083),
         (22.182,1.121),(26.593,1.157),(32.449,1.139),
         (39.213,1.078),(40.33,1.019),(42.534,1.186),
         (48.291,1.093),(52.49,1.154),(60.371,1.106),(69.692,1.111),
         (72.739,1.037),(79.481,1.186),(83.591,1.132),(86.221,1.173),
         (88.903,1.118),(97.029,1.016),(100.083,1.155),
         (108.624,1.112),(115.856,1.098),(118.732,.942),
         (LEAD+.032,1.146),(121.294,1.116),(123.771,1.148),
         (124.421,1.211),(126.481,1.18),(CARD+.167,1.015),(D,.947)])
    gain(engine,engine_level)
    gain(foley,fx_level)
    return m,engine,foley


def prepare():
    m=music_bus()
    motors=cache_read('motor')
    fx_layer=cache_read('fx')
    m,e,f=split_band_control(m,motors,fx_layer)
    # Stereo-linked pressure curve, followed by a little harmonic softening
    # on rare peaks. Both are applied to the whole tree by the same factor.
    x=m+e+f
    g=np.maximum(follow(x,.296)/.479,1.)**(-.331)
    g*=curve([(0.,0.),(.007,1.),(D-.223,1.),(D-.002,0.)])
    z=x*g[:,None]
    sat=(1.+(z/2.38)**4)**(-.25)
    for component in (m,e,f):
        component*=g[:,None]*sat
    stats('music pre-master',m)
    stats('engine pre-master',e)
    stats('foley pre-master',f)
    return m,e,f


def control(m,e,f):
    # Guard the mix and all four export stems, with one shared fader.
    # No independent peak rounding is permitted at intermediate sums.
    full=m+e+f
    peak=np.max(abs(full),axis=1)
    for source in (m,e,f,e+f):
        peak=np.maximum(peak,np.max(np.abs(source),axis=1)*.932)
    ahead=ndimage.maximum_filter1d(peak,idx(.038))
    out=WORK/'measure.wav'
    base=float(lin(-17.612)/rms(full))
    record=[]
    for attempt in range(5):
        limiter=np.minimum(1.,.761/(np.maximum(1e-7,ahead)*base))
        limiter=ndimage.uniform_filter1d(limiter,idx(.030))
        final=base*limiter
        sample=full*final[:,None]
        save(out,sample)
        mtr=measure(out)
        record.append(mtr)
        print('Master',attempt+1,'gain',round(base,6),mtr,flush=True)
        if abs(mtr['i']-TARGET)<.071:
            break
        base*=float(lin(TARGET-mtr['i']))
    else:
        raise RuntimeError('Failed to reach integrated target')
    assert mtr['tp'] < -1.5
    info={'integrated_target_lufs':TARGET,'linear_gain':round(base,8),
          'loudness_passes':record,'max_gain_reduction_db':round(float(-db(limiter.min())),4),
          'over_1db_percent':round(float(np.mean(limiter<lin(-1))*100),4),
          'over_3db_percent':round(float(np.mean(limiter<lin(-3))*100),4)}
    print('Shared limiter',info,flush=True)
    return final,info


def write24(path,x):
    assert x.shape==(N,2) and x.dtype==np.int32
    assert abs(x).max()<B24
    q=path.with_name(path.stem+'.writing.wav')
    # Integer storage keeps both stem identities exact at 24 bits.
    sf.write(q,x<<8,SR,subtype='PCM_24')
    q.replace(path)


def print_master(root=OUT):
    root.mkdir(exist_ok=True,parents=True)
    m,e,f=prepare()
    v,report=control(m,e,f)
    def quantize(x):
        return np.rint((x*v[:,None])*B24).astype('int32')
    music=quantize(m)
    engine=quantize(e)
    foley=quantize(f)
    del m,e,f
    # Preserve the approved linked music master to the exact 24-bit sample.
    # The continuous acceleration occupies 196 frames before the final straight.
    report['continuous_chase']=chase.apply(music,engine,foley)
    print('Continuous pass',report['continuous_chase'],flush=True)
    sfx=engine+foley
    mix=music+sfx
    for k,x in zip(CHANNELS,(engine,foley,sfx,music,mix)):
        write24(root/(k+'.wav'),x)
        print('Printed',k,round(float(db(rms(x.astype('float64')/B24))),3),
              'dBFS RMS',round(float(db(abs(x).max()/B24)),3),'dBFS peak',flush=True)
    (WORK/'master.json').write_text(json.dumps(dict(clock_sha256=CLOCK_HASH,
        mix_sha256=file_hash(root/'mix.wav'),**report),indent=2))
    return report


def run():
    p=argparse.ArgumentParser(description=__doc__)
    choice=p.add_mutually_exclusive_group()
    choice.add_argument('--mix',action='store_true',help='Reprint from the cached score and effects')
    choice.add_argument('--verify',action='store_true',help='Test existing WAV files, AAC and alignment')
    choice.add_argument('--score',action='store_true',help='Rebuild only the musical instrument caches')
    choice.add_argument('--effects',action='store_true',help='Rebuild only the diegetic sound caches')
    p.add_argument('--draft',action='store_true',help='Write test masters under cache/draft')
    args=p.parse_args()
    root=WORK/'draft' if args.draft else OUT
    if args.effects:
        fx.render()
        return
    if args.score:
        score.render()
        motion.perform()
        return
    if not FF:
        raise RuntimeError('Set FFMPEG or supply FFmpeg on PATH.')
    if not args.verify:
        if not args.mix:
            fx.render()
            score.render()
            motion.perform()
        print_master(root)
    import feature_sound_check as qc
    qc.verify(root)


if __name__=='__main__':
    run()
