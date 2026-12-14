"""Two spectator cameras for NEURAL GRAND PRIX, show frames 945–998 and 2324–2395.

Call setup(scene) once when building the shot, then sample pose(scene, n) on the
existing timeline including shutter handles. The cameras use baked car rigs so
steering corrections and the original timing survive unchanged.
"""
from math import sin, cos, pi, exp, radians, tau
from dataclasses import dataclass
import json

import bpy
from mathutils import Vector, Euler
from route import road, angle

_Z = Vector((0.0, 0.0, 1.0))
_GROUP = 'NGP R2 | Spectator banks'


@dataclass(frozen=True)
class _Seat:
    name: str
    first: int
    last: int
    s: float
    offset: float
    height: float
    rival: str

    @property
    def origin(self):
        return road(self.s, self.offset, self.height)

    @property
    def axes(self):
        a = angle(self.s)
        tangent = Vector((sin(a), cos(a), 0.0))
        inward = Vector((cos(a), -sin(a), 0.0))
        if self.offset > 0:
            inward.negate()
        return tangent, inward, _Z


_LOW = _Seat('T1 | Front rail', 945, 998, 210.75, -14.2, 7.35, 'DeepSeek')
_HIGH = _Seat('S bend | Upper deck', 2324, 2395, 1707.25, 25.0, 16.77, 'Gemini')


def _rig(scene, name, n):
    ob = scene.objects[name + ' | chassis rig']
    channels = ob.animation_data.action.fcurves
    return Vector(tuple(channels.find('location', index=i).evaluate(n) for i in range(3)))


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def pose(scene, n):
    """Return world location, WXYZ orientation and five optical parameters."""
    if _LOW.first - .5 <= n <= _LOW.last + .5:
        shot = _LOW
    elif _HIGH.first - .5 <= n <= _HIGH.last + .5:
        shot = _HIGH
    else:
        raise ValueError(f'No spectator shot for show frame {n}')
    t = (n - shot.first) / 24.0
    if shot is _LOW:
        # A shoulder-mounted camera outside turn one, aiming over the rail.
        # Open up during the pass, then let the group disappear into the bend.
        u = n - 967.35
        bank = exp(-((u + 1.) / 7.1) ** 2)
        r = .315 + .072 * bank
        mm = 21.68 + 75.17 * (1.0 - exp(-(u / 16.3) ** 2))
        roll = 1.18 + 2.62 * bank + .41 * sin(4.2*t) - .83 * _smooth(u / 12.)
        fstop = 3.2 + .65 * bank
        dx = -.033 + .022 * bank + .008 * sin(8.1*t)
        dy = -.023 - .031 * exp(-((n - 963.4)/5.7)**2)
        shake = .00073
    else:
        # Long zoom from the raised bank on the opposite side. Both cars stay
        # readable as the blue car turns away and the 63 closes on the exit.
        u = n - 2362.2
        bank = exp(-((u + 1.3) / 12.4) ** 2)
        r = .455 - .018 * sin(2.32*t)
        roll = -.21 - .95 * bank + .25 * sin(3.7*t)
        fstop = 5.0 + 1.2 * _smooth((u-7.) / 17.) + 3.6 * _smooth((-u-19.) / 17.)
        dx = -.012 + .011 * sin(3.4*t)
        dy = -.025 + .013 * exp(-((n - 2352.6)/8.3)**2)
        shake = .00024
    # Locked pivot. Blend sight-lines on the unit sphere, not world positions.
    # The focus pull favours the white car even when the rival is much closer.
    eye = shot.origin
    hero = _rig(scene, 'GPT-6.3', n) - eye + .42 * _Z
    next_car = _rig(scene, shot.rival, n) - eye + .42 * _Z
    direction = hero.normalized().lerp(next_car.normalized(), r).normalized()
    distance = hero.lerp(next_car, .36).dot(direction)
    if shot is _HIGH:
        mm = distance * (1.855 - .251 * exp(-((n - 2350.7) / 9.)**2)
                         + .575 * _smooth((u - 4.) / 23.))
    # Slight shoulder/body drift with an independently damped pan head.
    tilt = Euler((shake * (sin(10.7*t) + .29*sin(29.2*t)),
                  shake * (.84*cos(13.8*t) + .33*sin(22.7*t)),
                  radians(roll) + .00068*sin(15.2*t))).to_quaternion()
    q = direction.to_track_quat('-Z', 'Y') @ tilt
    return tuple(eye), tuple(q), [mm, distance, fstop, dx, dy]



