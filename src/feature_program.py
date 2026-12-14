"""Offline programme for the complete 48-shot film."""
from program import HOME,BUILD,CARS,PROFILES,PASS,DESIGN,clock,kph,leader,coords,rank,xy,pair,thumb,dataurl,DATE,AA,METHOD,DECIMALS,SNAPSHOT,SHOT
from math import ceil
from film import POSITION_CHANGES,FRAMES,outtime,CUTS,PORTRAITS,H,FPS,N,DURATION,on_track_position
from pathlib import Path
from finish import OUT
from bisect import bisect_right
from camera import TITLES
import csv,argparse,json,base64
def cuesheet():
    data=[
    [0.08,2.31,'机械开关咬合，老式引擎点火'],
    [2.53,3.81,'进气口短促抽气'],
    [4.0,5.76,'引擎转速攀升，立体声回响'],
    [6.0,7.64,'继电器轻响，风扇启动'],
    [7.92,9.15,'引擎轰鸣，弦乐渐强'],
    [9.32,11.43,'液压泵短鸣，金属轻响'],
    [11.83,13.46,'电机声逐渐升高'],
    [13.65,16.92,'排气声渐远，发车灯响起五声提示'],
    [17.01,17.53,'心跳声'],
    [17.55,20.14,'车群同时加速，鼓点加重'],
    [24.36,25.21,'右侧的老车声退去'],
    [29.36,30.41,'左侧的引擎声落后'],
    [34.50,35.23,'右侧引擎远去'],
    [39.38,41.43,'身旁观众欢呼，车群从右向左掠过'],
    [45.65,49.05,'轮胎碾过积水，两台引擎声交错'],
    [54.21,56.02,'换挡声，轮胎擦过湿地'],
    [56.17,58.17,'旋翼低鸣，弯道上的引擎声渐近'],
    [62.42,65.54,'轮胎从路肩旁掠过'],
    [69.91,72.14,'座舱震动，风声迎面扑来'],
    [76.41,78.64,'车群提速，弦乐推进'],
    [83.83,87.81,'车底擦过路面，金属颗粒飞溅'],
    [92.63,95.24,'刹车摩擦声渐近，降挡补油'],
    [96.99,99.52,'车群从左向右掠过，看台传来回声'],
    [103.88,105.26,'两台引擎并排轰鸣，一台渐远'],
    [105.44,108.67,'旋翼与风声交织，前车引擎渐清晰'],
    [112.93,115.98,'紧跟前车，风噪越来越强'],
    [116.2,118.96,'两台引擎齐鸣，后车逐渐追上'],
    [119.05,121.24,'铜管响起，另一台引擎渐远'],
    [121.54,123.77,'加速冲向终点，看台声渐强'],
    [123.81,126.56,'引擎声拉长，人群欢呼'],
    [126.82,128.66,'乐队和看台声一同收束']]
    fx={11:'八缸引擎的低频脉冲',10:'高转速引擎的双重回响',9:'齿轮咬合和泄压声',12:'电机升调，底板迸出火花',8:'轮胎冲开积水',7:'两声短促的排气回火',6:'路肩传来的颤动',5:'连续拨挡声',4:'尾流卷起风声',3:'围墙反射的引擎声',2:'降挡时转速突然升高',1:'两台引擎声并行',0:'低沉的排气声，电机声从后方追近'}
    for p in PORTRAITS:data.append([round(p.start+.19,3),round(p.end-.33,3),fx[p.car]+'，鼓点继续' if p.car in [11,12] else fx[p.car]])
    result=sorted([a,b,'['+line+']'] for a,b,line in data)
    assert all(0<=a<b<=DURATION and (i==0 or a>=result[i-1][1]) for i,(a,b,_) in enumerate(result))
    return result
