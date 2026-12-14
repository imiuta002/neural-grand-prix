# 自由机位

在本机浏览器中打开 `build/trackview/自由机位.html`。页面自带 13 辆赛车、2.7 公里赛道、原始姿态数据和 48 秒的《破风》混音。浏览器需要支持 WebGL 2 和 DecompressionStream。

- 数字键 1 至 6 选择追尾、侧跟、车载、低空、看台和俯视。画面上拖动可环绕，滚轮或双指可调焦，双击复位。
- A 和 D 选择跟随车辆，空格播放或暂停，左右方向键逐帧，按住 Shift 则每次移动一秒。方括号键切换超车节点。
- P 保存 3840 × 1728 无界面照片，H 切换仪表，L 循环，F 全屏，M 静音。
- 入口片段 `#f2581` 指定穿越机时钟帧数，`#63/2/f2581` 还指定车号和镜位。
- 父页面可向窗口发送 `{type:'ngp-pause'}` 或 `{type:'ngp-cue',hash:'f2581'}`。页面准备好时 document.body.dataset.state 为 ready，frame、car 和 camera 对应画面帧、车号与镜位。

## 数据与重建

所有输入来自同一工程。extract.py 读取决赛场景的赛道与天光，poses.py 读取 60 Hz 穿越机母版的车身和轮组动画，wake.py 读取飞沫、火花、制动热量和发光强度。prepare.py 处理车库网格和赛道表面，build.py 打包 HTML。页面使用 WebGL 实时计算镜头、光照、雨地倒影和轮下阴影，材质与离线影片有差别。

在项目根目录执行以下命令，若只修改了 JS、着色器或 CSS，则从 build.py 开始。

```zsh

BL=build/Blender.app/Contents/MacOS/Blender
mkdir -p build/trackview
"$BL" -b --factory-startup -Y build/final-lap.blend --python-exit-code 3 -P showcase/trackview/extract.py
"$BL" -b --factory-startup -Y build/pursuit-hfr.blend --python-exit-code 3 -P showcase/trackview/poses.py
"$BL" -b --factory-startup -Y build/pursuit-hfr.blend --python-exit-code 3 -P showcase/trackview/wake.py
ffmpeg -v error -nostdin -y -i build/pursuit-audio/mix.wav -c:a aac -b:a 192k -movflags faststart build/trackview/score.m4a
python -B showcase/trackview/prepare.py
python -B showcase/trackview/build.py
python -B showcase/trackview/verify.py
python -B showcase/trackview/test.py
python -B showcase/trackview/lap.py
```

## 验证

verify.py 从 13 辆车的 6 个预设机位采样，验证 12 处并排与超车帧，检查播放、暂停、全屏及 PNG 导出尺寸。test.py 覆盖 320 到 1440 像素的窗口、键盘操作与拖动。lap.py 实际播放完整一圈，检查帧序和最终名次。