def shutter(n):
    """Exposure length in frames. Keep the printed sidewalls crisp at peak pan."""
    if _LOW.first - .5 <= n <= _LOW.last + .5:
        return .32 - .192 * exp(-((n - 967.5) / 6.4) ** 2)
    if _HIGH.first - .5 <= n <= _HIGH.last + .5:
        return .32 - .134 * exp(-((n - 2362.7) / 9.8) ** 2)
    return .32

# Small, local foreground set. Colours are scene linear. The spectator's phone
# is a physical object with a luminous finder, not a screen-space graphic.
_PALETTE = {
    #                 colour                         roughness, metal, emission
    'wine':           ((.235, .024, .012),            .57, .02, .06),
    'coal':           ((.009, .014, .021),           .71, .02, 0.),
    'nylon':          ((.018, .031, .052),           .39, .06, 0.),
    'lining':         ((.044, .076, .103),           .53, .04, 0.),
    'hair':           ((.018, .010, .008),           .74, .01, 0.),
    'skin':           ((.43, .172, .091),            .63, .0, .11),
    'nail':           ((.55, .27, .16),              .51, .0, .1),
    'grip':           ((.008, .011, .017),           .32, .15, 0.),
    'brushed':        ((.28, .34, .36),              .26, .78, 0.),
    'black metal':    ((.036, .054, .077),           .32, .71, 0.),
    'flame':          ((.61, .096, .018),            .56, .03, .07),
    'indigo':         ((.035, .094, .24),            .64, .02, .05),
    'fir':            ((.016, .138, .14),            .56, .05, .05),
    'ochre':          ((.57, .32, .027),             .49, .02, .05),
    'cherry':         ((.46, .024, .018),            .57, .02, .06),
    'ivory':          ((.56, .55, .45),              .72, .0, .05),
    'mint':           ((.048, .62, .47),             .49, .0, .09),
    'screen':         ((.026, .049, .084),           .32, .09, .98),
    'display sky':    ((.23, .41, .62),              .36, .0, .84),
    'display strip':  ((.061, .099, .18),            .39, .0, .84),
    'display track':  ((.19, .26, .33),              .42, .0, .65),
    'display car':    ((.29, .89, .78),              .44, .0, 1.65),
    'display blue':   ((.026, .134, .98),            .44, .0, 1.1),
    'display white':  ((.72, .87, 1.),               .44, .0, 1.4),
    'record':         ((1., .014, .008),             .44, .0, 2.1),
}


def _material(key):
    name = 'NGP R2 | Terrace | ' + key
    m = bpy.data.materials.get(name)
    if m:
        return m
    rgb, rough, metal, glow = _PALETTE[key]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*rgb, 1.)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    if glow:
        bsdf.inputs['Emission Color'].default_value = (*rgb, 1.)
        bsdf.inputs['Emission Strength'].default_value = glow
        m.cycles.emission_sampling = 'NONE'
    return m


def _gates(ob, shot):
    # Keep the foreground out of every other shot, including its shutter handles.
    for f, hidden in ((1., True), (shot.first - .5, False), (shot.last + .5, True)):
        for key in ('hide_viewport', 'hide_render'):
            setattr(ob, key, hidden)
            ob.keyframe_insert(data_path=key, frame=f)
    for fc in ob.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation = 'CONSTANT'


