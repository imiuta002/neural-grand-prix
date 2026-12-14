"""One shared clock for picture, timing graphics and the continuous 3D race."""
from math import sin,cos,pi,atan2,radians,exp,tanh,hypot
from bisect import bisect_right
from route import angle,road,LENGTH
from functools import lru_cache
import json,os
FPS=24
SECONDS=60
H=12
# Immutable AA snapshot in column 7. The film has its own scoring and starting order.
FILM_RATING={'GPT-6.3':66.0}
entries=[
('Claude','52','ff6525','fff2d5','modern','Anthropic',64.8,'Claude Fable 5.2','Max · Default Fallback',51.0),
('Gemini','24','2044e8','a7faff','modern','Google',61.5,'Gemini 4 Neon','Xhigh',43.0),
('MiniMax','14','ec164c','ffbd40','modern','MiniMax',46.7,'MiniMax-M4','Max',38.0),
('Kimi','31','a9c8ef','0050ff','modern','Moonshot',46.6,'Kimi K3.1 Pro','Reasoning',35.0),
('Muse','09','0166be','43eaff','modern','Meta',43.7,'Muse Wonder','Max',32.0),
('Qwen','40','7935e7','f6d4ff','modern','Alibaba',42.8,'Qwen4 Max','Reasoning',29.0),
('GLM','54','b6f033','0a384a','modern','Z.ai',41.7,'GLM-5.4','Max',26.0),
('Grok','47','353940','f8f7f3','modern','xAI',35.4,'Grok 4.7','Xhigh',22.5),
('DeepSeek','41','1357ff','f6f9ff','modern','DeepSeek',32.4,'DeepSeek V4.1 Flash 1017','Max',20.0),
('GPT-5','05','111e40','ffbd34','modern','OpenAI',None,'GPT-5','',16.0),
('GPT-4','04','df1c17','fff8e1','classic','OpenAI',None,'GPT-4','',14.6),
('GPT-3','3','004836','ffe8aa','vintage','OpenAI',None,'GPT-3','',13.3),
('GPT-6.3','63','f6fbfa','15ffc5','hero','OpenAI',64.0,'GPT-6.3 Astra','Max',None)]
def spec(r):
    a,b,c,d,e,f,g,h,i,j=r
    return dict(name=a,number=b,color='#'+c,accent='#'+d,era=e,brand=f,
                score=FILM_RATING.get(a,g),aa_score=g,model=h,config=i,pass_s=j)
CARS=list(map(spec,entries))
PASS=[c['pass_s'] for c in CARS[:-1]]
def sat(x):return min(1.,max(0.,x))
def ramp(t,a,b):
    f=sat((t-a)/(b-a));return f*f*(3.-2.*f)
def blend(a,b,u):return a+(b-a)*u
def lerp(t,knots):
    if t<=knots[0][0]:return knots[0][1]
    for (ta,a),(tb,b) in zip(knots,knots[1:]):
        if t<tb:return blend(a,b,ramp(t,ta,tb))
    return knots[-1][1]
# Ramp the high speed photography on the victory shot, continuous through the line.
def clock(t):
    if t<=55.2:return t
    u=t-55.2
    return 55.2+.145*u+.855*(1-exp(-4.3*u))/4.3
_T=[10,12,14,16,17,18,20,22,23,25,27,29,31,34,35,36,38,40,41,44,46,48,49,50,52,55,59]
_V=[0,23,43,61,70,65,52,50,58,59,61,65,75,81,82,75,55,53,58,62,59,60,62,70,80,86,82]
# Integral of smoothstep on each interval
def mileage(t):
    d=0.
    for i,a in enumerate(_T[:-1]):
        if t<=a:break
        h=_T[i+1]-a;u=min((t-a)/h,1.)
        d+=h*(_V[i]*u+(_V[i+1]-_V[i])*(u**3-.5*u**4))
    return d
SCALE=(2700-2.948+104)/mileage(55)
def leader(t):return -104+SCALE*mileage(t)
def kph(t):return (leader(t+.01)-leader(t-.01))*180
# Overtaking envelope. Positions match all thirteen grid boxes at t=10.
times=[10]+list(reversed(PASS))+[56.5]
def advantage(t):
    if t<=10:return 0.
    i=min(len(times)-2,bisect_right(times,t)-1)
    a,b=times[i:i+2];u=(t-a)/(b-a)
    v0=0 if not i else 2/(b-times[i-1])
    v1=1/(b-a) if i+2==len(times) else 2/(times[i+2]-a)
    return 8*(i+u*u*(3-2*u)+u*(1-u)*(b-a)*(v0*(1-u)-v1*u))
