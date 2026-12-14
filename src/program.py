"""Build the portable race programme and the score table. No external web runtime."""
import argparse,csv,sys,io,json,base64
from pathlib import Path
from PIL import Image
from race import CARS,PASS,H,FPS,LENGTH,kph,clock,leader,rank,road,coords
from camera import TITLES
from cut import PROFILES
HOME=Path(__file__).resolve().parents[1]
BUILD=HOME/'build'
AA='https://artificialanalysis.ai/leaderboards/models'
METHOD='https://artificialanalysis.ai/methodology/intelligence-benchmarking'
DECIMALS='https://onlysota.ai/leaderboards/artificial-analysis'
SNAPSHOT='https://modelcap.ai/benchmarks/aa-intelligence-index'
DATE='2026-12-12'
SHOT=['赛车绿的起点','红白地效时代','混动一代','末排的 63 号','五盏红灯','雨地发车','越过三代前辈','掠过直道','内线突围','连续变向','看台大弯','贴着弯心','车载视角','尾流追击','火花掠过','重刹入弯','第二次掠过','并肩出弯','盯住头车','封住内线','交叉换位','争夺第一','拉开距离','冲过终点','独自领跑','冠军']
# 13 stories, keyed by physical grid slot. Scores are frozen from the selected configurations.
DESIGN=[
'橙色的 52 号占据杆位，守住内线直到最后一段直道。',
'钴蓝与冰蓝相间，出弯时和 63 号并肩加速。',
'玫红底色搭配金黄边线，俯拍能看到两车的入弯路线。',
'冰蓝车身掠过看台，低机位能看到底板擦出的火花。',
'深蓝配青色侧箱，63 号借尾流移到另一侧。',
'紫色赛车从车载镜头左侧出现，座舱的白色保护环清晰可见。',
'荧光黄绿的 54 号紧贴路肩，车群在弯心收拢。',
'石墨黑底配白色字标，从后方追拍两车在湿地变向。',
'蓝白的 41 号从摩天轮前驶过，逆光照亮轮后的水雾。',
'深蓝金色涂装、金色十辐轮圈和阶梯导流板。',
'红白车身、开放式座舱、六辐轮圈和宽大的侧箱。',
'赛车绿配奶油色号牌，车尾露出八个进气喇叭口。',
'珍珠白鼻锥，碳纤维侧箱，薄荷绿侧裙。末位发车，率先冲线。']
def dataurl(payload,ext):
    return 'data:'+ext+';base64,'+base64.b64encode(payload).decode('ascii')
def thumb(path,width,quality):
    with Image.open(path) as img:
        img=img.convert('RGBA' if 'A' in img.mode else 'RGB')
        img.thumbnail((width,1000),Image.Resampling.LANCZOS)
        buf=io.BytesIO()
        img.save(buf,format='WEBP',quality=quality,method=5)
        return dataurl(buf.getvalue(),'image/webp')
def xy(s):
    x,y,z=road(s)
    return (round((y+466.37)*.16+9,2),round(x*.16+9,2))
def pair(p):return ' '.join(str(x) for x in p)
def build(out):
    out.mkdir(exist_ok=True,parents=True)
    # Compare only one entry per selected version, leaving the three legacy cars out.
    scored=sorted((x for x in CARS if x['score'] is not None),key=lambda c:-c['score'])
    assert len(scored)==10 and scored[0]['name']=='GPT-6.3'
    assert len(TITLES)==len(SHOT)
    final=sorted(range(len(CARS)),key=lambda i:-coords(i,55)[0])
    assert final==[12]+list(range(12))
    entries=[]
    for i,c in enumerate(CARS):
        at=c['pass_s']
        start=53.80 if at is None else max(10.55,at-1.70)
        selected=scored.index(c)+1 if c['score'] is not None else None
        entries.append({**c,**PROFILES[c['name']],'id':i,'team':{'Moonshot':'Moonshot AI'}.get(c['brand'],c['brand']),'index':selected,'grid':i+1,'finish':1+final.index(i),'seek':round(start,2),'detail':DESIGN[i],'img':thumb(BUILD/'cartest_grid'/(c['name']+'.png'),940,91)})
    with (out/'能力数据.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['片中综合排名','模型','配置','车队标识','车号','片中综合分','数据日期','片中发车位','片中终局名次','63 号超越该车时刻（秒）','组别','原始榜单','分数小数位来源','版本复核','评测口径','首次公布年月','简短介绍','模型发布与能力来源','补充链接','综合分依据','AA Intelligence Index v5.0.2 公开原值'])
        for c in sorted(entries,key=lambda c:(c['index'] or 20,c['id'])):
            score=c['score']
            w.writerow([c['index'] or '',c['model'],c['config'],c['team'],'#'+c['number'],('%.1f'%score) if score else '',DATE if score else '',c['grid'],c['finish'],c['pass_s'] or '','综合参赛组' if score else '经典展示组',AA if score else '',DECIMALS if score else '',SNAPSHOT if score and c['name']!='GLM' else '',METHOD if score else '',c['release'].replace('.','-'),c['about'],c['url'],c.get('announcement',''),'剧情设定' if c['id']==H else '沿用 AA 原值' if score else '经典展示',c['aa_score'] or ''])
    track='M'+' L'.join(pair(xy(i)) for i in range(0,2700,9))+' Z'
    frames=[]
    for f in range(1440):
        t=f/24;u=clock(t);s=leader(u)
        frames.append([*xy(s),round(kph(u)),rank(t),max(i for i,(a,n) in enumerate(TITLES) if t>=a)])
    cues=json.loads((HOME/'design'/'sound-cues.json').read_text())
    assert all(0<=a<b<=60 and (i==0 or a>=cues[i-1][1]) for i,(a,b,_) in enumerate(cues))
    def ts(v):
        ms=round(v*1000)
        return f'00:{ms//60000:02}:{ms//1000%60:02},{ms%1000:03}'
    folder=BUILD/'audio';folder.mkdir(exist_ok=True,parents=True)
    (folder/'声音提示.srt').write_text(''.join(f'{i+1}\n{ts(a)} --> {ts(b)}\n{line}\n\n' for i,(a,b,line) in enumerate(cues)),encoding='utf-8-sig')
    data={'cues':cues,'cars':entries,'shots':SHOT,'frames':frames,'pass':sorted(PASS)}
    tmpl=(HOME/'design'/'program.html').read_text()
    for font in ('num','race','body'):
        tmpl=tmpl.replace('@@'+font+'@@',dataurl((HOME/'broadcast'/'fonts'/(font+'.woff2')).read_bytes(),'font/woff2'))
    tmpl=tmpl.replace('@@DATA@@',json.dumps(data,ensure_ascii=False,separators=(',',':')))
    tmpl=tmpl.replace('@@TRACK@@',track).replace('@@POSTER@@',thumb(BUILD/'negatives'/'1362.png',1920,94))
    for label,url in [('AA',AA),('METHOD',METHOD),('DECIMALS',DECIMALS),('SNAPSHOT',SNAPSHOT)]:tmpl=tmpl.replace('@@'+label+'@@',url)
    assert '@@' not in tmpl
    (out/'分站回看.html').write_text(tmpl)
    print(out/'分站回看.html',len(tmpl),'bytes')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=BUILD/'preflight');build(p.parse_args().out)