class _Mesh:
    """A spectator and their equipment share a single animated pivot."""
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.ids = []
        self.smooth = []
        self.keys = {}

    def face(self, ids, key, soft=False):
        self.faces.append(ids)
        self.ids.append(self.keys.setdefault(key, len(self.keys)))
        self.smooth.append(soft)

    def panel(self, pts, key):
        base = len(self.vertices)
        self.vertices.extend(pts)
        self.face(tuple(range(base, base+len(pts))), key)

    def bands(self, loops, key, ends=True, soft=True):
        count = len(loops[0])
        first = len(self.vertices)
        for j, ring in enumerate(loops):
            start = len(self.vertices)
            self.vertices.extend(ring)
            if j:
                for i in range(count):
                    a = start+i
                    b = start+(i+1) % count
                    self.face((a-count, b-count, b, a), key, soft)
        if ends:
            self.face(tuple(range(first+count-1, first-1, -1)), key)
            self.face(tuple(range(start, start+count)), key)

    def spin(self, origin, basis, profile, key, count=16):
        x, y, up = basis
        circle = [(cos(tau*j/count), sin(tau*j/count)) for j in range(count)]
        self.bands([[origin+up*h+x*(u*a)+y*(v*b) for u, v in circle]
                    for h, a, b in profile], key)

    def ball(self, c, axes, radii, key, segments=16):
        a, b, z = radii
        self.spin(c, axes, [
            (z*sin(t), a*cos(t), b*cos(t))
            for t in (-1.52, -1.28, -.92, -.54, -.23, .12, .43, .79, 1.11, 1.37, 1.52)
        ], key, segments)

    def rod(self, a, b, radius, key, tip=None, count=12):
        up = (b-a).normalized()
        seed = _Z if abs(up.z) < .95 else Vector((1., 0., 0.))
        x = up.cross(seed).normalized()
        y = up.cross(x)
        r = radius if tip is None else tip
        self.spin(a, (x, y, up), [(0., radius, radius), ((b-a).length, r, r)], key, count)

    def finish(self, group, shot, title, pivot, follow=None):
        tag = shot.name + ' | ' + title
        mesh = bpy.data.meshes.new(tag)
        mesh.from_pydata([p-pivot for p in self.vertices], [], self.faces)
        for key in self.keys:
            mesh.materials.append(_material(key))
        mesh.polygons.foreach_set('material_index', self.ids)
        mesh.polygons.foreach_set('use_smooth', self.smooth)
        mesh.update()
        ob = bpy.data.objects.new(tag, mesh)
        group.objects.link(ob)
        ob.location = pivot
        _gates(ob, shot)
        if follow:
            # Torso pans with the field. No face ever turns to the lens.
            for f, turn in follow:
                ob.rotation_euler.z = radians(turn)
                ob.keyframe_insert(data_path='rotation_euler', index=2, frame=f)
        ob['shot_first'] = shot.first
        ob['shot_last'] = shot.last
        return ob


def _point(shot, t, inward, z):
    tangent, normal, vertical = shot.axes
    return shot.origin + tangent*t + normal*inward + vertical*z


def _portrait(mesh, crown, forward, coat, cap, phones, trim):
    """Draw the reverse of a jacket, six-panel cap and hearing protection."""
    y = forward.normalized()
    x = y.cross(_Z)
    d = (x, y, _Z)
    p = crown - .139*_Z
    def at(i, j, k):
        return p + i*x + j*y + k*_Z
    mesh.spin(p, d, [(-.91,.179,.117), (-.69,.199,.147), (-.39,.205,.136),
                     (-.244,.225,.144), (-.19,.212,.119), (-.139,.146,.091),
                     (-.121,.098,.084)], coat, 20)
    mesh.spin(at(0,-.032,-.165), d, [(-.06,.135,.119), (-.029,.16,.137),
              (.005,.158,.136), (.025,.115,.114), (.031,.095,.088)], 'lining')
    mesh.rod(at(0.,0.,-.154), at(0.,0.,-.059), .064, 'skin')
    mesh.ball(at(0,.022,-.006), d, (.093,.107,.127), 'skin')
    mesh.ball(at(0,-.021,.002), d, (.097,.101,.126), 'hair')
    # A soft bill, shaded underside and stitched back strap.
    mesh.spin(p, d, [(.008,.102,.125), (.022,.104,.128), (.055,.101,.125),
                    (.085,.092,.111), (.109,.073,.085), (.127,.043,.051),
                    (.134,.012,.013)], cap, 24)
    mesh.spin(p, d, [(.011,.103,.127), (.017,.105,.129)], trim, 24)
    mesh.ball(at(0.,.129,.025), d, (.096,.078,.0075), cap)
    mesh.ball(at(0.,0.,.134), d, (.011,.011,.005), trim)
    mesh.ball(at(0.,-.127,.033), d, (.035,.004,.012), 'coal')
    mesh.rod(at(-.04,-.128,.027), at(.04,-.128,.027), .004, trim)
    for j in range(6):
        u = pi*j/3.
        last = None
        for i in range(8):
            t = .063 + .208*i
            q = at(.104*cos(t)*cos(u), .128*cos(t)*sin(u), .021+.114*sin(t))
            if last is not None:
                mesh.rod(last, q, .0013, 'lining' if cap == 'nylon' else cap, count=5)
            last = q
    if phones:
        for sign in (-1,1):
            a = at(.105*sign, -.009, -.005)
            mesh.ball(a, d, (.029,.055,.073), 'grip')
            mesh.ball(a+x*(.018*sign), d, (.027,.053,.068), trim)
            mesh.ball(a+x*(.034*sign), d, (.013,.043,.052), 'black metal')
            mesh.rod(a+x*(.032*sign)-_Z*.021, a+x*(.032*sign)+_Z*.056, .005, 'brushed')
        last = None
        for j in range(17):
            u = .08+2.98*j/16.
            cur = at(.125*cos(u),-.022,.020+.126*sin(u))
            if last is not None:
                mesh.rod(last,cur,.013,'grip')
            last=cur
    return p, d


