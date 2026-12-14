"""Read-only static space queries for Blender's low-altitude pursuit.

All distances are metres. Use the real triangle soup of the evaluated track,
including its wires, beams and overhanging lamps. Vehicle meshes are children of
the animated chassis rigs. Their sightlines are tested separately.
"""
from collections import namedtuple
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

Surface = namedtuple('Surface', 'name tree lo hi')
Hit = namedtuple('Hit', 'distance name point')
_FLOOR = ('Floodplain', 'NGP | 01 |', 'NGP | 02 |', 'NGP | 03 |')


def _surface(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    matrix = evaluated.matrix_world
    box = [matrix @ Vector(v) for v in evaluated.bound_box]
    lo = tuple(map(min, zip(*box)))
    hi = tuple(map(max, zip(*box)))
    if matrix == Matrix.Identity(4):
        tree = BVHTree.FromObject(obj, depsgraph)
    else:
        data = evaluated.to_mesh()
        try:
            points = [matrix @ v.co for v in data.vertices]
            tree = BVHTree.FromPolygons(points, [tuple(p.vertices) for p in data.polygons])
        finally:
            evaluated.to_mesh_clear()
    return Surface(obj.name, tree, lo, hi)


def candidate_trees(surfaces, a, b, pad=0.):
    """Broad phase for a path, or a cone enclosing the full target vehicle."""
    lo = tuple(min(i,j)-pad for i,j in zip(a,b))
    hi = tuple(max(i,j)+pad for i,j in zip(a,b))
    return [s for s in surfaces if
            hi[0] >= s.lo[0] and lo[0] <= s.hi[0] and
            hi[1] >= s.lo[1] and lo[1] <= s.hi[1] and
            hi[2] >= s.lo[2] and lo[2] <= s.hi[2]]


def trace(surfaces, a, b, trim=.01):
    """First hit on the open segment, trimming only the subject end."""
    delta = b-a
    limit = delta.length-trim
    if limit < 1.e-6:
        return None
    u = delta.normalized()
    hit = None
    for s in surfaces:
        pt, _, _, dist = s.tree.ray_cast(a,u,limit)
        if pt is not None:
            limit = dist
            hit = Hit(dist,s.name,tuple(pt))
    return hit


def closest(surfaces, p):
    nearest = None
    limit = 1.e6
    for s in surfaces:
        # Most stands are several hundred metres from the active camera.
        if (p.x+limit < s.lo[0] or p.x-limit > s.hi[0] or
            p.y+limit < s.lo[1] or p.y-limit > s.hi[1] or
            p.z+limit < s.lo[2] or p.z-limit > s.hi[2]):
            continue
        pt, _, _, dist = s.tree.find_nearest(p, limit)
        if pt is not None and dist < limit:
            nearest = Hit(dist,s.name,tuple(pt))
            limit = dist
    return nearest


class Environment:
    def __init__(self, scene, depsgraph):
        self.track = []
        self.ground = []
        for obj in scene.objects:
            if (obj.type != 'MESH' or obj.parent or obj.hide_render or not obj.visible_camera
                    or not len(obj.data.polygons)):
                continue
            if obj.animation_data and obj.animation_data.action:
                # Do not freeze a shot-specific animated foreground at frame 1.
                paths = {c.data_path for c in obj.animation_data.action.fcurves}
                if paths & {'location','rotation_euler','rotation_quaternion','hide_render'}:
                    continue
            (self.ground if obj.name.startswith(_FLOOR) else self.track).append(
                _surface(obj, depsgraph))
        # Start with fencing and timing bridges to tighten search radii quickly.
        self.track.sort(key=lambda s:(not s.name.startswith('NGP | '),s.name))
        self.all = self.ground + self.track

    def clearance(self, eye):
        structure = closest(self.track, eye)
        floor = closest(self.ground, eye)
        return min((floor,structure), key=lambda h:h.distance), structure

    def path(self, keys, tolerance=.02):
        """Check every segment of a piecewise-linear flight including shutter handles.

        Besides checking for a direct intersection, bound the true minimum clearance
        of the moving camera. Distance to a closed set is 1-Lipschitz, so a segment
        of length L and endpoint clearances a,b cannot get closer than (a+b-L)/2.
        Recursively bisect only segments which can lower the current minimum.
        """
        collisions = []
        nodes = [(t,p,*self.clearance(p)) for t,p in keys]
        best = [min((hit.distance,t,hit) for t,p,hit,st in nodes),
                min((st.distance,t,st) for t,p,hit,st in nodes)]
        stack = []
        for a,b in zip(nodes,nodes[1:]):
            t,p,_,_ = a
            u,q,_,_ = b
            length = (q-p).length
            if length < 1.e-7:
                continue
            obstruction = trace(candidate_trees(self.all,p,q),p,q,0.)
            if obstruction is not None:
                at = t+(u-t)*obstruction.distance/length
                collisions.append((at,obstruction.name,obstruction.point))
            stack.append((a,b,length))
        extra = 0
        while stack:
            a,b,length = stack.pop()
            lower = [(a[j+2].distance+b[j+2].distance-length)*.5 for j in (0,1)]
            if all(lower[j] >= best[j][0]-tolerance for j in (0,1)):
                continue
            t = .5*(a[0]+b[0])
            p = a[1].lerp(b[1],.5)
            m = (t,p,*self.clearance(p))
            extra += 1
            for j,hit in enumerate(m[2:]):
                if hit.distance < best[j][0]:
                    best[j] = (hit.distance,t,hit)
            if length > tolerance:
                stack.extend(((a,m,length*.5),(m,b,length*.5)))
        def details(row):
            d,t,h = row
            return dict(frame=t, metres=d, lower_bound=max(0.,d-tolerance),
                        object=h.name, contact=h.point)
        return dict(nodes=len(nodes), refinements=extra, tolerance_m=tolerance,
                    surface=details(best[0]), structure=details(best[1]),
                    crossings=collisions), nodes

    def cone_clear(self, eye, target, radius, tolerance=.025):
        """Prove all rays ending within a sphere clear the above-ground structures.

        At fraction u of the sightline, the disk containing those rays has radius
        u*radius. Over an interval of length L, the distance to the nearest solid
        never falls below (d0+d1-L)/2. A failed proof is only a candidate for
        tighter checks, not a claim of occlusion.
        """
        length = (target-eye).length
        d0 = closest(self.track,eye).distance
        d1 = closest(self.track,target).distance
        intervals = [(0.,d0,1.,d1)]
        while intervals:
            a,da,b,db = intervals.pop()
            span = length*(b-a)
            if (da+db-span)*.5 > b*radius:
                continue
            if da <= a*radius or db <= b*radius or span < tolerance:
                return False
            u = (a+b)*.5
            d = closest(self.track, eye.lerp(target,u)).distance
            intervals.extend(((a,da,u,d),(u,d,b,db)))
        return True
