"""Short derived report for the director. Run after both full-frame checks."""
import json
from pathlib import Path
import numpy as np
where=Path(__file__).resolve().parents[1]/'build'/'pursuit-visibility'
names=['pursuit-24fps-full','pursuit-hfr-60fps-full']
a,b=[json.loads((where/(n+'.json')).read_text())for n in names]
A,B=[json.loads((where/(n+'-frames.json')).read_text())['frames']for n in names]
base=json.loads((where.parent/'pursuit-hfr.json').read_text())
assert b['sha256']==base['sha256'] and a['sha256']==base['basis']
assert b['trajectory']==base['path']
assert a['trajectory']==b['trajectory'] and not a['problems'] and not b['problems']
assert b['cameras']==['Pursuit | FPV']
assert not any(r['outside']+r['static']+r['car_hits']+r['uncertified_cones'] for r in (a,b))
shared=[(i,int(1+(i-1)*2.5)) for i in range(1,1153,2)]
d={}
for key in ['eye','q','mm','shift_x','shift_y','s','nose']:
 d[key]=max(float(np.max(np.abs(np.array(A[i][key])-B[j][key]))) for i,j in shared)
assert len(shared)==576 and max(d.values())<.0001
out=dict(source_24=a['sha256'],source_60=b['sha256'],samples=len(shared),differences=d)
(where/'coincidence.json').write_text(json.dumps(out,indent=2))
sections=['# 低空追逐 · 一镜到底','',
'3840 × 1728 画幅，单段 48 秒。60 帧版只保留 Pursuit | FPV。相同物理时间的 576 组画面中，两个工程的相机位置、朝向、焦距、光轴偏移、赛车里程和 63 号车头位置一致。','',
'| 检查 | 60 帧版 | 24 帧版 |','|---|---:|---:|',
'| 正片帧数 | 2,880 | 1,152 |',
'| 灯数由 3 增至 4、5，最后全灭 | F1 / 26 / 66 / 121 | F1 / 11 / 27 / 49 |',
'| 每次超车的双车检查窗 | ±30 帧 | ±12 帧 |',
'| 并排后一帧领先 | F2582 | F1034 |',
'| 63 号压线 | F2821 | F1129 |']
def both(label,fun):sections.append('| '+label+' | '+' | '.join(fun(r)for r in (b,a))+' |')
both('驾驶舱、翼尖和轮胎等视线测试次数',lambda r:f"{r['static_rays']:,}")
both('静态遮挡 / 他车挡点 / 裁边',lambda r:f"{len(r['static'])} / {len(r['car_hits'])} / {len(r['outside'])}")
both('最小边距，含曝光端点',lambda r:f"{r['tightest_pixels'][0]:.2f} px")
both('相机离静态物体最近处',lambda r:f"{r['flight']['surface']['metres']:.3f} m")
both('所有喷雾包围盒的连续净空下界',lambda r:f"{min(x['spray'][0]for x in r['interval_bounds_m']):.3f} m")
both('13 车相对赛时的最大平面位移误差',lambda r:f"{r['all_car_timing_max_error_m'][0]*1000:.3f} mm")
both('并排前、并排、领先的前翼横差',lambda r:' / '.join(f"{v:+.3f}"for v in r['alignment']['delta_px'])+' px')
sections.extend(['','## 60 帧版的十二次超车','',
'每次超车，以两车同里程为中心，前后各半秒。表中边距取对手赛车在 61 个完整帧中的最小值。63 号全程也在画内。','',
'| 对手 | 并排帧 | 领先帧 | 同镜区间 | 对手最小边距 |','|---|---:|---:|---:|---:|'])
for car in b['duels']:
 n=car['nearest'];span=car['duel'];assert span['coverage']==61
 sections.append(f"| {car['name']} | {n} | {car['first_ahead']} | {n-30}–{n+30} | {span['edge_px'][0]:.1f} px |")
sections.extend(['','## 范围和限制','',
'前翼横差取两台车原始车架矩阵乘本地坐标 (0, 2.948, 0.125) 后的水平投影，正数表示 63 号前翼比 52 号更靠画面右侧。静态净空沿全部相机位置关键帧间的连续路径计算，误差不超过 0.005 m。','',
'检查读取 Blender 场景，无需渲染。边距计算覆盖车身和轮胎的网格顶点，静态遮挡另用包围球与视线复核。车间视线采用车身网格及轮胎包络。水雾为透明粒子，部分视线经过粒子，相机本身始终在所有喷雾包围盒之外。本项不衡量最终输出的降噪、压缩和运动模糊观感。','',
'[60 帧完整记录](pursuit-hfr-60fps-full.json) · [24 帧完整记录](pursuit-24fps-full.json) · [同赛时比对](coincidence.json)'])
(where/'核验摘要.md').write_text('\n'.join(sections)+'\n')
print(out)
