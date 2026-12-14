"""Five lights, thirteen cars, one lap. Diegetic 60 s cue sheet for Pole 63."""
import numpy as np
from sound_engine import ENGINES, engine, passby, run, shift
from sound_dsp import (CACHE, SR, blank, delay, ease, env, hp, idx, lp, noise, put,
                       rand, rng, room, save, shape, sine, summarize, time, unit, wander)
DUR=60
LAMPS=(6.3,7.,7.7,8.4,9.1)
PASSES=[
    (13.3,'GPT-3','heritage',1,.88,1.),
    (14.6,'GPT-4','classic',-1,.78,.97),
    (16.,'GPT-5','modern',1,.86,1.),
    (20.,'DeepSeek','modern',1,.9,.89),
    (22.5,'Grok','modern',1,.95,.91),
    (26.,'GLM','modern',1,.56,.91),
    (29.,'Qwen','modern',-1,1.02,.91),
    (32.,'Muse','modern',-1,1.,.98),
    (35.,'Kimi','modern',-1,.94,.99),
    (38.,'MiniMax','modern',1,.91,.86),
    (43.,'Gemini','modern',-1,.97,.89),
    (51.,'Claude','modern',1,1.07,.94),
]
TRACKSIDE=[(17.7,1,67.67),(40.5,-1,55.88)]


def switch(dst,at,v=1.,pan=0.,pitch=1.):
    for dt,amp in [(0,1.),(.0145,.31),(.047,.16)]:
        t=time(.107)
        y=.48*noise(t,235,1926)*np.exp(-241*t)
        y+=.73*noise(t,4197,11311)*np.exp(-491*t)
        for f,a in [(303,.6),(1088,.34),(1693,.31),(5570,.21)]:
            y+=sine(f*pitch*t)*a*np.exp(-t*rand(81.,164.))
        put(dst,y*env(t,.00041,.01),at+dt,v*amp,pan)


def lamp(dst,at,k):
    # Every bank lights with the same two contacts, but from another position.
    p=(k-2)*.19
    switch(dst,at,.34,p,1+.04*k)
    t=time(.41)
    f=1046.5023
    pitch=f*t-.083*np.exp(-161*t)
    y=(sine(pitch)+.31*sine(pitch*2.001)+.27*sine(pitch*.5)+.16*sine(3.43*pitch))
    y*=ease(0,.0022,t)*np.exp(-16.1*t)
    put(dst,y,at,.184,p)
    y=sine(t*64.-1.37*np.exp(-62.*t))+.41*noise(t,51,210)
    put(dst,y*env(t,.004,.05)*np.exp(-14*t),at+.003,.385,p*.4)


def heartbeat(dst,at,v):
    for dt,f,g in [(0.,55.,.83),(.158,78.,.45)]:
        t=time(.29)
        x=sine(f*t-.574*np.exp(-79*t))+.71*noise(t,48.,147.)
        x+=.25*noise(t,113.,327.)
        put(dst,x*env(t,.009,.04)*np.exp(-19.*t),at+dt,g*v)


def starter(dst):
    switch(dst,.062,.48,-.27)
    t=time(.657)
    phase=np.cumsum(65+44.*ease(0,.37,t)+.98*sine(12*t)+1.66*wander(t,81))/SR
    p=phase/7.
    torque=.61+.39*sine(p)
    y=sine(phase+.27*torque)+.53*sine(phase*5)+.37*sine(phase*9.03)
    y+=.44*noise(t,514,4821)+.51*noise(t,61,301)
    put(dst,y*torque*env(t,.026,.17),.13,.114,-.17)
    for i in range(6):
        k=.258+.332*(i/6)**.881
        shift(dst,k,-.23,.059+i*.006)
    shift(dst,.583,-.17,.258,True)


def backfire(dst,at,p,v):
    t=time(.211)
    phase=103*t-.53*np.exp(-t*209)
    y=sine(phase)+.75*noise(t,186,1348)+.54*noise(t,1622,9641)*np.exp(-91*t)
    put(dst,y*np.exp(-41*t)*env(t,.001,.03),at,v,p)


