"""Make a transportable offline edit bay with selectable picture versions,
a full-length 3-stem mix and 48 editorial markers. Run from Blender itself.
"""
from pathlib import Path
import bpy,sys,os,json
here=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(here/'src'))
from film import N,CUTS,PORTRAITS,FPS
from finish import OUT,MOVIES
out=(Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else OUT).absolute()
fn=out/'音画剪辑.blend'
bpy.ops.wm.read_factory_settings(app_template='Video_Editing')
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.name='63  /  AI 大奖赛'
sc.frame_start=1;sc.frame_end=N
sc.render.resolution_x=3840;sc.render.resolution_y=1728
sc.render.resolution_percentage=100;sc.render.fps=FPS;sc.render.fps_base=1
sc.render.use_sequencer=True;sc.render.filepath='//exports/AI大奖赛_'
sc.render.image_settings.file_format='FFMPEG'
sc.render.ffmpeg.format='MPEG4';sc.render.ffmpeg.codec='H264'
sc.render.ffmpeg.constant_rate_factor='HIGH';sc.render.ffmpeg.ffmpeg_preset='GOOD'
sc.render.ffmpeg.audio_codec='AAC';sc.render.ffmpeg.audio_mixrate=48000
sc.render.ffmpeg.audio_channels='STEREO';sc.render.ffmpeg.audio_bitrate=320
sc.sync_mode='AUDIO_SYNC'
sc.view_settings.view_transform='Standard';sc.sequencer_colorspace_settings.name='sRGB'
ed=sc.sequence_editor or sc.sequence_editor_create()
sc.timeline_markers.clear()
takes=json.loads((here/'build/feature-proof/takes.json').read_text())
for j,((k,label),take) in enumerate(zip(CUTS,takes),1):
    assert take['first']==k+1
    mark=sc.timeline_markers.new(f'{j:02d}  {take["name"]}',frame=k+1)
    mark.select=False
sc['电影剪辑']='48 镜  /  13 辆车  /  24 fps'
sc['音频']='A1 + A2 + A3  /  48 kHz  /  破风'
sc['版本']='V1 高清预览   V2 4K 正片   V3 4K 无字幕'
sc['计分']='63 号综合分 66.0，末排发车，P1 完赛。'
files=[]
for track,stem,short,longname,color in [
    (1,'music','A1   配乐','A1   /   破风   ·   123 BPM   /   MUSIC','COLOR_05'),
    (2,'engine','A2   引擎','A2   /   引擎、传动与多普勒   /   ENGINES','COLOR_02'),
    (3,'foley','A3   现场','A3   /   机械、湿地与看台   /   TRACKSIDE','COLOR_03')]:
    name='制作工程/build/audiofinal/'+stem+'.wav'
    src=out/name;assert src.is_file(),src
    o=ed.strips.new_sound(longname,str(src),track,1)
    o.volume=1.;o.pan=0.;o.show_waveform=True
    ed.channels[track].name=short
    o.color_tag=color;files.append((o.sound,name))
for track,mode,short,longname,color in [
    (4,'hd','V1   高清','V1   /   高清预览   /   HD  1920 × 864','COLOR_04'),
    (5,'4k','V2   4K 正片','V2   /   4K 正片   /   TITLED  MASTER','COLOR_06'),
    (6,'clean','V3   4K 无字幕','V3   /   4K 无字幕   /   CLEAN  MASTER','COLOR_07')]:
    name=MOVIES[mode];src=out/name;assert src.is_file(),src
    o=ed.strips.new_movie(longname,str(src),track,1,fit_method='FIT')
    ed.channels[track].name=short
    ed.channels[track].mute=mode!='hd'
    o.blend_type='REPLACE';o.color_tag=color
    assert abs(o.fps-FPS)<.001 and abs(o.elements[0].orig_width*o.transform.scale_x-3840)<1
    files.append((o,name))
assert len(ed.strips)==6 and len(sc.timeline_markers)==48
for o in ed.strips:
    print('STRIP',o.channel,o.name,o.frame_final_start,o.frame_final_end,o.frame_duration)
    assert o.frame_final_start==1 and o.frame_final_end==N+1
    o.select=False
ed.active_strip=next(o for o in ed.strips if o.channel==4)
sc.frame_set(896)
doc=bpy.data.texts.new('01  /  轨道说明.txt')
doc.write("""AI 大奖赛     /     #63
NEURAL GRAND PRIX

48 个镜头     24 fps
02:08:19      123 BPM

画面轨
V3    4K 无字幕
V2    4K 正片
V1    高清预览    ●

默认显示 V1。
点亮 V2 可换到 4K。
点亮 V3 隐藏片中文字。
上方画面优先。

声音轨
A3    机械与看台
A2    引擎与传动
A1    配乐《破风》

三个推子在 1.00 时
可还原原始混音。
只听引擎和环境声时
请静音 A1。

镜头定位
  422    五灯熄灭
  488    第一段慢镜
  896    63 号登场
 2614    追击头车
 2858    两车前翼齐平
 2859    63 号抢到第一
 2972    冲过终点

完整轨道使用相对路径。
移动时请保留文件夹。
""")
doc.cursor_set(0,character=0)
for area in bpy.context.screen.areas:
    if area.type=='FILE_BROWSER':
        area.type='TEXT_EDITOR';space=area.spaces.active
        space.text=doc;space.show_line_numbers=False;space.show_syntax_highlight=False;space.show_word_wrap=True
        space.font_size=14
    if area.type=='SEQUENCE_EDITOR':
        space=area.spaces.active
        if space.view_type=='PREVIEW':
            if hasattr(space,'proxy_render_size'):space.proxy_render_size='PROXY_50'
        if space.view_type=='SEQUENCER':
            space.show_region_ui=False
            if hasattr(space,'show_region_channels'):space.show_region_channels=True
            try:
                region=next(x for x in area.regions if x.type=='WINDOW')
                with bpy.context.temp_override(window=bpy.context.window,area=area,region=region):
                    bpy.ops.sequencer.view_all()
            except Exception as e:print('VIEW ALL',e)
for elem,name in files:elem.filepath='//'+name
bpy.ops.wm.save_as_mainfile(filepath=str(fn),compress=True,relative_remap=False,check_existing=False)
print('EDIT BAY',fn,len(ed.strips))
