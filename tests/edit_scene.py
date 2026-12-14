"""Open the saved cut in Blender, switch picture channels and make an independent audio render."""
from pathlib import Path
import bpy,sys,json
here=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(here/'src'))
from film import N,CUTS,FPS
out=(Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else here.parent/'output/AI大奖赛·赛道特别版').absolute()
trial=out.name=='editbay'
dst=here/'build'/('editor-test' if trial else 'editor-final')
dst.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(out/'音画剪辑.blend'))
sc=bpy.context.scene;ed=sc.sequence_editor
assert sc.render.fps==FPS and sc.frame_start==1 and sc.frame_end==N
assert sc.frame_current==896
assert [o.frame for o in sc.timeline_markers]==[f+1 for f,l in CUTS]
assert sc.view_settings.view_transform=='Standard' and sc.render.resolution_percentage==100
report=dict(first=sc.frame_start,last=sc.frame_end,markers=len(sc.timeline_markers),workspace=bpy.context.window.workspace.name,
            tracks=[],preview={})
assert sorted([o.channel for o in ed.strips])==[1,2,3,4,5,6]
for o in ed.strips:
    filename=o.filepath if o.type=='MOVIE' else o.sound.filepath
    assert filename.startswith('//') and Path(bpy.path.abspath(filename)).is_file(),filename
    assert not o.mute and ed.channels[o.channel].mute==(o.channel in (5,6))
    assert o.frame_duration==N and o.frame_final_start==1 and o.frame_final_end==N+1
    if o.type=='SOUND':
        assert o.volume==1 and o.show_waveform and o.pan==0
    else:
        if not trial:assert o.elements[0].orig_width==(1920 if o.channel==4 else 3840)
        assert abs(o.elements[0].orig_width*o.transform.scale_x-3840)<1
    report['tracks'].append(dict(track=o.channel,name=o.name,path=filename,visible=not ed.channels[o.channel].mute))
sc.render.resolution_percentage=25
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.color_depth='8'
for channel in (4,5,6):
    for i in [4,5,6]:ed.channels[i].mute=i!=channel
    checks=[896] if trial else [78,536,896,2046,2858,2972,3081]
    for frame in checks:
        sc.frame_set(frame)
        sc.render.filepath=str(dst/f'{channel}-{frame}.png')
        bpy.ops.render.render(write_still=True)
        report['preview'][channel]=checks
sc.frame_set(1)
bpy.ops.sound.mixdown(filepath=str(dst/'audition.wav'),container='WAV',codec='PCM',channels='STEREO',format='S24',mixrate=48000,accuracy=1024,check_existing=False)
(dst/'edit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print('RELOADED',len(report['tracks']),report['markers'],report['preview'])