def rush(dst,at,d,v,direction,sub=True):
    """A wet aero wake, not a full engine pass. The two sides flutter differently."""
    t=time(d)
    u=(t/d-.46)*2
    for side in (-1.,1.):
        a=u+.067*side
        gust=np.exp(-21*a*a)+.37*np.exp(-6.8*(a-.37)**2)
        sweep=np.exp(-8*a*a)
        pan=.64*np.tanh(a*4.)*direction+.26*side
        y=.57*noise(t,81.,438.)+.14*noise(t,431.,3194.)+.12*noise(t,2114.,11020.)
        y*=gust*(1.+.256*wander(t,36))
        y+=noise(t,287,1315)*sweep*.221
        if sub:
            y+=noise(t,36,93)*sweep*.37
        put(dst,y*env(t,.042,.062),at-.46*d,v*.71,pan)


def pass_rival(dst,wake,at,car,kind,side,v,rev):
    # From the trailing camera: the losing car grows at the side of frame,
    # then falls back. The relative pass is slower than a trackside take.
    dur=2.82 if car=='Claude' else 1.76
    start=at-dur*.52
    t=time(dur)
    u=(t/dur-.52)*2
    horizontal=u*(22 if car=='Claude' else 18)
    distance=np.sqrt(3.6**2+horizontal**2)
    near=(3.6/distance)**.84
    rpm=rev*(.977+.047*u+.026*wander(t,3.))
    rpm*=1.-.032*horizontal/distance
    if car in ('Claude','Kimi','GPT-4','Qwen'):
        c=.58*dur
        rpm-=.131*ease(c,c+.063,t)*ease(c+.784,c+.177,t)
        shift(dst,start+c,.53*side,.096*v)
    gas=.73+.17*near+.071*wander(t,4.)
    y=engine(t,kind,rpm*ENGINES[kind][1],gas,gear=rand(.87,1.08),
             distance=1.-.86*near)
    pan=side*(.173+.384*near)-.08*u
    if car=='Qwen':
        pan=side*(.385+.421*near)
    elif car=='MiniMax':
        pan*=.54
    put(dst,y,start,env(t,.31,.48)*near*.302*v,pan)
    rush(wake,at+.044,1.05,v*.159,-side)
    if car=='Claude':
        # On the last pair the losing car is audible beside the camera
        # for longer, then vanishes behind the wake.
        d=3.71
        run(dst,'modern',46.52,d,[(0,.831,.82),(1.26,.904,.93),
                (2.63,.96,.97),(2.703,.778,.79),(3.65,.939,1.)],[2.63],
                [(0,.067),(1.26,.175),(3.18,.229),(3.71,.047)],[(0,.036),(1.87,.071),(2.71,.237),(3.56,.534)],attack=.31,release=.29)


def skid(dst,st,d,v,p=0.,slow=False):
    t=time(d)
    a=t/d
    for k in (-1.,1.):
        f=rand(717,1060)*(1.+.13*wander(t,14)+.135*ease(.62,.18,a))
        q=np.cumsum(f)/SR
        slip=unit(sine(q+.105*sine(.479*q))+.34*sine(2.017*q)+.31*sine(.5*q))
        air=.6*noise(t,416,2376)+.42*noise(t,2344,6711)
        y=air+.56*slip+.36*noise(t,183,863)
        y*=.78+.26*wander(t,59)+.19*wander(t,317)
        put(dst,y*env(t,.079,d*.49),st,v*.54,p+.208*k)


def kerb(dst,at,d,v,p):
    t=time(d)
    q=np.cumsum(71+15*t/d+1.78*wander(t,61))/SR
    x=.46*noise(t,72,269)+.61*noise(t,310,1435)+.131*noise(t,3276,8924)
    y=(x+.72*sine(q+.05*wander(t,382)))*(.52+.48*sine(q))**2
    put(dst,y*env(t,.018,.119),at,v,p)
    shift(dst,at,p,.4*v)


