"""Continuity pass for the race negative. All frame numbers here are 1-based."""
from math import sin,cos,pi,tau,hypot,radians,exp,ceil
import numpy as np
from mathutils import Vector,Euler
from film import CARS,H,FRAMES,CUTS,FPS,N,cut
from race import heading,position,coords,ramp,road,angle,corner_exposures
from camera import shot,loc
from detail_unit import curves,sample
from shoot import channels

def change(curve,values):
    """Change a dense chassis channel, leaving the rest of the lap byte-identical."""
    keys=curve.keyframe_points
    assert len(keys)==N+2
    for n,v in values.items():
        assert keys[n].co.x==n
        keys[n].co.y=v
    curve.update()

def reline(scene):
    """Rebuild the rounded steering in the intermediate negative.

    Use the full 24 Hz race simulation before the high-speed exposures are
    sampled. Both ends of every local correction match the original tyres,
    down to the rotation of each printed sidewall.
    """
    def chunks(keys):
        sorted_keys=sorted(keys)
        lo=last=sorted_keys[0]
        for n in sorted_keys[1:]:
            if n>last+1:
                yield lo,last
                lo=n
            last=n
        yield lo,last
    def reset(curve,marks):
        pts=curve.keyframe_points
        assert len(pts)==cut.N+2
        def value(n):
            return marks[n] if n in marks else curve.evaluate(cut.to_out(n)+1.)
        changes={}
        for k,frame in enumerate(cut.FRAMES,1):
            a=int(frame.src);b=ceil(frame.src)
            if a in marks or b in marks:
                changes[k]=value(a)+(value(b)-value(a))*(frame.src-a)
        for n,x in changes.items():
            assert pts[n].co.x==n
            pts[n].co.y=x
        curve.update()
    for i,keys in corner_exposures().items():
        if not keys:continue
        rig=scene.objects[CARS[i]['name']+' | chassis rig']
        loc=curves(rig,'location');rot=curves(rig,'rotation_euler')
        xy={n:position(i,n/FPS) for n in keys}
        tilt={};yaw={};turn={}
        for n in keys:
            t=n/FPS
            old=rot[2].evaluate(cut.to_out(n)+1.)
            angle_z=-heading(i,t)
            yaw[n]=angle_z+tau*round((old-angle_z)/tau)
            da=(heading(i,t+.05)-heading(i,t-.05)+pi)%tau-pi
            v=sin(137*t+2*i)+sin(83*t+4*i)
            tilt[n]=max(-.013,min(.013,-da*.118))+.00035*v
            turn[n]=max(-.06,min(.06,-da*.67))
        for j in [0,1]:reset(loc[j],{n:v[j] for n,v in xy.items()})
        reset(rot[1],tilt);reset(rot[2],yaw)
        drift=[]
        for wheel in rig.children:
            if 'radius' not in wheel:continue
            spin,_,steer=curves(wheel,'rotation_euler')
            if 'F slick' in wheel.name:reset(steer,turn)
            updated={}
            for first,last in chunks(keys):
                start,end=first-1,last+1
                advance={start:0.}
                prev=position(i,start/FPS)
                theta=heading(i,start/FPS)
                for n in range(first,end+1):
                    car=position(i,n/FPS);a=heading(i,n/FPS)
                    da=(a-theta+pi)%tau-pi
                    delta=hypot(car.x-prev.x,car.y-prev.y)-wheel.location.x*da
                    assert delta>0.
                    advance[n]=advance[n-1]+delta
                    prev,theta=car,a
                phase0=spin.evaluate(cut.to_out(start)+1.)
                phase1=spin.evaluate(cut.to_out(end)+1.)
                scale=(phase1-phase0)/advance[end]
                drift.append(abs(1.+scale*wheel['radius']))
                updated.update({n:phase0+scale*advance[n] for n in range(first,end)})
            reset(spin,updated)
        print('STEERING',i,'keys',len(keys),'max wheel correction',round(max(drift),6),flush=True)
        assert max(drift)<.01,(i,max(drift))

