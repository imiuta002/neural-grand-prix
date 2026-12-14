"""Assemble and validate the trackside cut. Never touch the first edition.
Use --assets while the negative is rendering, --verify to check an unpacked
archive, or no arguments after the scene, codecs and browser tests pass."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import unquote
import base64,hashlib,json,os,re,sys,shutil,subprocess as sp,unicodedata,zipfile
from PIL import Image
from finish import OUT,BUILD,HERE,MOVIES,check,CHAPTERS
from film import CARS,CUTS,PORTRAITS,N
from vision import CUTS as EDIT
from garage_program import audit as check_garage,NAME as GARAGE
LABEL='AI大奖赛·赛道特别版'
STAGE=OUT/'制作工程'
PORTABLE=STAGE.resolve()==HERE.resolve()
DELIVERIES={'pursuit-hfr.blend':'穿越机·一镜到底.blend','entrance/picture-ready.blend':'AI大奖赛.blend','director/suite.blend':'决胜弯·四机位.blend',
   'exchange/05号·轮组分解.usdz':'05号·轮组分解.usdz','exchange/05号·轮组动画.glb':'05号·轮组动画.glb',
   'mechanics/wheel.blend':'05号·前轮拆解.blend','keyfinal/poster.png':'AI大奖赛·竖版海报.png',
   'keyfinal/hero.png':'63号·无字壁纸.png','cartest_team.png':'13车图鉴.png','clean26.jpg':'26镜预览.jpg'}
ARCHIVE=OUT.parent/(LABEL+'.zip')
FILMS={**{v:(1920 if k=='hd' else 3840,N) for k,v in MOVIES.items()},
 'AI大奖赛·22秒夺冠.mp4':(1920,526),'AI大奖赛·22秒导播剪辑4K.mp4':(3840,526),
 'AI大奖赛·熄灯发车.mp4':(1920,282),'AI大奖赛·前轮拆解4K.mp4':(3840,375),
 'AI大奖赛·新机位25秒.mp4':(1920,609),'AI大奖赛·新机位25秒·4K.mp4':(3840,609),
 'AI大奖赛·48秒一镜到底4K60.mp4':(3840,2880), 'AI大奖赛·决胜弯四机位.mp4':(3840,274)}
# Earlier drafts, machine-specific wrappers and unreferenced alternate workflows
# stay in the workshop. Keep every module needed to print this edition.
RETIRE=set('entry_publish.py deliver.py animatic.py board.py edition_plates.mjs edition_timing.py graphics.mjs keyart.py offline.py offline_conform.py offline_plates.mjs replace_mix.py remux_chapters.py feature_clip.py portrait-sheet.mjs program.mjs proof.py sheet.mjs'.split())
REQUIRED=['entrance/optics.json','entrance/verify.json','entrance/print.json','roadshow.blend','race_check.json','profile-poses.json','win-final.json','feature-plates.json','feature-proof/takes.json',
    'photo-finish.json','grid-motion.json','continuity.json','feature-scene-report.json','final-lap.json','final-lap-sightlines.json',
    'brake-lab/brake-report.json','terrace-lab/baked-check.json','director/suite-check.json','stills.json',
    'nose-replay/report.json','nose-replay/frames.json',
    'replay-air.json','replay-seat.json','replay-cam.json','mechanics/positions.json','mechanics/rig-check.json',
    'garage-data/report.json','garage-data/verification.json','garage-data/sweep.json',
    'garage/dolly-check.json','garage/inventory.json','garage/checks/report.json',
    'exchange/export-report.json','exchange/verification.json','orbit/geometry.bin','orbit/geometry.json','orbit/geometry-check.json',
    'director/cutter/cuts.json','director/cutter/browser.json','director/cutter-soft/browser.json',
    'director/cutter/matches.json','director/cutter/webkit.json','director/cutter/mac.json',
    'pursuit-body/report.json','pursuit-body/verification.json','pursuit-path.json','pursuit-hfr.json',
    'pursuit-visibility/pursuit-24fps-full.json','pursuit-visibility/pursuit-hfr-60fps-full.json','pursuit-visibility/coincidence.json',
    'pursuit-visibility/pursuit-hfr-60fps-full-frames.json','pursuit-visibility/pursuit-24fps-full-frames.json','pursuit-visibility/核验摘要.md',
    'mechanics/studio.wav','mechanics/studio-mix.json','mechanics/type/coverage.json']
LATE=['quality/mac-pages.json','orbit/proof/checks.json','orbit/inset/checks.json','mask-report.json','graphics-check.json','director/sync.json','director/screen-ui/checks.json',
    'mechanics/desk-check.json','mechanics/film-check.json','mechanics/desk-ui/checks.json','mechanics/inspect.mp4',
    'vision/timing.json','vision/master-check.json','vision-audio/mix.wav','editor-final/edit-check.json',
    'trailer/hd-check.json','trailer/4k-check.json','trailer/music-edit.json','trailer/track.wav',
    'pursuit-print/start.json','pursuit-print/combined.json','pursuit-print/probe-4k.json','pursuit-print/probe-hd.json',
    'pursuit-print/clock.json','pursuit-print/ui/page.json','pursuit-print/ui/frames.json',
    'pursuit-print/ui/match.json','pursuit-print/ui/match-frames.json','pursuit-print/ui/relink.json',
    'boardcheck/programme-test.json','playcheck/programme-test.json','playcheck/browser-frames.json','playcheck/stepper.json']
def nfc(s):return unicodedata.normalize('NFC',str(s))
def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def source_file(a,b):
    a,b=Path(a),Path(b)
    assert a.is_file() and not a.is_symlink(),a
    if a.resolve()==b.resolve():return
    b.parent.mkdir(exist_ok=True,parents=True)
    if b.exists() and not b.is_symlink() and a.stat().st_size==b.stat().st_size and digest(a)==digest(b):return
    temp=b.parent/('.'+b.name+'.pending')
    shutil.copy2(a,temp)
    if temp.suffix and b.suffix in ('.json','.txt','.md','.log','.html') and temp.stat().st_size<10_000_000:
        data=temp.read_text()
        safe=data.replace(str(HERE),'.').replace(str(OUT),'..').replace(str(Path.home()),'$HOME')
        if data!=safe:temp.write_text(safe)
    temp.replace(b)
def ignore(relative):
    return any(name.startswith('.')or name in ('__pycache__','node_modules','.venv')for name in relative.parts)
def prep(full):
    if PORTABLE:return
    assert OUT.name==LABEL or os.getenv('OUTDIR')
    OUT.mkdir(exist_ok=True,parents=True)
    for folder in ['src','tests','assets','broadcastfinal','broadcast','design']:
        for p in sorted((HERE/folder).rglob('*')):
            relative=p.relative_to(HERE)
            if not p.is_file() or ignore(relative) or p.name in ('AGENTS.md','CLAUDE.md') or p.suffix=='.sh' or p.name in RETIRE:continue
            if folder=='design' and p.name in ('concept-prompt.txt','观看说明.md'):continue
            if folder=='broadcast' and p.suffix=='.md':continue
            source_file(p,STAGE/relative)
    for item in ('README.md','requirements.txt','package.json','package-lock.json'):
        source_file(HERE/item,STAGE/item)
    source_file(HERE/'design/观看说明.md',OUT/'观看说明.md')
    for src,dst in DELIVERIES.items():source_file(BUILD/src,OUT/dst)
    for item in REQUIRED+(LATE if full else []):source_file(BUILD/item,STAGE/'build'/item)
    for name in ['engine.wav','foley.wav','mix.wav','music.wav','sfx.wav','mix-report.json']:
        for folder in ('vision-audio','pursuit-audio'):
            source_file(BUILD/folder/name,STAGE/'build'/folder/name)
    for folder in ['originalsound','audiofinal']:
        for name in ['mix.wav','music.wav','sfx.wav','foley.wav','engine.wav','mix-report.json','声音提示.srt']:
            src=BUILD/folder/name
            source_file(src,STAGE/'build'/folder/name)
    for spec,count in [('plan-cars/*.png',13),('cartest_grid/*.png',13),('player-art/*.webp',9),('stills48/*.jpg',48)]:
        files=sorted(BUILD.glob(spec))
        assert len(files)==count,(spec,len(files))
        for p in files:source_file(p,STAGE/p.relative_to(HERE))
    if full:
        for pattern in ('quality/*.json','quality/*-review.jpg','probe-*.json','vision-audio/*.json',
                        'pursuit-print/ui/duel.jpg','pursuit-print/ui/match-duel.jpg','pursuit-print/ui/match-2267.jpg','playcheck/program-1440.jpg','playcheck/stepper-390.jpg','director/screen-ui/auto.jpg','director/cutter/layout-1440.jpg',
                        'director/screen-ui/screen-1440.jpg','mechanics/desk-ui/*1440*.jpg','orbit/proof/open.jpg','orbit/inset/stop.jpg','garage/checks/initial.jpg','garage/checks/tub-04.jpg'):
            for p in BUILD.glob(pattern):source_file(p,STAGE/p.relative_to(HERE))
        masks=read('mask-report.json')
        assert masks['mattes']==len(masks['sha256'])==1249 and masks['pixel_mismatches']==0
        for name,sha in masks['sha256'].items():
            dst=STAGE/'build/feature-mattes'/name
            source_file(BUILD/'portable-mattes'/name,dst)
            assert digest(dst)==sha
    test_base()
    print('STAGED',STAGE,flush=True)

def read(name):return json.loads((STAGE/'build'/name).read_text())
def still(path,wh):
    with Image.open(path) as im:
        assert im.size==wh,(path,im.size)
        im.verify()
def test_base():
    scene=read('feature-scene-report.json')
    assert scene['location_checks']==N*13 and scene['shots_checked']==1249 and not scene['occluded'] and not scene['external']
    assert scene['markers']==len(CUTS)==48 and scene['last']==N==3091 and len(CHAPTERS)==27
    assert scene['dimensions']==[3840,1728] and scene['scale']==100 and scene['frame']==2590
    grid=read('grid-motion.json')
    assert len(grid['cars'])==13 and all(len(c['wheels'])==4 for c in grid['cars'])
    assert not grid['static_obstructions'] and grid['largest_yaw_step_degrees']<1.1
    assert grid['lamp_changes']==[[k,422] for k in [333,350,367,384,400]]
    assert len(grid['position_changes'])==12 and grid['position_changes'][-1]==2859
    assert grid['finish_frame']==2972 and abs(grid['winning_margin_m']-19.12)<.01
    assert read('continuity.json')['position_changes']==grid['position_changes']
    run=read('photo-finish.json')
    assert run['tip_change']==[2859] and not run['occluded'] and not run['title_conflicts'] and run['rays']==1960
    mounts=read('nose-replay/report.json')
    assert all(mounts[k]==v for k,v in read('replay-cam.json')['setup'].items())
    assert mounts['poses_checked']==822 and not mounts['own_car_obstructions'] and not mounts['static_track_obstructions']
    assert mounts['axle_alignment']==2858 and mounts['first_ahead']==2859
    assert abs(mounts['alignment_delta_px']['2858'])<.01 and mounts['axle_screen_step_min_px']>5.
    assert len(read('nose-replay/frames.json'))==274
    wheel=read('mechanics/rig-check.json')
    assert wheel['poses']==375 and wheel['different_group_tests']==14625 and not wheel['intersections']
    assert len(read('mechanics/positions.json'))==375 and not read('mechanics/type/coverage.json')['issues']
    geo=read('orbit/geometry-check.json')
    assert geo['sha256']==digest(STAGE/'build/orbit/geometry.bin') and geo['samples']==128
    assert [g['code'] for g in geo['groups']]==['wheel','lock','disc','caliper','carrier']
    exchange=read('exchange/export-report.json')
    assert digest(OUT/'05号·前轮拆解.blend')==exchange['source_sha256']
    assert len(exchange['files'])==2
    for file,rec in exchange['files'].items():
        assert digest(OUT/file)==rec['sha256']
    audit=read('exchange/verification.json')
    assert audit['triangles']==geo['triangles']==exchange['triangles']==73666
    assert audit['sourceMeshes']==geo['objects']==10 and audit['materialCount']==geo['materials']==24
    glb=audit['glb']
    assert glb['testedWorldTransforms']==1875 and glb['frames']==geo['poses']==375 and glb['maxWorldMatrixDelta']<1e-5
    usd=audit['usdz']
    assert usd['arkitStrict'] and usd['selfContained'] and usd['staticFrame']==153 and usd['maxWorldVertexErrorMeters']<1e-6
    sources=json.loads((STAGE/'assets/board-check.json').read_text())
    assert {v['car']:v['aa'] for v in sources['rows']}=={c['number']:c['aa_score'] for c in CARS if c['aa_score'] is not None}
    models=check_garage(OUT/GARAGE)
    assert models==read('garage/inventory.json')
    lab=read('garage-data/verification.json')
    fleet=read('garage-data/report.json')
    lens,checklens,printed=[read('entrance/'+k+'.json')for k in ('optics','verify','print')]
    assert lab['sha256']==fleet['sha256']==lens['source']==checklens['source']
    assert lens['sha256']==printed['master']==checklens['master']==digest(OUT/'AI大奖赛.blend')
    assert checklens['entries']==[p.first+1 for p in PORTRAITS]==[r['f'] for r in lens['entries']]
    assert checklens['maximum_px']<.12 and checklens['invariant']['poses']==3*N-23
    assert lens['centres']==checklens['invariant']['centres']==N and checklens['invariant']['objects']==scene['objects']
    assert len(printed['files'])==49
    assert len(checklens['returns'])==10 and checklens['returns']==[r['f']for r in lens['returns']]
    for r in lens['returns']:
        assert r['after']['asymmetry']<.65 and r['before']['asymmetry']>19
        name=f"feature/{r['f']:04d}.png"
        assert len(printed['files'][name])==64
        if not PORTABLE:assert digest(BUILD/name)==printed['files'][name]
    for r in lens['entries']:
        assert r['before']['asymmetry']>60 and r['after']['asymmetry']<.12
        for prefix in ('feature/','feature-mattes/plate_','graphicsfinal/'):
            name=prefix+f"{r['f']:04d}.png"
            assert len(printed['files'][name])==64
            if not PORTABLE:assert digest(BUILD/name)==printed['files'][name]
    assert not lab['preview'] and set(lab['cars'])==set(models['cars'])==set(fleet['cars'])
    for number,m in models['cars'].items():
        r=lab['cars'][number]
        assert r['positionBitsExact'] and r['sha256']==m['mesh']==fleet['cars'][number]['sha256']
        assert m['samples']==r['samples']==96 and r['triangles']==m['triangles']
    size=lab['totals']
    assert size['sourceMeshes']==209 and size['actorCount']==169 and size['triangles']==2096294
    assert size['bodyCloseups']==2 and size['aoMaxByteDelta']==0 and size['maxPositionDeltaMeters']<1.e-6
    sweep=read('garage-data/sweep.json')['summary']
    assert sweep['paths']==416 and not sweep['cameraWheelIntersections'] and not sweep['wheelObstructions']
    assert sweep['detachedPoses']==143 and not sweep['detachedRigidCollisions'] and sweep['minRollSideGapMeters']>.31
    paths=read('garage/dolly-check.json')
    assert paths['transitions']==9828 and paths['positions']==422604 and not paths['intersections']
    assert len(paths['cars'])==13 and all(c['near']>0 and c['floor']>0 and not c['bad'] for c in paths['cars'].values())
    showroom=read('garage/checks/report.json')
    assert len(showroom['cars'])==13 and len(showroom['layouts'])==22 and not (showroom['errors'] or showroom['glitches'])
    assert all(models['cars'][row['id']]['triangles']==row['triangles'] for row in showroom['cars'])
    assert all(item in showroom['actions'] for item in ['selection','lens','orbit','point','full','clean','narrow'])
    assert any(x[:2]==['photo',3840] for x in showroom['actions'])
    kit=read('brake-lab/brake-report.json')
    assert kit['cars']==13 and kit['wheels']==kit['calipers']==kit['rotors']==52
    assert len(read('director/suite-check.json'))==4
    for rig in read('director/suite-check.json').values():
        assert rig['sample_rows']==822 and rig['max_error']<.00001 and rig['shared_moving_objects']==65
    entries=read('feature-proof/takes.json')
    doc=(STAGE/'broadcastfinal/STORYBOARD.md').read_text()
    assert len(entries)==48
    for item in entries:
        assert str(item['first'])+'–'+str(item['last'])+' | '+item['name']+' | '+str(item['pick']) in doc
    assert (json.loads((STAGE/'assets/grid.json').read_text()))==CARS and CARS[-1]['score']==66
    for folder in ('originalsound','audiofinal'):
        meta=read(folder+'/mix-report.json')
        for stem in ['music','engine','foley','mix','sfx']:
            a=meta[stem]
            assert a['frames']==N*2000 and a['sample_rate']==48000
            assert digest(STAGE/'build'/folder/(stem+'.wav'))==a['sha256'],(folder,stem)
    assert read('originalsound/mix-report.json')['music']['sha256']==read('audiofinal/mix-report.json')['music']['sha256']
    assert digest(STAGE/'build/vision-audio/mix.wav')==read('vision-audio/mix-report.json')['mix']['sha256']
    hfr=read('pursuit-hfr.json')
    shot=read('pursuit-visibility/pursuit-hfr-60fps-full.json')
    match=read('pursuit-visibility/coincidence.json')
    assert shot['sha256']==match['source_60']==hfr['sha256']==digest(OUT/'穿越机·一镜到底.blend')
    assert match['source_24']==hfr['basis']==read('pursuit-visibility/pursuit-24fps-full.json')['sha256']
    assert match['samples']==576 and not any(match['differences'].values())
    assert set(match['differences'])=={'eye','q','mm','shift_x','shift_y','s','nose'}
    assert shot['actual_frames']==hfr['frames']==2880 and shot['fps']==hfr['fps']==60
    assert shot['size']==[3840,1728] and shot['cameras']==['Pursuit | FPV']
    assert [shot[k] for k in ('launch','level','finish','dual_window')]==[121,2581,2821,30]
    assert not any(shot[k] for k in ('outside','static','car_hits','problems'))
    assert len(shot['duels'])==12 and all(t['first_ahead']==t['nearest']+1 for t in shot['duels'])
    assert shot['all_car_timing_max_error_m'][0]<.001 and shot['tightest_pixels'][0]>147
    dx=shot['alignment']['delta_px']
    assert dx[0]<0<dx[2] and abs(dx[1])<.5 and shot['static_rays']>=140000
    report=read('pursuit-body/verification.json')
    assert report['plateSHA256']==read('pursuit-body/report.json')['sha256']
    assert report['sourceSHA256']==lab['sha256'] and len(report['overtakes'])==12
    track=read('pursuit-audio/mix-report.json')
    assert track['scene']['field']['path_sha256']==hfr['path']==digest(STAGE/'build/pursuit-path.json')
    assert track['bpm']==120 and track['pcm_frames']==2304000
    for stem in ['music','engine','foley','sfx','mix']:
        assert digest(STAGE/'build/pursuit-audio'/(stem+'.wav'))==track[stem]['sha256']
    for car in CARS:still(STAGE/'build/plan-cars'/(car['name']+'.png'),(896,364))
    assert len(read('stills.json'))==13 and len(list((OUT/'4K剧照').glob('*.png')))==13
    assert [s['frame'] for s in read('stills.json') if s['scene']=='Pursuit' and s['fps']==60]==[1538,2581,2821]
    for k in read('stills.json'):
        still(OUT/k['path'],(3840,1728))
        assert digest(OUT/k['path'])==k['sha256']
    cars=list((OUT/'赛车档案').glob('*.jpg'));assert len(cars)==13
    for frame in cars:still(frame,(3840,1728))
    for name in ('AI大奖赛·竖版海报.png','63号·无字壁纸.png'):still(OUT/name,(2560,3840))

class LinkScan(HTMLParser):
    def __init__(self,source):
        super().__init__()
        self.source=source; self.video=None; self.size=0
    def handle_data(self,text):
        if self.size:
            assert self.video is None
            video=base64.b64decode(text.strip(),validate=True)
            assert len(video)==self.size and video[4:8]==b'ftyp'
            self.video=hashlib.sha256(video).hexdigest()
            self.size=0
    def handle_starttag(self,tag,attrs):
        if tag=='script' and ('id','local-picture-data') in attrs:
            assert not self.size and not self.video
            self.size=int(dict(attrs)['data-length'])
        for attr,url in attrs:
            if not url or attr not in ('src','href','poster'):continue
            if url.startswith('data:video/mp4;base64,'):
                assert tag=='video' and not self.video
                self.video=hashlib.sha256(base64.b64decode(url.split(',',1)[1],validate=True)).hexdigest()
            if url.startswith(('data:','https:','#')):continue
            path=unquote(url.split('#',1)[0].split('?',1)[0])
            assert path and (self.source.parent/path).is_file(),(self.source.name,tag,path)
def links():
    for name in ('分站回看.html','有声分镜.html','决胜弯·导播台.html','05号·拆解台.html','05号·轮组检视.html','穿越机·计时台.html',GARAGE):
        p=OUT/name
        parser=LinkScan(p)
        parser.feed(p.read_text())
        parser.close()
        if name.startswith('决胜'):assert parser.video==digest(OUT/'AI大奖赛·决胜弯四机位.mp4')
        elif name=='穿越机·计时台.html':
            assert parser.video==read('pursuit-print/probe-hd.json')['sha256']
        elif name=='05号·拆解台.html':
            assert parser.video==digest(STAGE/'build/mechanics/inspect.mp4')
            assert base64.b64encode((OUT/'05号·轮组检视.html').read_bytes()) in p.read_bytes()
        elif name=='05号·轮组检视.html':
            assert base64.b64encode((STAGE/'build/orbit/geometry.bin').read_bytes()) in p.read_bytes()
        elif name.startswith('有声'):assert parser.video
        else:assert not parser.video
    for p in docs():
        for link in re.findall(r'\]\(([^)\n]+)\)',p.read_text()):
            if link.startswith(('https://','http://','#')):continue
            local=p.parent/unquote(link.split('#',1)[0])
            assert local.exists(),(p,link)
def docs():
    return [OUT/'观看说明.md',STAGE/'build/pursuit-visibility/核验摘要.md',STAGE/'README.md',STAGE/'broadcastfinal/STORYBOARD.md',
            *sorted((STAGE/'assets').glob('*/*.md'))]
def verification():
    assert len(FILMS)==11
    assert {p.name for p in OUT.glob('*.mp4') if not p.name.startswith('.')}==set(FILMS)
    pages=read('quality/mac-pages.json')
    checked={page['file']:page['requested'] for page in pages if page['loaded']}
    assert checked=={'穿越机·计时台.html':2581,GARAGE:0,'05号·轮组检视.html':0,'05号·拆解台.html':265,'决胜弯·导播台.html':149,'有声分镜.html':896,'分站回看.html':2859}
    wk=next(p['paired'] for p in pages if p['file']=='穿越机·计时台.html')
    assert len(wk)==8 and wk[:2]==[[2858,2581],[2859,2582]] and wk[-1]==[2972,2821]
    native=read('quality/mac-playback.json')
    assert {(d['file'],d['width']) for d in native}=={(k,v[0]) for k,v in FILMS.items()}
    for r in native:
        n=r['file'];w,length=FILMS[n]
        fps=60 if length==2880 else 24
        assert r['playable'] and r['fps']==fps and len(r['frames'])>=6 and abs(r['duration']-length/fps)<.003
        assert r['height']==w*9//20 and r['frames'][0]==1 and r['frames'][-1]==length
    for k,name in MOVIES.items():
        check(OUT/name,k,N)
        a=read('quality/'+k+'-report.json')
        assert a['frames_decoded']==N and not a['frozen'] and a['sha256']==digest(OUT/name)
        assert len(a['cuts'])==47 and len(a['reference_mae'])==48
        scan=read('quality/temporal-'+k+'.json')
        assert scan['frames']==N and scan['cuts']==47 and not scan['candidates'] and len(scan['launch'])==4
        grid=read('quality/grid-'+k+'.json')
        assert grid['frames']==N and len(grid['segments'])==8 and not grid['substitutions']
        assert len(grid['ranking'])==(0 if k=='clean' else 12)
    for k in [*MOVIES,'excerpt']:
        report=read('quality/duel-'+k+'.json')
        assert report['exposures']==196 and not report['wrong_frame'] and not report['wrong_rank']
        if k!='clean':assert report['visible_ranks']==195 and report['rank_one_at']==2859
    for source,num in [('duel',526),('launch',282)]:
        report=read('quality/'+source+'-report.json')
        assert report['match_to_master'] and report['decoded']==num and len(report['alignment'])==8
        assert report['sha256']==digest(OUT/report['file'])
    for key in ('hd','4k'):
        t=read('trailer/'+key+'-check.json')
        assert t['source']=='feature' and t['decoded']==609 and len(t['sync'])==13
    launch=read('pursuit-print/start.json')
    assert [t['name'] for t in launch]==['raw','4k','hd']
    for t in launch:
        assert t['changes']==[[1,3],[26,4],[66,5],[121,0]] and t['observations']==156*13
        assert t['exposure']['peak_grid']<3 and t['min_height_px']>.03*t['width']
    double=read('pursuit-print/combined.json')
    assert len(double)==2
    for index,film in enumerate(double):
        data=read('pursuit-print/probe-'+('hd'if index else'4k')+'.json')
        assert data['sha256']==film['sha256'] and len(data['chapters'])==15
        if not index:assert film['sha256']==digest(OUT/'AI大奖赛·48秒一镜到底4K60.mp4')
        assert film['picture']['decoded']==2880 and not film['picture']['wrong'] and film['picture']['max_mae']<2.15
        assert not film['motion']['repeated'] and not film['motion']['candidates']
        assert len(film['audio']['alignment'])==39 and all(a['lag_samples']==0 for a in film['audio']['alignment'])
    ui=read('pursuit-print/ui/page.json')
    assert ui['sha']==double[1]['sha256'] and ui['info']==[1920,864,48] and not ui['issues']
    assert len(ui['points'])==12 and len(ui['sizes'])>=26 and ui['points'][-1][0:4]==[2581,0,'P2','P1']
    assert [s[1]for s in ui['live']['rank']]==['P'+str(n)for n in range(13,0,-1)] and ui['live']['last']==2880
    assert not ui['live']['seek'] and not ui['live']['backward']
    exposed=read('pursuit-print/ui/frames.json')
    assert len(exposed)==42 and all(s['requested']==s['visible'] for s in exposed)
    assert {s['requested']:s['place'] for s in exposed if s['requested']in(2580,2581,2582)}=={2580:'P2',2581:'P2',2582:'P1'}
    clock=read('pursuit-print/clock.json')
    assert len(clock['rows'])==2880 and len(clock['cars'])==13 and clock['rate']==60
    assert [u[:2]for u in ui['points']]==clock['events']
    from match_time import maps
    assert clock['match']==maps() and clock['match']['max_ms']==[25.0,8.3333]
    paired=read('pursuit-print/ui/match.json')
    assert len(paired['seeks'])>=74 and len(paired['layouts'])>=27 and not paired['errors']
    assert all(not (r['overflow'] or r['clashes'] or r['crop']) and r['aspect'] for r in paired['layouts'])
    assert [u[:2]for u in paired['transitions']]==clock['events']
    assert paired['direct']==[[896,'P10'],[2859,'P1']]
    assert paired['transitions'][-1]==[2581,0,2858,'P2','P1']
    relink=read('pursuit-print/ui/relink.json')
    assert relink=={'offline':True,'selections':[False,True],'problems':[],'links':[]}
    perceived=read('pursuit-print/ui/match-frames.json')
    assert len(perceived)==22
    for record in perceived:
        for view in ('a','b'):
            m=record[view]
            assert m['wanted']==m['seen'] and m['mae'][1]<12
    assert [v['rank'] for v in perceived[:3]]==['P2','P2','P1']
    assert clock['rows'][2579][7]>clock['rows'][2580][7]==0>clock['rows'][2581][7]
    shorts=read('quality/sprint-frames.json')
    assert len(shorts)==2
    for s in shorts:
        assert s['exposures']==len(s['source_frames'])==609 and not s['not_nearest']
        assert s['max_mae']<2.15 and s['sha256']==digest(OUT/s['filename'])
    vision=read('vision/master-check.json')
    assert vision['frames']==526 and not vision['off_time'] and vision['new_views']==202
    assert vision['sha256']==digest(OUT/vision['file']) and len(vision['audio'])>=15
    for name in ('native','director','vision'):
        filmed=read('quality/wheel-pass-'+name+'.json')
        assert filmed['frames']==len(filmed['centres'])==59 and filmed['alignment_frame']==2858
        assert filmed['delta_px'][0]>0 and filmed['max_change_in_step']<5 and filmed['min_correlation']>.55
        assert min(filmed['time_11s_distances_m'])>1.9
        rows=filmed['centres']
        assert all(a['centre'][0]>b['centre'][0] and a['station_gap']<b['station_gap'] for a,b in zip(rows,rows[1:]))
    for name in ('vision','sprint','mechanics','quad','iso'):
        run=read('quality/motion-'+name+'.json')
        assert not any(d['repeated'] or d['candidates'] for d in run)
    for kind in ('air','seat','cam'):
        a=read('quality/angles-'+kind+'.json')
        assert a['samples']==274 and a['rays']>=2740
    mult=read('director/sync.json')
    assert len(mult['video'])==4 and all(t['decoded']==274 and not t['frames_off'] for t in mult['video'])
    assert len(mult['audio'])==10 and max(abs(t[1]) for t in mult['audio'])<=1
    panel=read('director/screen-ui/checks.json')
    assert panel['decoded'][0:2]==[3840,1728] and len(panel['layouts'])==21 and not panel['errors']
    assert panel['controls']=={'seeks':0,'pauses':0,'plays':1} and len(panel['edges'])==15
    assert [v for n,v in panel['played']['runs']]==[v for n,v,_ in EDIT]
    edits=read('director/cutter/matches.json')
    template=read('director/cutter/cuts.json')
    assert edits['source']==template['source']==digest(OUT/'AI大奖赛·决胜弯四机位.mp4')
    assert template['cuts']==edits['timeline'] and len(edits['trials'])==4 and edits['rejected']>=11
    for movie in edits['trials']:
        assert movie['frames']==274 and movie['matchingAudioPackets']==537 and movie['maxMAE']<1.25
        assert movie['minGapOther']>0 and movie['minGapTime']>0
    for path in ['cutter','cutter-soft']:
        editor=read('director/'+path+'/browser.json')
        assert editor['offline'] and len(editor['viewports'])>=23 and editor['importReject'] and editor['cancel']
        assert editor['cuts']==template['cuts'] and not editor['errors']
        assert editor['live']['seeks']==0 and not editor['live']['paused']
    assert read('director/cutter/webkit.json')['bytes']>1000000
    native_edit=read('director/cutter/mac.json')
    assert len(native_edit)==4 and all(m['playable'] and len(m['frames'])==18 for m in native_edit)
    for mode in ['film','desk']:
        r=read('mechanics/'+mode+'-check.json')
        assert r['frames']==375 and r['width']==3840 and len(r['sync'])==12
    bench=read('mechanics/desk-ui/checks.json')
    assert bench['info'][:2]==[3840,1728] and len(bench['sizes'])==16 and not bench['errors']
    for group in ('proof','inset'):
        browser=read('orbit/'+group+'/checks.json')
        assert browser['state']==['ready','73666'] and len(browser['layouts'])==19
        assert browser['picks']==[4,1,3,2] and browser['returned']==(group=='inset')
        assert not browser['errors'] and not browser['glitches']
    for f in ('boardcheck','playcheck'):
        r=read(f+'/programme-test.json')
        assert len(r['tests'])==13 and len(r['inserts'])==7 and len(r['layout'])==6 and r['cc']==['disabled',44]
        assert not r['errors'] and r['scoring'][2:]==[66,64,1,2,13,1]
    play=r['playback']
    assert play['ended'] and play['position']=='P1' and not play['error']
    seq=read('playcheck/stepper.json')
    assert not seq['errors'] and len(seq['layout'])==5
    rank={d['slider']:d['rank']for d in seq['exposures']}
    assert [rank[k]for k in [422,2857,2858,2859,2972]]==['P13','P2','P2','P1','P1']
    decoded=read('playcheck/browser-frames.json')
    assert sorted(t['requested']for t in decoded)==[421,422,428,429,2830,2858,2859,2972]
    assert all(t['requested']==t['visible']for t in decoded)
    g=read('graphics-check.json')
    assert g['frames']==N and g['matte_count']==1249 and len(g['portraits'])==13 and g['scoring'][0]=='66.0'
    covers=read('quality/coverage.json')
    assert covers['checked']==N and not covers['missing'] and not covers['alpha_errors']
    assert covers['normal']==N-1249 and all(covers['portraits'][p.name]['frames']==p.length for p in PORTRAITS)
    scoring=read('quality/scoring.json')
    assert scoring['story_score']==66 and scoring['aa_original']==64 and scoring['at_full_opacity']>1000
    assert len(scoring['4k'])==len(scoring['hd'])==23
    edit=read('editor-final/edit-check.json')
    assert edit['markers']==48 and len(edit['tracks'])==6 and edit['pcm']['lsb_delta']<=1
    for tr in edit['tracks']:
        assert tr['path'].startswith('//') and (OUT/tr['path'][2:]).is_file()
    assert all(len(edit['mae'][m])==7 for m in MOVIES)
    links()
    print('COMPLETE',len(FILMS),'movies, 5 scenes, 7 offline players, 2 exchange models, 13 onboard profiles',flush=True)
def members():
    return [(nfc(p.relative_to(OUT)),p)for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt' and not ignore(p.relative_to(OUT))]
def verify_manifest():
    hashes={row[66:]:row[:64] for row in (OUT/'SHA256SUMS.txt').read_text().splitlines() if row}
    for n,p in members():
        if n in hashes:assert not p.is_symlink() and digest(p)==hashes.pop(n),n
    assert not hashes,sorted(hashes)[:5]
    print('Unpacked file digests OK')
def package():
    content=members()
    assert len(content)>1500 and all(not p.is_symlink() and p.stat().st_size>0 and not any(t in n for t in ('.working.','.partial.','/cache/','/tmp/','.blend1'))for n,p in content)
    manifest=OUT/'SHA256SUMS.txt'
    hashes={n:digest(p)for n,p in content};assert len(hashes)==len(content)
    manifest.write_text(''.join(v+'  '+k+'\n' for k,v in hashes.items()))
    content.append((manifest.name,manifest));hashes[manifest.name]=digest(manifest)
    tmp=ARCHIVE.with_suffix('.staged.zip')
    prefix=LABEL+'/'
    with zipfile.ZipFile(tmp,'w',allowZip64=True) as z:
        for n,p in content:
            done=p.suffix.lower() in ('.mp4','.blend','.jpg','.png','.webp','.flac','.woff2','.hdr')
            z.write(p,prefix+n,compress_type=zipfile.ZIP_STORED if done else zipfile.ZIP_DEFLATED,compresslevel=0 if done else 5)
    print('Archive closed, verifying ZIP CRC and SHA-256',flush=True)
    with zipfile.ZipFile(tmp)as z:
        assert len(z.namelist())==len(content) and len(set(z.namelist()))==len(content)
        assert z.testzip() is None
        for n,p in content:
            with z.open(prefix+n)as fp:
                assert hashlib.file_digest(fp,'sha256').hexdigest()==hashes[n],n
    tmp.replace(ARCHIVE)
    print('Verified',len(content),'files',ARCHIVE,round(ARCHIVE.stat().st_size/1e6,1),'MB',digest(ARCHIVE),flush=True)
if __name__=='__main__':
    if '--verify' in sys.argv:
        verify_manifest()
        test_base()
        verification()
    else:
        final='--assets' not in sys.argv
        prep(final)
        if final:
            verification()
            if '--check' not in sys.argv:package()
