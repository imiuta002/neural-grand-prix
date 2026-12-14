#version 300 es
precision highp float;
layout(location=0) in vec3 p;
layout(location=1) in vec3 normal;
layout(location=2) in vec4 attr;
uniform vec4 pose;
uniform vec3 eye,rightv,up,axis;
uniform vec2 plane,offset;
uniform float lift,nearZ;
uniform int mirror;
out vec3 P,N,L;
out float ao;
flat out int mid;
void main(){
  float s=sin(pose.w),c=cos(pose.w);
  mat3 spin=mat3(1,0,0,0,c,s,0,-s,c);
  L=p;
  P=pose.xyz+spin*p;
  N=spin*normal;
  mid=int(attr.x+.5);
  ao=mix(attr.z,attr.y,lift)/255.;
  vec3 rel=P;
  if(mirror!=0)rel.z=-P.z-.001;
  rel-=eye;
  float z=dot(-axis,rel);
  const float farZ=180.;
  gl_Position=vec4(vec2(dot(rel,rightv),dot(rel,up))*plane+z*offset,
    ((farZ+nearZ)*z-2.*nearZ*farZ)/(farZ-nearZ),z);
}
//@@FRAGMENT@@
#version 300 es
precision highp float;
precision highp int;
in vec3 P,N,L;
in float ao;
flat in int mid;
uniform vec3 eye,rightv,up,axis,accent;
uniform vec4 palette[160];
uniform int mirror,probe,vintage;
uniform float night;
out vec4 color;
float sat(float a){return clamp(a,0.,1.);}
float sq(float x){return x*x;}
float pow5(float x){return sq(sq(x))*x;}
float noise3(vec3 v){
  vec3 q=fract(v*.1031);
  q+=dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
vec3 film(vec3 a){
  float lo=min(0.,min(a.x,min(a.y,a.z)));
  a-=lo;
  // A soft shoulder preserves detail in the white paint and printed decals.
  vec3 m=a*(1.87*a+.137)/(a*(1.87*a+.71)+.261);
  return pow(clamp(m,0.,1.),vec3(.454545));
}
float panel(vec3 r,vec2 offset,vec2 extent,float rough){
  vec2 d=abs(r.xy/max(.04,r.z)-offset)-extent;
  float edge=.018+rough*rough*.62;
  float shade=1.-smoothstep(-edge*.35,edge,max(d.x,d.y));
  return smoothstep(.01,.34,r.z)*shade*min(extent.x,extent.y)/(min(extent.x,extent.y)+.4*edge);
}
vec3 rig(vec3 r,float rough){
  // Overhead boxes are fixed in the studio. Two flags move with the camera.
  vec3 q=vec3(dot(r,rightv),dot(r,up),dot(r,axis));
  vec3 env=mix(vec3(.024,.03,.042),vec3(.43,.51,.61),smoothstep(-.48,.92,r.z));
  vec3 ceiling=vec3(2.95,3.63,4.1)*panel(r.yxz,vec2(.18,.74),vec2(1.57,.115),rough);
  ceiling+=vec3(4.9,4.6,4.2)*panel(r.yxz,vec2(-.31,-.72),vec2(1.35,.24),rough);
  ceiling+=vec3(2.,2.22,2.42)*panel(r.yxz,vec2(.2,-.26),vec2(1.6,.048),rough);
  vec3 lamps=vec3(2.53,2.8,3.11)*panel(q.yxz,vec2(.32,1.38),vec2(.98,.14),rough);
  lamps+=vec3(3.96,3.46,3.15)*panel(vec3(q.x,q.z,q.y),vec2(-.56,.1),vec2(.58,.31),rough);
  lamps+=vec3(1.53,1.8,2.3)*panel(vec3(q.x,q.y,-q.z),vec2(0.,.22),vec2(1.81,.18),rough);
  lamps+=vec3(1.27,1.63,2.12)*panel(q,vec2(-1.05,.43),vec2(.37,.47),rough);
  vec3 neon=mix(vec3(.28,.44,.68),accent,.73);
  vec3 ribbon=4.6*neon*(panel(vec3(-r.y,r.z,-r.x),vec2(-.2,.15),vec2(2.,.047),rough)+
            panel(vec3(-r.y,r.z,r.x),vec2(.4,.15),vec2(2.,.047),rough));
  return env*mix(1.,.28,night)+ceiling*mix(1.,.31,night)+lamps*mix(1.,.57,night)+ribbon*(.055+night);
}
vec3 shine(vec3 n,vec3 v,float nv,vec3 base,vec3 f0,float metal,float rough,vec3 lamp,vec3 tint){
  float nl=max(.0,dot(n,lamp));
  vec3 h=normalize(v+lamp);
  float nh=sat(dot(n,h)),vh=sat(dot(v,h));
  float a=max(.151,sq(rough));
  float d=sq(a)/(3.14159*sq(max(.0001,(sq(nh)*(sq(a)-1.)+1.))));
  float k=.125*sq(1.+rough);
  float vis=1./max(.007,4.*(nl*(1.-k)+k)*(nv*(1.-k)+k));
  vec3 f=f0+(1.-f0)*pow5(1.-vh);
  return tint*nl*(base*.31831*(1.-metal)*(1.-f)+f*d*vis);
}
void main(){
  // Open the green shell directly inside the chrome cockpit coaming.
  // Its dark inner tub and recessed liner are separate film surfaces.
  if(vintage==1&&P.z>.446&&int(palette[2*mid+1].z+.5)==7){
    vec2 elliptical=abs((P.xy-vec2(0.,.203))/vec2(.2124,.3994));
    if(dot(pow(elliptical,vec2(2.56410256,2.35294118)),vec2(1.))<1.)discard;
  }
  if(probe!=0){
    // The picked object position remains precise under a long lens.
    float z=clamp(dot(axis,eye-P)*.0078125,0.,.999999);
    vec3 t=fract(z*vec3(1.,255.,65025.));
    color=vec4(t-t.yzz*vec3(1./255.,1./255.,0.),1.);
    return;
  }
  vec4 m=palette[2*mid],g=palette[2*mid+1];
  float metal=m.w,rough=g.x,coat=g.y;
  int kind=int(g.z+.5);
  vec3 base=m.rgb;
  vec3 camera=eye;
  if(mirror!=0)camera.z=-eye.z-.001;
  vec3 V=normalize(camera-P);
  vec3 n=normalize(N);
  if(dot(n,V)<0.)n=-n;
  float nv=clamp(dot(n,V),.011,1.);
  float pixel=max(length(dFdx(L)),length(dFdy(L)));
  float detail=1.-smoothstep(.00021,.00195,pixel);
  float grain=(noise3(floor(L*2120.))-.5)*detail;
  if(kind==1){
    float r=length(L.yz);
    float rad=atan(L.z,L.y);
    float score=sin(r*17427.+1.7*sin(361.*r))*.042+.044*sin(r*4203.);
    rough+=.04*grain+.034*detail*sin(r*5257.);
    base*=.94+score*detail+.11*grain+.035*sin(rad*29.);
  }
  if(kind==2){
    vec2 st=vec2(L.x+L.y,L.z-L.y*.82)*1770.;
    float twill=sin(st.x+st.y)*sin(st.x-st.y)*detail;
    base*=1.+.42*twill;
    rough+=.034*twill;
  }
  if(kind==3){
    base*=.91+grain*.22;
    rough+=.052*grain;
  }
  if(kind==4)base*=1.+.17*detail*sin((L.x+L.y-L.z)*3580.);
  if(kind==5){base*=vec3(1.06,.96,.87);rough+=.025*grain;}
  if(kind==7){rough+=grain*.024;base+=grain*.009;}
  rough=clamp(rough,.085,.95);
  vec3 f0=mix(vec3(kind==8?.011:.043),base,metal);
  float shade=.044+.956*pow(ao,1.51);
  float low=smoothstep(.01,.34,P.z);
  vec3 refl=reflect(-V,n);
  vec3 ext=rig(refl,rough);
  if(kind==3)ext=mix(vec3(.41,.46,.50)*(.61+.53*refl.z)*(1.-.62*night),ext,.36);
  vec3 sky=mix(vec3(.14,.152,.164),vec3(.56,.65,.76),sat(n.z*.51+.49));
  vec3 rgb=base*(1.-metal)*sky*shade*(1.-.69*night);
  vec3 f=f0+(max(vec3(1.-rough),f0)-f0)*pow5(1.-nv);
  rgb+=ext*f*(1.-.74*rough)*(.085+.915*shade);
  rgb+=coat*ext*(.033+.72*pow5(1.-nv))*mix(.24,1.,shade);
  vec3 key=normalize(axis*.66+up*1.02-rightv*.79+vec3(0,0,.29));
  vec3 side=normalize(axis*.64+rightv*1.25+up*.27);
  vec3 rim=normalize(-axis*.9-rightv*.18+up*.87);
  rgb+=shine(n,V,nv,base,f0,metal,rough,key,mix(vec3(2.64,2.46,2.21),vec3(.92,1.07,1.36),night))*shade;
  rgb+=shine(n,V,nv,base,f0,metal,rough,side,mix(vec3(.79,.93,1.17),.69*accent,night))*shade;
  rgb+=shine(n,V,nv,base,f0,metal,rough,rim,mix(vec3(2.86,3.41,3.75),vec3(.24,.54,.78)+3.3*accent,night))*mix(.07,1.,shade);
  float edge=pow(1.-nv,3.88)*(.34+.66*sq(n.z));
  rgb+=mix(vec3(.54,.64,.79),accent,night*.68)*edge*mix(.19,1.,ao);
  rgb*=mix(.46,1.,pow(low,.45));
  rgb+=m.rgb*min(4.5,g.a)*mix(.87,1.4,night);
  if(vintage==1&&P.z>.437&&P.z<.509&&abs(P.x)<.211&&abs(P.y-.203)<.40&&kind==0&&max(max(base.r,base.g),base.b)<.004){
    float edgeShadow=length((P.xy-vec2(0.,.203))/vec2(.221,.412));
    float light=.0018+.022*(1.-smoothstep(.15,1.,edgeShadow));
    rgb=vec3(.73,.85,1.)*light*(1.14-.6*night);
  }
  float dither=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.005837))));
  color=vec4(film(rgb*.753)+(dither-.5)*.004,1.);
}
