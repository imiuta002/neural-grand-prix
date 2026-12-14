# 《破风》 | Pole 63 原创配乐与声音设计

音频工程与画面共用 60 秒计时。整数秒切点落在音频采样点上。立体声母带每声道 2,880,000 个采样点，48 kHz，24 位 PCM。

## 文件

- `build/audio/mix.wav` 用于影片配音，无需再次做响度归一化。
- `build/audio/music.wav` 是音乐分轨，含乐队、电子层和打击乐。
- `build/audio/sfx.wav` 是场景分轨，含赛车、起步灯、风雨、轮胎和看台。
- 两条分轨从零秒等增益相加可还原母带。它们已应用共享的后级增益。
- `build/audio/mix-report.json` 记录样本数、散列值、EBU 积分响度、真峰值、声道相关性、分轨相加误差、AAC 往返结果和每镜电平。

## 听点

6.3 秒首灯点亮，之后每 0.7 秒一盏。9.5 秒乐队收住，心跳后 10 秒发车。13.3 秒至 51 秒共十二次超车。两次路旁镜头在 17.7 秒、40.5 秒听到方向相反的掠过声。48 秒进入最后对峙，51 秒拉开，55 秒过线时开头的 F 小调动机转向 F 大调，随后转速拉长，露出观众席的声音。

## 离线重建

在 `Pole63` 根目录运行。需要 Python、NumPy、SciPy、SoundFile，以及 PATH 上可用的 FFmpeg。也可用环境变量 `FFMPEG` 指定 FFmpeg 可执行文件。制作时使用 Python 3.12.14、NumPy 2.5.5、SciPy 1.18.1、SoundFile 0.14.0、FFmpeg 6.0。

```sh
python src/sound.py
python src/sound.py --cues
python src/sound.py --verify
```

第一条命令从乐谱和单音乐器库渲染所有分组与母带。第二条把超车时间和声像对照 `race.py`、`camera.py`。第三条检查已有 WAV 和 AAC 往返。保留 `build/audio/cache` 后可用 `python src/sound.py --remix` 重做终混。完整重建不需要缓存或联网。

## 制作方法

`sound_engine.py` 用曲轴时钟生成分缸点火脉冲，经两组排气管谐振，再叠加进气、传动、涡轮和电驱层。路旁镜头根据声源到左右声道的传播距离计算多普勒频移和回声。`sound_foley.py` 编排转速、换挡间隙、排气回火、灯组触点、湿地胎噪和观众。所有赛车与现场音效由程序合成，属于影片声音设计。

`sound_score.py` 用手写乐谱组织铜管、弦乐、模拟合成器、低音和打击乐。乐器单音来自 [Versilian Studios 的 VSCO 2 Community Edition](https://versilian-studios.com/vsco-community/)，按 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) 发布。Sam Gossner 与 Simon Dalzell 录音，Elan Hickler / Soundemote 剪辑。所选单音在本地截取、合并为单声道、归一化并压缩为 FLAC。原始仓库和版本、每个样本的路径与哈希见 [sample-sources.json](sample-sources.json)，许可全文见 [VSCO2-LICENSE.txt](VSCO2-LICENSE.txt)。

`sound_dsp.py` 实现滤波、空间反射、增益包络和前瞻限幅。`sound.py` 负责按摄影机切换调整听感、给引擎留出中频、做总线增益与成片检验。