LINE=[(0,-3),(10.6,-3),(12.85,-.45),(16.2,.1),(18.6,-3.65),(20,3.55),(22.4,-3.98),(24.4,-3.85),(26,4.42),(27.5,1.5),(29,3.86),(30.45,-1.5),(32,-3.58),(33.5,-2.9),(35,2.82),(36.4,2.5),(38,-3.5),(40.5,3.38),(42.0,-3.8),(43,-3.75),(45.6,2.22),(46.94,3.58),(48.,-2.45),(48.6,-2.12),(50.06,3.87),(51.2,4.25),(52.55,1.72),(54.1,-.65),(56.8,-1.3)]
# The first three cars stay on their grid side until the #63 clears them.
OPP=[(0,-.1),(210,-3.6),(338,2.85),(454,-2.95),(537,-1.5),(670,3.2),(771,2.6),(943,3.4),(1075,-2.9),(1310,-1.1),(1510,-2.9),(1670,2.8),(1810,-2.6),(1930,-1.4),(2060,3.8),(2170,2.3),(2290,.4),(2410,-2.5),(2640,-.8),(2760,1.)]
LANES=[-1.05,1.25,1.1,-1.08,.85,-1.1,-1.5,1.07,-1.3,3.25,-3.45,3.3]
def rounded_corner(x,w):
    """Positive part of x, with a C2 transition of half-width w."""
    if x<=-w:return 0.
    if x>=w:return x
    u=.5*(x/w+1.)
    return w*u**3*(2.-u)

def defend(t,side,hx,soften):
    # Smooth two hard stops in the lateral steering target. Let the blend
    # distance grow with lateral speed squared, as it does when braking.
    # At zero steering speed the grid and corner marks remain exact.
    speed=0.
    if soften:
        j=bisect_right(LINE,(t,100.))
        if 0<j<len(LINE):
            a,c=LINE[j-1];b,d=LINE[j]
            u=(t-a)/(b-a)
            speed=(d-c)*6*u*(1-u)/(b-a)
    across=hx*side
    target=3.48+.90*across
    turn=.35*rounded_corner(-across-2.8,.0085*speed**2)
    edge=rounded_corner(target-5.75,.026*(.90*speed)**2)
    return side*(target+turn-edge)

@lru_cache(65536)
def coords(i,t,soften=True):
    s=leader(t)
    if i==H:return s,lerp(t,LINE)
    at=PASS[i]; rel=advantage(t)-8*(H-i)
    # Grow separation as the pack stretches, with a stronger final drive on the straight.
    stretch=ramp(t,10,19)
    gap=rel*(1+.29*stretch)+stretch*3.65*tanh(rel*.32)
    if i==0:gap+=8.25*ramp(t,51,54.85)-4*ramp(t,44,46.5)*(1-ramp(t,48,50.5))
    elif t>49:gap+=10.5*ramp(t,49,55.15)
    si=s-gap
    grid=(-3 if i%2==0 else 3)
    normal=lerp(si,OPP)+.92*sin(i*1.57+.007*si)
    if i==0:normal=lerp(t,[(0,0),(44,0),(46,2.7),(47.7,.25),(49.2,.48),(51,-1.05),(53,-2.65),(55.3,1.25)])
    free=blend(grid,normal,ramp(t,10.5,16.1))
    f=1-ramp(abs(gap),6.1,14.5)
    if i>=9:f*=ramp(t,10,12.7)
    if i==0:f=ramp(t,49.3,50.45)*(1-ramp(t,51.5,53.5))
    ox=blend(free,LANES[i],f)
    if i<9:
        hx=lerp(t,LINE)
        side=1 if LANES[i]>0 else -1
        target=defend(t,side,hx,soften)
        ox=blend(ox,target,1-ramp(abs(gap),7.8,13.7))
    # At lights out the integrated throttle grows as dt³, but the field's
    # differential pace is quadratic. Engage that differential progressively,
    # so that no car rolls backwards even a fraction of a millimetre.
    if t<10.75:
        clutch=ramp(t,10.,10.75)
        si=blend(s+8*(H-i),si,clutch)
        ox=blend(grid,ox,clutch)
    return si,ox

@lru_cache(1)
def corner_exposures():
    # Include the neighbouring instants used to steer the wheels and lean
    # the chassis, even where the centre of the car itself hasn't moved.
    result={}
    for i in range(9):
        changed=set()
        for k in range(385,1297):
            t=k/FPS
            if any(abs(coords(i,t+d)[1]-coords(i,t+d,False)[1])>1.e-7
                   for d in (-.062,-.038,-.012,0.,.012,.038,.062)):
                changed.add(k)
        result[i]=frozenset(changed)
    return result
def position(i,tt):
    t=clock(tt)
    return road(*coords(i,t))
def heading(i,tt):
    if tt<=10.12:return 0.
    if tt<10.75:
        # The grid is straight. Use metre coordinates in double precision
        # while displacement is too small for the world-space float matrix.
        sa,xa=coords(i,tt-.012)
        sb,xb=coords(i,tt+.012)
        return ramp(tt,10.12,10.75)*atan2(xb-xa,sb-sa) if sb>sa else 0.
    a=position(i,tt-.012)
    b=position(i,tt+.012)
    return atan2(b[0]-a[0],b[1]-a[1])
def rank(t):
    return 13-sum(1 for at in PASS if at<=t)
if __name__=='__main__':
    os.makedirs('build',exist_ok=True)
    json.dump(CARS,open('assets/grid.json','w'),indent=2,ensure_ascii=False)
    for i,t in enumerate(PASS):print(CARS[i]['name'], t, 's=%.2f x=%.2f speed=%.1f'%(*coords(H,t),kph(t)), 'lane interval %.1f m'%abs(coords(i,t)[1]-coords(H,t)[1]))