def shotlist():
    names=[]
    extra={'八个进气喇叭口':'八缸进气喇叭口','空座舱':'空座舱与计算模块','金色前轮':'金色轮辐与制动盘','薄荷绿侧箱':'63 号碳纤维侧箱','贴地跟拍':'贴地追击 GLM','红色侧箱':'MiniMax 侧箱'}
    base=dict(zip((s for a,s in TITLES),SHOT))
    extra.update(base)
    extra.update({'Brake • Grid':'金轮辐与红色卡钳','Diffuser • 63':'从排气口拉远','West terrace':'直道看台追拍',
                  'Air • Switchback':'直升机掠过弯心','Brake • Load':'重刹中的碳盘','East terrace':'高台长焦追摇',
                  'Air • Pursuit':'低空追击 52 号'})
    extra.update({'Close the door':'紧追 52 号','The cutback':'驶出尾流','Wheel to wheel • Claude':'并排争夺第一'})
    for k,n in CUTS:
        fr=FRAMES[k]
        if fr.portrait:
            names.append(fr.portrait.name+' · 极慢镜')
        elif n=='Generations':names.append('超越 '+next(p.name for p in PORTRAITS if p.first+p.length==k))
        else:names.append(extra[n])
    assert len(names)==48
    return names
def ts(t):
    ms=round(t*1000)
    return f'00:{ms//60000:02}:{ms//1000%60:02},{ms%1000:03}'
def shot_art(frame,width,quality):
    # A small copy of each cover makes the portable player editable
    # without carrying any of the native render cache in the delivery.
    folder=BUILD/'player-art'
    source=BUILD/'feature'/f'{frame:04}.png'
    cached=folder/f'{frame:04}-{width}.webp'
    if not source.exists():return dataurl(cached.read_bytes(),'image/webp')
    url=thumb(source,width,quality)
    folder.mkdir(exist_ok=True,parents=True)
    raw=base64.b64decode(url.split(',',1)[1])
    if not cached.is_file() or cached.read_bytes()!=raw:cached.write_bytes(raw)
    return url
def inserts():
    # The thumbnail frame and the corresponding first exposure need not coincide.
    new=[
        (224,253,'05','红色卡钳'),(326,326,'63','排气特写'),(945,954,'63','直道看台'),
        (1348,1385,'63','低空入弯'),(2240,2267,'14','碳盘升温'),
        (2324,2325,'63','高台追摇'),(2530,2590,'63','低空追击')]
    assert all(any(k==n-1 for k,_ in CUTS) for n,_,_,_ in new)
    html=[]
    def pic(p):
        return '<img alt="" src="'+shot_art(p,346,88)+'">'
    for n,p,car,label in new:
        t=(n-1)/FPS
        # A small bias avoids landing on the previous exposure in WebKit.
        mark=f'{int(t//60):02}:{int(t%60):02}'
        html.append(f'<button data-jump="{t+.002:.6f}" data-first="{n}" data-bib="{car}" title="{label} · {mark}">'+pic(p)+'<span>'+label+'</span></button>')
    html.append('<a href="决胜弯·导播台.html" target="_blank" rel="noopener" data-external title="四路同步看最后一次超越">'+pic(2858)+'<span>四机位 ↗</span></a>')
    return ''.join(html)