def trackside(dst,at,direction,speed):
    # Opponents enter the frame before and behind the camera car.
    for j,(offset,radius,level) in enumerate([(-.817,9.7,.109),(-.526,7.6,.177),
          (-.37,9.2,.136),(-.168,5.7,.217),(0.,4.55,.474),(.177,7.3,.268),
          (.315,6.1,.19),(.632,6.8,.147),(.799,9.2,.123)]):
        kind='hero' if j==4 else 'classic' if j==7 and at<20 else 'modern'
        passby(dst,kind,at+offset,level,direction,radius,speed*rand(.93,1.04),
               rand(.78,.967),before=1.39+offset,after=1.58-offset)


def grid(cars,action):
    starter(action)
    run(cars,'heritage',.469,2.23,[
            (0,.092,.18),(.156,.363,.94),(.406,.32,.48),(.57,.283,.31),
            (.77,.275,.27),(.853,.36,.8),(1.18,.711,1.),(1.44,.603,.21),
            (1.72,.472,.18),(1.944,.83,.96),(2.23,.781,.51)],[],
            [(0,.234),(.261,.403),(1.16,.321),(2.01,.351)],-.151,attack=.063,release=.213)
    for a in (1.94,1.999,2.127):
        backfire(action,a,-.29,.134)
    run(cars,'classic',2.395,2.32,[
            (0,.324,.25),(.092,.367,.84),(.276,.642,.97),(.407,.59,.531),
            (.694,.423,.221),(.897,.525,.94),(1.309,.878,.973),
            (1.59,.583,.251),(1.805,.496,.23),(2.17,.794,.96),(2.32,.74,.83)],
            [],.286,.196,release=.193)
    run(cars,'modern',4.41,1.86,[
            (0,.32,.32),(.211,.627,.972),(.356,.688,.41),(.58,.53,.23),
            (.813,.576,.85),(1.241,.786,1.),(1.81,.434,.14)],[],.306,-.24,release=.31)
    run(cars,'hero',5.839,3.68,[
            (0,.327,.28),(.18,.39,.63),(.41,.494,.89),(.66,.411,.27),
            (.951,.32,.22),(1.293,.51,.94),(1.598,.645,.91),(1.91,.526,.36),
            (2.137,.456,.42),(2.547,.599,.92),(2.76,.66,.91),(3.12,.648,.93),
            (3.221,.734,.91),(3.68,.722,.945)],[],
            [(0,.13),(.25,.365),(2.54,.308),(2.794,.159),(3.61,.219)],.034,release=.095)
    for k,st in enumerate(LAMPS):
        lamp(action,st,k)
    heartbeat(action,9.547,.86)
    for st,p in ((2.5,1),(4.5,-1),(6.,1)):
        rush(action,st,.624,.107,p)
    for k in range(4):
        start=5.9+rand(-.5,.4)
        d=9.5-start
        points=[(0,.28,.19),(.711,.46,.67),(1.443,.328,.318),(2.25,.49,.814),
                (2.929,.65,.816),(d,.726,.875)]
        run(cars,'modern',start,d,points,[],.081,(-1)**k*rand(.32,.89),.794,
            attack=.41,release=.117)