def grid(scene):
    # A stopped car points down the grid. Derive the rest from the car's
    # corrected path. Match the angle branch and tread phase of the original
    # at the cut to GPT-3 so there cannot be a jump at either boundary.
    first,end=422,488
    frames=range(first,end+1)
    T={n:FRAMES[n-1].t for n in frames}
    assert T[first]==10. and T[end]==12.75
    for i,c in enumerate(CARS):
        ob=scene.objects[c['name']+' | chassis rig']
        xy=curves(ob,'location')
        rot=curves(ob,'rotation_euler')
        path={n:position(i,t) for n,t in T.items()}
        yaw={n:heading(i,t) for n,t in T.items()}
        ang={n:heading(i,t+.05)-heading(i,t-.05) for n,t in T.items()}
        turns=tau*round(rot[2].evaluate(446)/tau)
        # Float32 equality is immaterial for the pre-roll. No rotational
        # jump may occur even when the shutter straddles lights out.
        for j in [0,1]:
            change(xy[j],{n:p[j] for n,p in path.items() if n<=442})
        change(rot[2],{n:turns-yaw.get(n,0.) for n in range(443)})
        change(rot[1],{n:max(-.013,min(.013,-ang[n]*.118))+.00035*(sin(137*t+2*i)+sin(83*t+4*i))
                       for n,t in T.items() if n<=442})
        errors=[]
        for w in ob.children:
            if 'radius' not in w:continue
            spin,_,steer=curves(w,'rotation_euler')
            change(steer,{n:(max(-.06,min(.06,-ang[n]*.67)) if 'F slick' in w.name else 0.)
                          for n in T if n<=442})
            dist={first:0.}
            for n in range(first+1,end+1):
                v=path[n]-path[n-1]
                dist[n]=dist[n-1]+max(0.,hypot(v.x,v.y)-w.location.x*(yaw[n]-yaw[n-1]))
            delta=spin.evaluate(end)+dist[end]/w['radius']
            phase=tau*round(delta/tau)
            correction=delta-phase
            errors.append(abs(correction*w['radius']/dist[end]))
            # A minute change in rolling radius absorbs any residual rotation.
            change(spin,{n:phase+dist.get(n,0.)*(correction/dist[end]-1./w['radius'])
                         for n in range(end)})
        assert len(errors)==4 and max(errors)<.033, (c['name'],errors)
        print('LAUNCH',c['name'],'max wheel correction',round(max(errors),6),flush=True)
    cd=scene.camera.data
    # Keep the flanking wing behind the near plane on the grid dolly.
    default=cd.clip_start
    channels(cd,'clip_start',[1,214,215,218,219],[[default],[default],[.35],[.35],[default]])
    for key in curves(cd,'clip_start')[0].keyframe_points:key.interpolation='CONSTANT'
    scene['grid']='F421 five reds | F422 lights out | F428 rear camera, all 13 accelerating forward'

def ordinary(k,d):
    """Recover the same track-space lens rig on the other side of a re-trim."""
    fr=FRAMES[k]
    rate=max(1,cut.FRAMES[int(fr.base)].rate)
    t=(fr.src+d/rate)/FPS
    n=k+1
    which=4 if n<=427 else 8 if n<=1196 else 15
    a,b,mm,r,stop=shot(t,which)
    if which==8:
        # Lift over Grok's rear wing, preserving the aim at #63 and #41.
        a.z+=1.05*ramp(t,20.625,21.125)
    alpha=.00016 if which!=8 else .00052*(.32+.68*min(1.,190./230))
    shake=Euler((alpha*(sin(t*41)+.32*sin(t*102)),alpha*(cos(t*32)+.36*sin(t*83)),radians(r)+.00091*sin(t*20))).to_quaternion()
    q=(b-a).to_track_quat('-Z','Y')@shake
    return tuple(a),tuple(q),[mm,(b-a).length,stop,0.,0.],fr.exposure+1+d

