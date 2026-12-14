"""Close-focus detail for the physical macro photography unit only."""
import bpy,math
from math import pi,cos,sin
from cars import Fabricate,palette,signed,rotate_x
from race import CARS
def finish(f,name,index,start,end):
    p=bpy.context.scene.objects[CARS[index]['name']+' | chassis rig']
    ob=f.bake('Macro kit | '+name,p)
    for k,v in [(1,True),(start,False),(end+1,True)]:
        ob.hide_render=v;ob.keyframe_insert('hide_render',frame=k)
        ob.hide_viewport=v;ob.keyframe_insert('hide_viewport',frame=k)
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='CONSTANT'
    return ob
def make():
    f=Fabricate(palette(CARS[10]))
    def ring(r,u):
        x=r*.203*signed(sin(u),.78);y=.195+r*.412*signed(cos(u),.78)
        z=.524-.027*(y-.14)+.04*((y-.175)/.415)**2
        h=.575+.019*cos(2*u)-.006
        w=max(0,min(1,(r-.84)/.16))
        return x,y,z+(h-z)*w*w
    def band(r):return [ring(r,i*2*pi/112) for i in range(112)]
    f.grid([band(r) for r in (.001,.15,.31,.45,.58,.72,.81,.84,.88,.92,.96,1.)],'carbon',True)
    f.tube(band(.885)+[ring(.885,0)],.0038,'dark',8)
    # Weather-sealed inference module at the bottom of an unoccupied cockpit.
    f.box((0,.129,.536),(.233,.318,.032),'dark')
    f.box((0,.129,.551),(.222,.303,.010),'silver')
    f.box((0,.129,.555),(.213,.294,.009),'carbon')
    f.box((0,.139,.560),(.141,.129,.005),'panel')
    f.word('@openai',(0,.157,.5635),.114,.035,'sponsor',dx=(1,0,0),dz=(0,1,0),slant=0,step=None)
    f.word('GPT-4',(0,.113,.5638),.091,.024,'white',dx=(1,0,0),dz=(0,1,0),slant=.14)
    for j in range(23):
        y=.014+j*.01065
        for s in (-1,1):
            f.box((s*.086,y,.5615),(.024,.0048,.006),'dark')
            f.box((s*.086,y+.0021,.5642),(.022,.0007,.0012),'silver')
    for x in (-.093,.093):
        for y in (-.003,.265):
            f.rod((x,y,.559),(x,y,.565),.0075,'silver',16)
            f.rod((x,y,.565),(x,y,.5654),.0035,'zero',6)
    for j in range(9):f.box(((j-4)*.012,.245,.561),(.007,.004,.003),'red' if j>6 else 'glow')
    for side in (-1,1):
        for idx in range(4):
            x=side*(.056+.016*idx)
            f.tube([(x,.282,.539),(x,.311,.545),(x*.73,.335,.541),(x*.71,.451,.552),(x*.84,.494,.553)],.0061,'ruby' if idx==1 else 'dark',12)
        f.tube([(side*.131,-.035,.547),(side*.153,.052,.543),(side*.169,.177,.536),(side*.165,.281,.54),(side*.125,.414,.546)],.013,'panel',14)
    finish(f,'GPT-4 • compute bay',10,143,187)
    f=Fabricate(palette(CARS[11]))
    for s in (-1,1):
        for j in range(4):
            y=-.702-.145*j
            def lip(r,h):
                return [(s*.101+r*cos(t)+s*h*.18,y+r*sin(t),.592+h-s*.18*r*cos(t)) for t in (i*2*pi/72 for i in range(72))]
            f.grid([lip(r,h) for r,h in [(.041,.159),(.0424,.163),(.0423,.165),(.0413,.166),(.0387,.166),(.0367,.165),(.034,.16345)]],'chrome',True)
            f.grid([lip(r,h) for r,h in [(.034,.16345),(.032,.16342),(.029,.16341)]],'dark',True)
            f.quad(lip(.029,.16341),'zero')
            for k in range(-7,8):
                y0=.00372*k;l=math.sqrt(.029**2-y0*y0)
                def point(t):return (s*.101+.164*.18*s+t,y+y0,.756-s*.18*t)
                f.rod(point(-l),point(l),.00035,'dark',5)
    finish(f,'GPT-3 • rolled lips',11,61,94)
    f=Fabricate(palette(CARS[9]))
    x=-(.996-.313*.5)
    def stud(r,angle,dx,d,rad,key,n=12):
        a=1.762+r*cos(angle);z=.36+r*sin(angle)
        f.rod((x-dx,a,z),(x-dx-d,a,z),rad,key,n)
    for j in range(36):
        for v in range(3):
            stud(.121+.021*v,(j+v*.24)*pi/18,.09548,.0015,.0045,'zero')
        stud(.2292,j*pi/18,.153,.003,.0019,'gold')
    for j in range(10):
        a=(j+.5)*pi/5
        stud(.051,a,.155,.004,.0048,'silver',12)
        stud(.051,a,.159,.0004,.00245,'black',6)
        stud(.191,a,.073,.003,.0047,'bronze',10)
    for h in (.113,.132,.152,.168):
        points=[(x-.0972,1.762+h*cos(a),.36+h*sin(a)) for a in (i*pi/90 for i in range(181))]
        f.tube(points,.00061,'dark',5)
    for j in range(10):
        a=(j+.5)*pi/5
        f.tube([(x-.095,1.762+r*cos(a+.26*r),.36+r*sin(a+.26*r)) for r in [.13,.15,.172]],.0014,'bronze',6)
    for s in [-1,1]:
        for j in range(12):
            a=.78+j*.027+(pi if s==1 else 0)
            f.rod((x-.151,1.762+.262*cos(a),.36+.262*sin(a)),(x-.152,1.762+.278*cos(a),.36+.278*sin(a)),.001,'hi',6)
    finish(f,'GPT-5 • drilled disc',9,224,281)