def race(cars,action):
    # A fractional redline map per shot. Throttle cuts occur over a few
    # tens of milliseconds, independently of the speed of the surrounding air.
    run(cars,'hero',9.981,6.729,[
        (0,.718,.93),(.197,.528,1.),(.488,.633,1.),(.803,.733,1.),
        (1.288,.974,1.),(1.348,.70,1.),(2.058,.985,1.),(2.12,.73,1.),
        (2.901,.984,1.),(2.976,.754,.98),(3.933,.995,1.),(4.009,.792,.99),
        (5.18,.996,1.),(5.244,.828,1.),(6.524,.994,1.),(6.715,.996,.88)],
        [1.288,2.058,2.901,3.933,5.18],
        [(0,.172),(.09,.422),(2.76,.373),(3.18,.284),(6.39,.317)],
        [(0,.0),(2.9,.0),(3.31,-.071),(4.63,.013),(5.99,-.126)],attack=.029,release=.171)
    switch(action,10.,.428)
    skid(action,10.029,.921,.108,-.24)
    rush(action,10.15,1.083,.152,1)
    rush(action,11.17,.701,.085,-1)
    # The first two cars join from either edge of the grid.
    for k in range(3):
        st=9.97+rand(.03,.097)
        run(cars,'heritage' if k==0 else 'modern',st,2.87,
            [(0,.59,.88),(.172,.432,.987),(1.402,.971,.964),
             (1.486,.656,.954),(2.293,.97,.983),(2.381,.717,.933),(2.87,.848,.97)],
            [1.402,2.293],.109,(-1)**k*rand(.53,.74),.42,attack=.09,release=.721)
    for at,direction,speed in TRACKSIDE:
        trackside(cars,at,direction,speed)
        rush(action,at+.03,1.38,.174,direction)
    run(cars,'hero',18.834,4.623,[
        (0,.779,.31),(.274,.717,.19),(.358,.89,.74),(.819,.839,.72),
        (1.486,.909,.97),(1.692,.868,.34),(1.934,.799,.24),(2.259,.781,.61),
        (2.831,.912,.965),(3.488,.99,1.),(3.556,.794,.934),(4.433,.923,.997)],
        [.298,3.488],[(0,.308),(1.13,.38),(2.381,.347),(4.108,.286),(4.59,.11)],
        [(0,-.074),(.78,-.29),(2.41,-.132),(3.696,-.33)],attack=.18,release=.34)
    run(cars,'hero',22.993,4.817,[
        (0,.922,.715),(.699,.887,.42),(1.289,.791,.44),(1.346,.958,.91),
        (1.962,.838,.71),(2.441,.872,.774),(3.225,.951,.955),(3.31,.823,.973),
        (4.274,.943,.975),(4.812,.995,.961)],
        [1.293,3.225],.192,[(0,-.31),(.7,.11),(2.187,.203),(2.435,-.423),(4.7,.064)],.68,attack=.27,release=.32)
    run(cars,'hero',27.363,11.848,[
        (0,.93,.99),(.347,.978,.983),(.409,.769,.985),(.979,.817,.99),
        (1.981,.989,1.),(2.048,.807,.998),(3.672,.994,1.),(3.737,.82,1.),
        (5.678,.991,.984),(5.744,.853,.99),(7.839,.981,1.),
        (8.464,.993,.928),(8.638,.955,.082),(8.804,.816,.11),
        (8.873,.96,.933),(8.997,.886,.16),(9.197,.766,.091),
        (9.276,.94,.917),(9.379,.854,.12),(9.63,.729,.092),(9.697,.919,.914),
        (9.884,.798,.246),(10.225,.764,.581),(10.758,.873,.914),
        (11.08,.928,.974),(11.37,.858,.379),(11.821,.763,.253)],
        [.347,1.981,3.672,5.678,8.812,9.196,9.631],
        [(0,.22),(.307,.36),(2.773,.319),(4.237,.279),(6.12,.348),
         (7.73,.28),(8.54,.342),(8.881,.471),(10.58,.344),(11.58,.284)],
        [(0,.091),(1.639,-.089),(3.33,.084),(4.603,.293),(6.495,.078),
         (7.631,.244),(8.729,.0),(10.621,-.135),(11.635,.32)],attack=.216,release=.217)
    run(cars,'hero',41.79,13.432,[
        (0,.74,.46),(.557,.808,.86),(1.682,.967,.984),(1.751,.83,.942),
        (2.779,.918,.965),(3.48,.988,1.),(3.554,.805,.93),
        (4.061,.812,.36),(4.33,.74,.118),(4.41,.94,.934),(4.549,.824,.277),
        (4.816,.719,.216),(4.9,.872,.883),(5.194,.77,.29),(5.893,.806,.85),
        (6.718,.856,.964),(7.516,.992,.99),(7.582,.773,.98),
        (8.557,.984,1.),(8.628,.812,1.),(9.305,.898,1.),
        (9.983,.998,1.),(10.05,.83,1.),(11.741,.998,.997),(11.806,.856,1.),
        (12.651,.93,1.),(13.259,.987,1.),(13.427,.98,.93)],
        [1.682,3.48,4.332,4.82,7.516,8.557,9.983,11.741],
        [(0,.254),(.245,.331),(1.147,.281),(2.559,.375),(4.106,.302),
         (4.43,.434),(5.55,.337),(6.512,.31),(7.661,.287),(8.87,.343),
         (9.558,.378),(11.57,.325),(12.748,.35),(13.393,.176)],
        [(0,.32),(1.21,.27),(3.149,-.101),(4.628,-.256),(5.691,.078),
         (6.531,-.146),(8.913,-.26),(9.637,-.317),(11.384,-.06),(13.144,.0)],
        attack=.245,release=.22)
    for st,car,kind,side,v,rev in PASSES:
        pass_rival(cars,action,st,car,kind,side,v,rev)
    for st,p,v,d in [(19.21,-.48,.107,.51),(20.824,.47,.093,.71),
                  (24.89,.26,.044,.79),(27.589,.412,.077,.47),
                  (36.022,-.28,.126,.937),(37.137,.52,.088,.66),
                  (46.061,.362,.122,.843),(47.28,-.49,.091,.47)]:
        skid(action,st,d,v,p)
    for at,p,d in [(19.737,.626,.28),(21.082,-.554,.34),(27.792,.61,.251),
                   (36.902,-.53,.274),(38.47,.471,.204),(46.917,.61,.316)]:
        kerb(action,at,d,.143,p)
    for st,p,v in [(19.231,-.327,.114),(20.594,.212,.082),(36.112,.173,.147),
            (36.343,.117,.104),(36.397,.129,.173),(36.69,-.081,.129),
            (37.088,-.341,.142),(46.181,-.227,.155),(46.272,-.25,.117),
            (46.791,.157,.134),(47.029,.139,.121)]:
        backfire(action,st,p,v)
    for at,d,v,s in [(16.52,.753,.083,1),(23.5,1.,.112,-1),(27.53,.781,.126,1),
                     (30.25,1.08,.111,1),(33.,.769,.096,-1),(36.,.715,.152,1),
                     (42.,.967,.114,-1),(49.36,1.17,.123,1),(51.043,1.54,.18,-1),
                     (54.996,1.293,.234,1)]:
        rush(action,at,d,v,s)
    # A pair of short, low-passed returns between the retaining walls.
    a,b=idx(32.91),idx(36.16)
    dry=cars[a:b].copy()
    y=env(time((b-a)/SR),.183,.214)
    returns=lp(delay(dry[:,::-1],.024),3517)*.227+lp(delay(dry,.052),2511)*.162
    returns+=lp(delay(dry[:,::-1],.088),1910)*.106
    cars[a:b]+=returns*y[:,None]