def _phone(mesh, eye, centre, wearer, basis, coat, blue=False):
    # Landscape handset cradled by both hands, seen over the shoulder.
    x1, y1, z1 = basis
    front = (centre-eye).normalized()
    right = front.cross(_Z).normalized()
    up = right.cross(front)
    x = (right + .071*up).normalized()
    z = x.cross(front)
    v = (x, front, z)
    def p(i,j,k):
        return centre+x*i+front*j+z*k
    def rim(width, height, radius, y):
        pts=[]
        for j in range(4):
            a = width*.5-radius
            b = height*.5-radius
            for k in range(6):
                angle = (j+k*.2)*pi*.5
                pts.append(p((a if j in (0,3) else -a)+radius*cos(angle), y,
                             (b if j < 2 else -b)+radius*sin(angle)))
        return pts
    mesh.bands([rim(.156,.076,.011,-.006),rim(.159,.079,.011,-.004),
                rim(.159,.079,.011,.005),rim(.156,.076,.011,.007)], 'grip')
    mesh.panel(rim(.15,.069,.009,-.0067), 'screen')
    def panel(points, color, layer=1):
        mesh.panel([p(i,-.0069-.00007*layer,j) for i,j in points],color)
    def tile(i,j,w,h,c,layer):
        panel([(i-w,j-h),(i+w,j-h),(i+w,j+h),(i-w,j+h)],c,layer)
    tile(-.003,0.,.056,.032,'display track',1)
    tile(-.003,.023,.056,.009,'display sky',2)
    panel([(-.059,-.016),(.023,.02),(.052,.02),(.052,.013),
           (.0,-.032),(-.059,-.032)],'display strip',3)
    panel([(-.059,-.016),(.023,.02),(.027,.02),(-.059,-.019)],'display white',4)
    for i,j,color in [(.012,.006,'display blue' if blue else 'display car'),
                      (-.012,-.007,'display car' if blue else 'display blue')]:
        tile(i,j,.012,.0035,color,5)
        tile(i-.005,j-.003,.009,.0025,color,5)
        tile(i+.004,j+.003,.006,.0025,'display white',5)
    mesh.rod(p(.063,-.007,0.),p(.063,-.0075,0.),.008,'display white',count=20)
    mesh.rod(p(.063,-.0076,0.),p(.063,-.008,0.),.0066,'record',count=20)
    tile(-.049,.026,.006,.002,'record',5)
    for k in (-1,1):
        mesh.ball(p(.063,-.007,.019*k),v,(.002,.00045,.002),'display white')
        palm = p(k*.082,.014,-.01)
        wrist = p(k*.099,-.006,-.087)
        shoulder = wearer + x1*(k*.178) - z1*.206
        elbow = wrist.lerp(shoulder, .48) + x1*(.024*k) - z1*.105
        mesh.rod(shoulder,elbow,.069,coat,.053)
        mesh.ball(elbow,basis,(.056,.059,.059),coat)
        mesh.rod(elbow,wrist,.054,coat,.039)
        mesh.rod(wrist-z*.02,wrist+z*.009,.038,'nylon',.035)
        mesh.rod(wrist+z*.01,palm,.028,'skin',.024)
        mesh.ball(palm,v,(.024,.023,.046),'skin')
        for i in range(4):
            d = .023-i*.017
            a=p(k*(.094-.001*i),.008,d)
            b=p(k*(.081-.0005*i),-.003,d+.005)
            c=p(k*(.076-.0003*i),-.012,d+.004)
            mesh.rod(a,b,.009,'skin',.008)
            mesh.rod(b,c,.008,'skin',.007)
            mesh.ball(c,v,(.0065,.0065,.007),'skin',10)
            mesh.ball(c-front*.005,v,(.004,.002,.005),'nail',10)
        mesh.rod(p(k*.085,-.001,-.03),p(k*.058,-.012,-.027),.011,'skin',.008)


