"""Produce a portable, timebase-preserving H.264 distribution from the rendered master."""
from pathlib import Path
import subprocess as sp, sys, json, os, time, shutil, hashlib
from fractions import Fraction
root=Path(__file__).resolve().parents[1]
pub=root/'build/public-release'
dest=pub/'media'
dest.mkdir(parents=True,exist_ok=True)
(pub/'check').mkdir(parents=True,exist_ok=True)
source=Path(sys.argv[1]) if len(sys.argv)>1 else root/'build/showcase/AI大奖赛·互动完整版.app/Contents/Resources/赛道/资源'
rates={'4K':19750,'4K无字幕':19750,'48秒一镜到底4K60':33600,
       '新机位25秒·4K':19750,'22秒导播剪辑4K':19750,'高清':8750,'一镜到底·高清60':13400}
def metadata(name):
    return json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_streams','-show_chapters',name]))
def digest(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
        return h.hexdigest()
def run():
    report={}
    for i,(suffix,rate)in enumerate(rates.items(),1):
        f='AI大奖赛·'+suffix+'.mp4'
        src=source/f;dst=dest/f;temp=dest/(str(i)+'-partial.mp4')
        meta=metadata(src);v=meta['streams'][0];hz=round(Fraction(v['r_frame_rate']))
        assert hz in (24,60) and v['pix_fmt'] in ('yuv420p','yuv420p10le')
        print(i,f,hz,v['nb_frames'],flush=True)
        if not dst.exists() or src.stat().st_mtime>dst.stat().st_mtime:
            ff=['ffmpeg','-nostdin','-y','-v','error','-stats_period','10','-stats']
            if sys.platform=='darwin':ff+=['-hwaccel','videotoolbox']
            ff+=['-i',src,'-map','0:v:0','-map','0:a:0','-map_chapters','0','-map_metadata','-1','-vf','format=yuv420p',
                 '-c:v','libx264','-threads','15','-preset','medium','-pix_fmt','yuv420p','-profile:v','high',
                 '-b:v',str(rate)+'k','-maxrate',str(rate*2)+'k','-bufsize',str(rate*3)+'k',
                 '-g',str(hz*2),'-keyint_min',str(hz//2),'-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
                 '-fps_mode:v','passthrough','-tag:v','avc1','-passlogfile',dest/('encode-%02d'%i)]
            for phase in (1,2):
                log=pub/'check'/f'encode-{i}-{phase}.log'
                tail=['-an','-f','null',os.devnull] if phase==1 else ['-c:a','copy','-movflags','+faststart','-metadata','title=NEURAL GRAND PRIX',temp]
                ts=time.time()
                with log.open('wb')as fp:rc=sp.run(ff+['-pass',str(phase)]+tail,stderr=fp).returncode
                print(' pass',phase,round(time.time()-ts,1),'s status',rc,flush=True)
                if rc:
                    print(log.read_text(errors='replace')[-700:]);raise RuntimeError(i)
            temp.replace(dst)
        after=metadata(dst);w=after['streams'][0]
        for key in ['nb_frames','duration','width','height','r_frame_rate']:
            assert w[key]==v[key],(key,w[key],v[key])
        assert w['codec_name']=='h264' and w['pix_fmt']=='yuv420p'
        assert len(meta['chapters'])==len(after['chapters'])
        for a,b in zip(meta['chapters'],after['chapters']):
            assert abs(float(a['start_time'])-float(b['start_time']))<.002
            assert a['tags'].get('title')==b['tags'].get('title')
        assert after['streams'][1]['nb_frames']==meta['streams'][1]['nb_frames']
        report[f]=dict(w=w['width'],h=w['height'],frames=v['nb_frames'],hz=hz,size=dst.stat().st_size,sha256=digest(dst))
        print(' verified',report[f],flush=True)
        (pub/'check/encoding.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Portable video total',sum(x['size']for x in report.values()))
if __name__=='__main__':run()