def finish(cars,action):
    # Stretch the pitch and wash into a low spectator-roar on the victory shot.
    run(cars,'hero',54.914,3.13,[
        (0,.976,.95),(.284,.971,.95),(.51,.665,.91),(.854,.433,.857),
        (1.245,.402,.856),(2.022,.353,.817),(2.57,.296,.763),(3.13,.275,.736)],
        [],[(0,.22),(.331,.252),(.965,.164),(2.13,.118),(3.129,.021)],
        [(.0,.034),(2.62,-.323)],.53,attack=.108,release=.51)
    # Small ticks of tyre pickup and glinting spray as the crowd opens up.
    for j in range(72):
        t=time(rand(.013,.08))
        f=rand(2512,9967)
        x=noise(t,max(628,f*.57),min(12151,f*1.36))
        x+=.48*sine(f*t*(1-.052*t/t[-1]))
        put(action,x*env(t,.001,.013)*np.exp(-5*t/t[-1]),
            55.093+rand(0.,2.241),rand(.012,.054),rand(-.96,.96))


def crowd(dst,st,d,vol,rise):
    t=time(d)
    swell=(.19+.81*ease(0.,rise,t))*env(t,.06,min(1.19,d*.41))
    for side in (-1.,1.):
        # Complementary vowel bands create the two stands. Individual voices
        # blend into their noise field before the slap from the grandstand roofs.
        cloud=.61*noise(t,193,541)+.54*noise(t,470,833)+.27*noise(t,891,1574)
        cloud+=.125*noise(t,1679,3740)+.06*noise(t,3663,7761)
        cloud*=1.+.103*wander(t,4)+.077*wander(t,21)
        put(dst,cloud*swell,st,vol*.69,.871*side)
    for j in range(int(39*d)):
        d1=rand(.39,1.24)
        z=time(d1)
        when=rand(0.,max(.01,d-d1))
        f=rand(194,573)*(1.+.214*sine(z*rand(.47,.967)+rand())+.05*wander(z,16.))
        m=np.cumsum(f)/SR
        pitch=sine(m)+.486*sine(2*m+.035)+.286*sine(3*m+.149)
        amp=vol*rand(.021,.084)*swell[idx(when)]
        put(dst,pitch*env(z,.143,d1*.57),st+when,amp,rand(-.95,.95))
    for j in range(round(96*d)):
        z=time(.089)
        t0=rand(0.,max(.1,d-.089))
        y=noise(z,821,5360)*np.exp(-z*95)
        put(dst,y*env(z,.001,.01),st+t0,vol*swell[idx(t0)]*rand(.021,.168),rand(-1.,1.))