def _binoculars(m, face, axes, coat):
    """Two offset, rubber-armoured barrels and hands against a rain shell."""
    x, y, z = axes
    v = (y-.23*z).normalized()
    up = x.cross(v)
    centre = face+.003*z+.122*y
    roll = (x,v,up)
    m.rod(centre+.063*v-.061*x, centre+.063*v+.061*x,.012,'black metal')
    m.rod(centre+.035*v, centre+.10*v,.015,'brushed')
    m.rod(centre+.045*v, centre+.073*v,.019,'grip')
    for k in (-1,1):
        a = centre+.033*k*x
        b = centre+.054*k*x+.066*v
        m.rod(a-.008*v, a+.029*v, .021,'grip',.018)
        m.rod(a+.023*v, a+.026*v,.019,'brushed')
        m.rod(a+.029*v,b,.018,'black metal',.035)
        m.rod(b,b+.065*v,.035,'lining',.038)
        m.rod(b+.061*v,b+.123*v,.034,'grip',.043)
        m.rod(b+.085*v,b+.093*v,.04,'ochre')
        m.rod(b+.115*v,b+.125*v,.044,'coal')
        m.rod(b+.124*v,b+.127*v,.038,'black metal')
        palm=b+.038*k*x-.028*up
        wrist=palm-.079*up-.024*v
        elbow=wrist-.227*z+.098*y+.085*k*x
        shoulder=face+.184*k*x-.244*z
        m.rod(shoulder,elbow,.075,coat,.058)
        m.ball(elbow,axes,(.057,.06,.06),coat)
        m.rod(elbow,wrist,.059,coat,.039)
        m.rod(wrist-.032*z,wrist,.042,'nylon')
        m.rod(wrist,palm,.028,'skin',.03)
        m.ball(palm,roll,(.026,.055,.038),'skin')
        for j in range(4):
            o=palm+v*(.026-.018*j)
            q=o+.033*up
            w=o+.061*up-.014*k*x
            fingertip=w-.024*k*x
            m.rod(o,q,.011,'skin',.009)
            m.rod(q,w,.009,'skin',.008)
            m.rod(w,fingertip,.008,'skin',.007)
            m.ball(fingertip,roll,(.007,.008,.007),'skin',10)
            m.ball(fingertip+.006*up,roll,(.006,.004,.002),'nail',10)



def _board(group, shot):
    """A narrow viewing deck behind the catch fence with a lower front bench."""
    t, inward, z = shot.axes
    mesh = _Mesh()
    def p(a,b,c):
        return _point(shot,a,b,c)
    def deck(lo,hi,start,end,h):
        upper=[p(lo,start,h),p(hi,start,h),p(hi,end,h),p(lo,end,h)]
        if shot is _LOW:
            upper.reverse()
        mesh.bands([[q-.13*z for q in upper],upper], 'black metal', soft=False)
        for x in (lo+.12,hi-.12):
            for y in (start+.10,end-.10):
                mesh.rod(p(x,y,-shot.height+.04),p(x,y,h-.08),.065,'brushed')
    if shot is _LOW:
        deck(-3.4,3.25,-1.7,.36,-1.75)
        deck(-2.7,2.7,.36,1.77,-3.08)
        b,h,width=.44,-.86,1.21
    else:
        deck(-4.1,3.2,-1.2,.52,-2.04)
        deck(3.2,5.1,-1.2,1.87,-2.26)
        deck(-3.21,3.2,.52,2.57,-3.43)
        b,h,width=.76,-1.12,1.37
    # Coated steel rail with slim polished joiners.
    for dz, radius in ((0.,.022),(-.41,.014)):
        mesh.rod(p(-width,b,h+dz),p(width,b,h+dz),radius,'black metal')
    for x in (-width,width):
        mesh.rod(p(x,b,-2.35),p(x,b,h+.016),.023,'brushed')
        mesh.rod(p(x-.045,b,h),p(x+.045,b,h),.026,'brushed')
    mesh.finish(group,shot,'Deck and handrail',shot.origin)