def build(out):
    out.mkdir(exist_ok=True,parents=True)
    scored=sorted((x for x in CARS if x['score'] is not None),key=lambda c:-c['score'])
    official=sorted(scored,key=lambda c:-c['aa_score'])
    assert len(scored)==10 and scored[0]['name']=='GPT-6.3' and scored[0]['score']==66 and official[1]['name']=='GPT-6.3'
    final=sorted(range(len(CARS)),key=lambda i:-coords(i,55)[0])
    assert final==[12]+list(range(12))
    entries=[]
    for i,c in enumerate(CARS):
        p=next(p for p in PORTRAITS if p.car==i)
        mark=outtime(c['pass_s']) if i!=H else None
        index=scored.index(c)+1 if c['score'] is not None else None
        aa_index=official.index(c)+1 if c['aa_score'] is not None else None
        challenge=outtime(53.8) if i==H else max(p.end-.18,mark-1.74)
        if i==0:challenge=p.end
        # Store the first *leading* exposure and round upward so a CSV seek
        # cannot round back into the preceding side-by-side frame.
        lead=None if i==H else ceil((POSITION_CHANGES[H-i-1]-1)*1000000/FPS)/1000000
        if i!=H:assert 0<lead-mark<1/FPS+.000002
        entry={**c,**PROFILES[c['name']],'id':i,'team':{'Moonshot':'Moonshot AI'}.get(c['brand'],c['brand']),'index':index,'grid':i+1,'finish':1+final.index(i),
               'aa_index':aa_index,'seek':round(p.start,6),'portrait_end':round(p.end,6),'pass_s':lead,'challenge':round(challenge,5),
               'detail':DESIGN[i],'img':thumb(BUILD/'cartest_grid'/(c['name']+'.png'),940,91)}
        entries.append(entry)
    with (out/'能力数据.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['片中综合排名','模型','配置','车队标识','车号','片中综合分','数据日期','片中发车位','片中终局名次','63 号首次领先该车的画面时间（秒）','组别','原始榜单','分数小数位来源','版本复核','评测口径','首次公布年月','简短介绍','模型发布与能力来源','补充链接','专属慢镜起点（秒）','专属慢镜终点（秒）','综合分依据','AA Intelligence Index v5.0.2 公开原值','AA 原值在十个选定配置中的排名'])
        for c in sorted(entries,key=lambda c:(c['index'] or 20,c['id'])):
            score=c['score']
            note='剧情设定' if c['id']==H else ('沿用 AA 原值' if score else '经典展示')
            w.writerow([c['index'] or '',c['model'],c['config'],c['team'],'#'+c['number'],('%.1f'%score) if score else '',DATE if score else '',c['grid'],c['finish'],c['pass_s'] or '','综合参赛组' if score else '经典展示组',AA if score else '',DECIMALS if score else '',SNAPSHOT if score and c['name']!='GLM' else '',METHOD if score else '',c['release'].replace('.','-'),c['about'],c['url'],c.get('announcement',''),round(c['seek'],3),round(c['portrait_end'],3),note,('%.1f'%c['aa_score']) if score else '',c['aa_index'] or ''])
    track='M'+' L'.join(pair(xy(i)) for i in range(0,2700,9))+' Z'
    frames=[];chapters=[k for k,s in CUTS]
    for k,fr in enumerate(FRAMES):
        t=fr.t;u=clock(t);s=leader(u)
        frames.append([*xy(s),round(kph(u)),on_track_position(t),bisect_right(chapters,k)-1,fr.car if fr.portrait else -1])
    cues=cuesheet();folder=BUILD/'audiofinal';folder.mkdir(exist_ok=True,parents=True)
    (folder/'声音提示.srt').write_text(''.join(f'{i+1}\n{ts(a)} --> {ts(b)}\n{line}\n\n' for i,(a,b,line) in enumerate(cues)),encoding='utf-8-sig')
    # Differences along the circuit centreline for checking the last pass.
    # One-based keys match the individual exposures in Blender and the MP4.
    gaps={n:round((coords(H,f.t)[0]-coords(0,f.t)[0])*100)
          for n,f in enumerate(FRAMES,1) if 2710<=n<=2972}
    assert gaps[2858]==0 and gaps[2857]<0<gaps[2859] and gaps[2972]==1912
    from match_time import FIRST,LAST
    data={'comparison':[FIRST,LAST],'cues':cues,'cars':entries,'shots':shotlist(),'frames':frames,'pass':sorted(c['pass_s'] for c in entries if c['id']!=H),'duration':DURATION,'finish':outtime(55),'gaps':gaps}
    tmpl=(HOME/'design'/'replay.html').read_text()
    for font in ('num','race','body'):
        tmpl=tmpl.replace('@@'+font+'@@',dataurl((HOME/'broadcast'/'fonts'/(font+'.woff2')).read_bytes(),'font/woff2'))
    tmpl=tmpl.replace('@@DATA@@',json.dumps(data,ensure_ascii=False,separators=(',',':')))
    tmpl=tmpl.replace('@@INSERTS@@',inserts())
    tmpl=tmpl.replace('@@TRACK@@',track).replace('@@POSTER@@',shot_art(2589,1920,94))
    for label,url in [('AA',AA),('METHOD',METHOD),('DECIMALS',DECIMALS),('SNAPSHOT',SNAPSHOT)]:tmpl=tmpl.replace('@@'+label+'@@',url)
    assert '@@' not in tmpl
    (out/'分站回看.html').write_text(tmpl)
    print(out/'分站回看.html',len(tmpl),'bytes',len(cues),'CC',len(frames),'poses')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=OUT);build(p.parse_args().out)
