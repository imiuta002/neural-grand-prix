"""Self-contained sound storyboard and the 48-shot integration test."""
import argparse,base64,json,os,subprocess as sp,shutil,sys
from pathlib import Path
from film import *
from feature_program import build,shotlist
from finish import FF,FP,BUILD,OUT,SOUND,ORIGINAL,check,metadata
PICKS=[31,78,119,165,206,253,304,362,404,455,536,592,656,717,780,837,896,954,1047,1138,1245,1330,1385,1448,1518,1553,1628,1694,1784,1859,1940,2046,2174,2231,2267,2309,2325,2444,2522,2590,2662,2728,2770,2858,2927,2972,3013,3081]
assert len(PICKS)==len(CUTS)==48
for i,((start,title),j) in enumerate(zip(CUTS,PICKS)):
    assert start<j<=(CUTS[i+1][0] if i<47 else N)
    assert (FRAMES[j-1].portrait is None)==('1/36' not in title)
def write_story(takes):
    def tc(frame):
        start=frame-1
        return f'{start//(60*FPS):02d}:{start//FPS%60:02d}:{start%FPS:02d}'
    doc = ['# AI 大奖赛 · 赛道特别版　48 镜剪辑表','',
      '每秒 24 帧。时间码按分、秒、帧显示。帧号从 1 开始，首尾都计入。','',
      '| 镜号 | 入点 | 起止帧 | 景别与内容 | 代表帧 |',
      '| ---: | --- | ---: | --- | ---: |']
    for k,t in enumerate(takes):
        assert t['first']==CUTS[k][0]+1 and t['pick']==PICKS[k]
        doc.append('| {shot:02d} | {tc} | {first}–{last} | {name} | {pick} |'.format(tc=tc(t['first']),**t))
    doc+=['','片尾结束于 '+tc(N+1)+'。13 次介绍沿用同一套[慢动作时间曲线](../src/film.py)和[绕车机位](../src/portraits.py)，每帧位置见[摄影记录](../build/profile-poses.json)。',
      '', '06、08 和 35 镜关注机械细节。18 和 37 镜从两座看台追拍，23 和 40 镜由低空机位接力。第 42 至 44 镜保持双车同框，第 2858 帧齐平，下一帧 63 号领先。[最后一次超车的逐帧检查](../build/photo-finish.json)记录两车前翼的投影。','',
      '另有 [8 段自动导播剪辑](../src/vision.py)，覆盖第 2710 至 2983 帧。22 秒导播附片于第 2978 帧切回 63 号的跟拍。']
    (BUILD.parent/'broadcastfinal/STORYBOARD.md').write_text('\n'.join(doc)+'\n')
def shoot():
    assert all((ORIGINAL/frame_name(k)).exists() for k in PICKS)
    g=BUILD/'feature-proof';g.mkdir(exist_ok=True)
    out=[]
    for k,((a,title),f,ch) in enumerate(zip(CUTS,PICKS,shotlist())):
        stop=CUTS[k+1][0] if k+1<len(CUTS) else N
        out.append(dict(shot=k+1,first=a+1,last=stop,name=ch,pick=f,source=title))
    write_story(out)
    (g/'takes.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
    sp.run(['node','src/feature_plates.mjs','--proof'],check=True,env={**os.environ,'STILLS':'1','TEST':'stills48','RUSHES':'feature','FRAMES':','.join(map(str,PICKS))})
    proof_links()
def proof_links():
    for i,f in enumerate(PICKS,1):
        for d,src in [('negatives',ORIGINAL),('graphics',BUILD/'stills48')]:
            dst=BUILD/'feature-proof'/d/frame_name(i)
            dst.parent.mkdir(exist_ok=True,parents=True)
            path=src/frame_name(f)
            if d=='graphics' and not FRAMES[f-1].normal:path=BUILD/'stills48'/('key_'+frame_name(f))
            if dst.is_symlink():dst.unlink()
            dst.symlink_to(path);assert dst.is_file(),path
def video(out=OUT):
    out.mkdir(exist_ok=True,parents=True)
    folder=BUILD/'premiere';build(folder)
    fn=folder/'AI大奖赛·高清.mp4'
    listing="ffconcat version 1.0\n"
    for i,(k,_) in enumerate(CUTS):
        b=CUTS[i+1][0] if i<47 else N
        listing+=f"file '../stills48/{PICKS[i]:04d}.jpg'\noption framerate 24\nduration {(b-k)/24.:.9f}\n"
    listing+=f"file '../stills48/{PICKS[-1]:04d}.jpg'\noption framerate 24\n"
    (folder/'takes.ffconcat').write_text(listing)
    sp.run([FF,'-y','-nostdin','-v','error','-f','concat','-safe','0','-i',str(folder/'takes.ffconcat'),'-i',str(SOUND),'-f','ffmetadata','-i',metadata(folder,'board',False),'-map','0:v','-map','1:a','-map_metadata','2','-map_chapters','2','-vf',f'scale=1280:576:out_color_matrix=bt709:flags=lanczos,fps=24,format=yuv420p,fade=t=out:st={DURATION-.22:.6f}:d=.18'.replace('d=.18','d=0.18'),'-c:v','libx264','-preset','veryfast','-crf','18','-threads','5','-g','48','-c:a','aac','-b:a','224k','-t',str(DURATION),'-movflags','faststart','-movie_timescale','48000',str(fn)],check=True)
    data=json.loads(sp.check_output([FP,'-v','error','-show_streams','-of','json',str(fn)]))
    assert int(data['streams'][0]['nb_frames'])==N
    s=(folder/'分站回看.html').read_text()
    assert s.count('<video id="film"')==1
    s=s.replace('<video id="film"', '<video id="film" data-storyboard', 1)
    s=s.replace('63 号分站回看','有声分镜 · 48 个静帧').replace('AI大奖赛·4K.mp4','48镜预览.jpg').replace('打开 4K 正片','打开 48 镜预览').replace('class="screen">4K','class="screen">48').replace('打开正片','镜总览')
    s=s.replace('播放正片','播放分镜').replace('AI 大奖赛正片','AI 大奖赛有声分镜').replace('正片与赛道回放','有声分镜与赛道轨迹')
    s=s.replace('<div class="viewer">','<p class="bynote">有声分镜　/　每个镜头选一张静帧，按正片时长播放。配乐和赛车声完整保留。</p><div class="viewer">')
    s=s.replace('</style>','.bynote{color:var(--mid);font-size:13px;margin:-4px 0 14px;line-height:1.6}@media(max-width:600px){.bynote{font-size:12px}}</style>')
    s=s.replace('请把《AI大奖赛·高清.mp4》与本页放在同一文件夹后重新打开。','请使用支持 H.264 的浏览器查看有声分镜。')
    from embedded_media import embed
    s=embed(s,fn,'AI大奖赛·高清.mp4')
    assert '·高清.mp4' not in s and 'AI大奖赛·4K' not in s
    target=out/'有声分镜.html'
    tmp=out/'.有声分镜.part.html';tmp.write_text(s);tmp.replace(target)
    shutil.copy2(folder/'能力数据.csv',out/'能力数据.csv')
    print(target,len(s))
if __name__=='__main__':
    if '--shoot' in sys.argv:shoot()
    elif '--links' in sys.argv:proof_links()
    else:
        parser=argparse.ArgumentParser()
        parser.add_argument('--out',type=Path,default=OUT)
        video(parser.parse_args().out)