def _crowd(group, shot):
    _board(group, shot)
    t, normal, z = shot.axes
    def person(name, xyz, yaw, coat, cap, trim, ears=True, phone=None, follow=None, binoculars=False):
        m = _Mesh()
        crown = _point(shot,*xyz)
        theta = radians(yaw)
        view = t*sin(theta)+normal*cos(theta)
        face, axes = _portrait(m,crown,view,coat,cap,ears,trim)
        if phone:
            screen = _point(shot,*phone)
            _phone(m,shot.origin,screen,face,axes,coat,shot is _HIGH)
        if binoculars:
            _binoculars(m,face,axes,coat)
        m.finish(group,shot,name,face-z*.29,follow)
    if shot is _LOW:
        person('Recording the launch',(-1.64,-.047,-.122),-69.,
               'fir','nylon','mint',phone=(-2.034,.155,-.284),
               follow=[(944,0.),(951,.8),(962,7.),(980,13.)])
        person('On the exit',(2.59,-.104,-.492),62.,
               'nylon','wine','lining',
               follow=[(968,-12.),(978,-5.),(990,0.),(999,-.5)])
        for j,(a,b,h,cap,trim) in enumerate([
            (-1.54,1.18,-1.99,'coal','ivory'),(-.88,1.09,-1.66,'fir','mint'),
            (-.23,1.13,-1.48,'indigo','lining'),(.56,1.15,-1.64,'nylon','ochre'),
            (1.27,1.14,-1.83,'wine','coal'),(1.90,1.14,-2.19,'coal','cherry')
        ]):
            person('Turn one %02d'%j,(a,b,h),3.+j*1.5,'nylon',cap,trim,j%3!=1)
    else:
        person('Upper left',(-3.79,-.078,-.751),-55.,
               'ochre','fir','lining',binoculars=True,
               follow=[(2323,0.),(2330,-1.5),(2344,-11.)])
        person('Upper right',(3.91,1.31,-.862),49.,
               'nylon','indigo','lining',follow=[(2367,11.),(2384,2.5),(2396,-1.)])
        for j,(a,b,h,cap,trim) in enumerate([
            (-2.47,1.63,-2.42,'indigo','ivory'),(-1.77,1.6,-2.02,'fir','mint'),
            (-1.1,1.62,-1.94,'coal','ochre'),(-.38,1.62,-1.69,'cherry','coal'),
            (.24,1.65,-1.85,'nylon','ivory'),(.86,1.64,-1.81,'fir','mint'),
            (1.61,1.62,-2.1,'coal','cherry'),(2.38,1.66,-2.44,'indigo','ivory')
        ]):
            person('Upper bank %02d'%j,(a,b,h),-10.+j*2.5,'nylon',cap,trim,j%3!=2)


def setup(scene):
    """Create only the two foreground banks, with independent visibility keys."""
    group = scene.collection.children.get(_GROUP)
    if group and group.get('report'):
        return json.loads(group['report'])
    if group is None:
        group = bpy.data.collections.new(_GROUP)
        scene.collection.children.link(group)
    report = {}
    for shot in (_LOW, _HIGH):
        _crowd(group, shot)
        items = [o for o in group.objects if o.get('shot_first') == shot.first]
        report[shot.name] = dict(first=shot.first,last=shot.last,track_m=shot.s,
                                 offset_m=shot.offset,height_m=shot.height,
                                 position=list(shot.origin),objects=len(items),
                                 triangles=sum(sum(len(p.vertices)-2 for p in o.data.polygons)
                                               for o in items))
    group['report'] = json.dumps(report)
    scene.frame_set(scene.frame_current,subframe=scene.frame_subframe)
    return report
