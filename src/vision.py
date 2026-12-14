"""Program selection in absolute, one-based film frames. Angles roll in sync.
The car closing on the orange chassis keeps the same leftward screen direction
through the two profile shots. Stay with its rival's axle for the whole pass.
"""
CUTS = (
    (2710, 1, '尾流追击'),
    (2752, 2, '迎面低飞'),
    (2787, 4, '63 号左后视镜'),
    (2810, 1, '轮对轮'),
    (2834, 4, '52 号前轴'),
    (2893, 3, '直道看台'),
    (2928, 2, '尾随冲线'),
    (2951, 3, '终点看台'),
)
ANGLED = ['feature', 'iso-air', 'iso-seat', 'iso-cam']
def feed(n):
    return next((camera for first,camera,_ in reversed(CUTS) if n>=first), 1) if n<=2983 else 1
def montage(n):
    # The standalone short cuts back for the Astra portrait.
    return feed(n) if n<2978 else 1
assert {feed(f) for f in range(2710,2984)} == {1,2,3,4}
assert all(feed(f)==4 for f in range(2834,2893))