def duo(k,d,mounts,clouds,car,first,last):
    fr=FRAMES[k]
    n=k+1+d
    u=(n-first)/(last-first+1)
    # At a cut out of a slow portrait the incoming half of the shutter sees
    # a shorter distance. Follow that exact fraction of the previous step.
    sample_step=fr.src-FRAMES[k-1].src if d<0 else FRAMES[k+1].src-fr.src
    t=(fr.src+d*sample_step)/FPS
    stamp=fr.exposure+1+d*(fr.exposure-FRAMES[k-1].exposure if d<0 else FRAMES[k+1].exposure-fr.exposure)
    s1,x1=coords(H,t);s2,x2=coords(car,t)
    s,x=(s1+s2)*.5,(x1+x2)*.5
    c=Vector(road(s,x,.47))
    a=angle(s)
    f=Vector((sin(a),cos(a),0.))
    r=Vector((cos(a),-sin(a),0.))
    if car==10:
        # One continuous low rig follows both cars underneath the start gantry.
        # Clear view of GPT-4 on the left and #63 on the right.
        side=-.05+1.15*u
        along=-10.9-.74*u
        h=3.62-1.42*u
        bank=-2.45+3.25*u
        width=.867;size=.756;cy=.566;stop=5.8
        aim=c+f*.48
    elif car==6:
        # Stay to camera left as the shot opens from the green sidepod. The
        # apex is an elevated lateral shot for a clean view of both noses.
        a1=ramp(n,first-8,1544)
        a2=ramp(n,1544,last+10)
        side=-9.62-1.05*a1+2.65*a2
        along=-2.5+5.448*a1+4.13*a2
        h=4.1+3.18*a1-4.87*a2
        bank=2.8*(1.-a1)-4.23*a2
        width=.897;size=.738;cy=.548;stop=5.2
        aim=c+f*(2.948*a1*(1.-a2))
    else:
        # Reverse tracking out of the stadium, keeping the same screen
        # direction as the blue Muse portrait. Rise through the overtake.
        a1=ramp(n,first-8,1868)
        a2=ramp(n,1868,last+6)
        side=8.83+1.64*a1-2.02*a2
        along=7.12-4.172*a1-5.75*a2
        h=1.34+4.75*a1+2.84*a2
        bank=-4.52*(1-a1)+6.8*a2
        # Leave a clear band for the timing tower above the white rear wing.
        width=.889;size=.696;cy=.57+.006*a1-.037*a2;stop=5.4
        aim=c+f*(2.948*a1*(1.-a2))
    lens=c+side*r+along*f+Vector((0.,0.,h-.47))
    q=(aim-lens).to_track_quat('-Z','Y')@Euler((0.,0.,radians(bank))).to_quaternion()
    cam=np.asarray(q.to_matrix())
    arrays=[]
    for i in (car,H):
        pos,rot=mounts[i]
        offset=np.asarray(Vector(sample(pos,stamp))-lens)
        pts=clouds[i]@np.asarray(Euler(sample(rot,stamp),'XYZ').to_matrix()).T@cam+offset@cam
        assert pts[:,2].max()<-1.
        arrays.append(pts[:,:2]/-pts[:,2:3])
    uv=np.vstack(arrays)
    lo=uv.min(axis=0);hi=uv.max(axis=0);mid=(lo+hi)/2
    z=(((hi[0]-lo[0])/width)**14+((hi[1]-lo[1])/(.45*size))**14)**(-1./14.)
    return tuple(lens),tuple(q),[36*z,(c-lens).length-.25,stop,mid[0]*z,(cy-.5)*.45+mid[1]*z],stamp

def pickups(mounts,clouds):
    cuts={k for k,_ in CUTS}
    def handles(k):
        return ([-.36] if k in cuts else [])+[0.]+([.36] if k+1 in cuts else [])
    out={}
    for first,last in ((422,427),(1182,1196),(2276,2300)):
        for k in range(first-1,last):
            for d in handles(k):out[k,d]=ordinary(k,d)
    for first,last,car in ((704,731,10),(1520,1579,6),(1832,1891,4)):
        keys={(k,d):duo(k,d,mounts,clouds,car,first,last)
              for k in range(first-1,last) for d in handles(k)}
        mat=np.array([keys[k,0.][2] for k in range(first-1,last)])
        def gl(i):
            if i<0:return mat[0]+i*(mat[4]-mat[0])*.25
            if i>=len(mat):return mat[-1]+(i-len(mat)+1)*(mat[-1]-mat[-5])*.25
            return mat[i]
        for (k,d),(pos,q,l,stamp) in keys.items():
            lens=np.average([gl(k+1-first+v) for v in range(-7,8)],axis=0,
                       weights=[exp(-.5*((d-v)/2.52)**2) for v in range(-7,8)])
            out[k,d]=(pos,q,lens.tolist(),stamp)
        print('TRACK',car,first,last,'lens',mat[:,0].min(),mat[:,0].max(),flush=True)
    return out
