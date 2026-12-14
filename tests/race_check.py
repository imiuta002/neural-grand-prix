"""Broad phase + oriented rectangle SAT sampling at 240 Hz, including wheel clearance."""
import sys,json,os,math
sys.path.insert(0,'src')
from race import *
def frame(i,t):
    s,x=coords(i,clock(t)); l=heading(i,t)
    f=(sin(l),cos(l));r=(cos(l),-sin(l))
    p=road(s,x)
    return (s,x,p,f,r)
def dot(a,b):return a[0]*b[0]+a[1]*b[1]
def gap(a,b):
    d=(a[2][0]-b[2][0],a[2][1]-b[2][1])
    return max(abs(dot(d,v))-sum(3.04*abs(dot(v,z[3]))+1.04*abs(dot(v,z[4])) for z in (a,b)) for v in a[3:]+b[3:])
if __name__=='__main__':
    minimum=99;fail=[];worst=0;peak=0
    for k in range(10*240,60*240+1):
        t=k/240.;arr=[frame(i,t) for i in range(13)]
        for i,a in enumerate(arr):
            worst=max(worst,abs(a[1]))
            for j in range(i):
                b=arr[j]
                if abs(a[0]-b[0])>9.5:continue
                sep=gap(a,b)
                if sep<minimum:minimum=sep;which=(i,j,t)
                if sep<0 and (not fail or t-fail[-1][0]>.1):fail.append((round(t,4),i,j,round(sep,3)))
        peak=max(peak,kph(clock(t)))
    results=dict(min_clearance=minimum,closest=which,worst_x=worst,peak_kph=peak,overlaps=fail,finish=sorted(range(13),key=lambda i:-coords(i,55)[0]),lead=coords(12,55)[0]-coords(0,55)[0],samples=k-2400+1)
    print(results);json.dump(results,open('build/race_check.json','w'),indent=2)
    assert minimum>.05 and worst<6.6 and results['finish'][0]==12 and results['lead']>12