def field(air):
    crowd(air,0.,9.61,.023,3.4)
    crowd(air,9.99,5.19,.052,.41)
    crowd(air,15.92,3.42,.028,.772)
    crowd(air,39.,3.28,.022,.807)
    crowd(air,52.71,6.348,.118,2.781)
    # A wet track alternates coarse grit with the upper wake of spray.
    t=time(48.41)
    power=shape(t,[(0,.076),(.27,.39),(1.,.63),(3.,.96),(6.48,.843),
         (6.771,.25),(7.728,.582),(8.78,.24),(9.162,.772),(12.91,.842),
         (13.247,.229),(17.391,.292),(17.673,.899),(20.58,.972),
         (24.972,1.04),(26.14,.8),(28.83,.68),(29.16,.226),(30.577,.51),
         (31.741,.28),(32.367,.813),(35.983,.927),(36.95,.765),
         (39.09,.694),(41.08,.946),(44.661,1.09),(45.11,.869),(47.67,.1)])
    for side in (-1.,1.):
        tire=noise(t,73,319)*.41+noise(t,341,1173)*.22
        tire+=.219*noise(t,1921,5784)+.141*noise(t,4610,13110)
        tire+=.273*noise(t,41,116)*(.63+.43*wander(t,13.))
        hiss=noise(t,1170,7370)*.22+noise(t,201,683)*.24
        tire*=1.+.271*wander(t,4.)+.101*wander(t,56.)
        tire+=hiss*(.31+.36*wander(t,17)+.22*sine(t*(4.+power)))
        put(air,tire*env(t,.21,1.24),9.97,.085*power,.921*side)
    for side in (-1.,1.):
        t=time(9.66)
        y=.47*noise(t,86,411)+.23*noise(t,1211,7439)+.09*noise(t,4901,12900)
        put(air,y*env(t,.11,.31),0,.021,.88*side)


def render():
    rng.bit_generator.state=np.random.default_rng(630003).bit_generator.state
    cars=blank(DUR)
    action=blank(DUR)
    air=blank(DUR)
    grid(cars,action)
    race(cars,action)
    finish(cars,action)
    field(air)
    cars=room(cars,.894,.093,114,3955,.014)
    action=room(action,.763,.114,223,4660,.014)
    air=room(air,1.86,.197,148,4193,.036)
    for name,x in [('engines',cars),('foley',action),('ambience',air)]:
        x=hp(x,36)
        save(CACHE/(name+'.wav'),x)
        summarize(name,x)


if __name__=='__main__':
    render()
