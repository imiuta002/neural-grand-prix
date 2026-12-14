#version 300 es
precision highp float;
layout(location=0) in vec3 p;
layout(location=1) in vec3 normal;
layout(location=2) in vec4 attr;
uniform vec4 pose;
uniform vec3 eye, rightv, up, axis;
uniform vec2 plane;
uniform float contact;
out vec3 P,N,L;
out float ao;
flat out int mid;
void main(){
  float s=sin(pose.w),c=cos(pose.w);
  mat3 spin=mat3(1,0,0,0,c,s,0,-s,c);
  L=p*(1./80000.);
  P=pose.xyz+spin*L;
  N=spin*normal;
  mid=int(attr.x+.5);
  ao=mix(attr.y,attr.z,contact)/255.;
  vec3 rel=P-eye;
  float z=dot(-axis,rel);
  float near=.002, far=32.;
  gl_Position=vec4(dot(rel,rightv)*plane.x,dot(rel,up)*plane.y,((far+near)*z-2.*near*far)/(far-near),z);
}
//@@FRAGMENT@@
#version 300 es
precision highp float;
in vec3 P,N,L;
in float ao;
flat in int mid;
uniform vec3 eye,up,rightv,axis;
uniform vec4 palette[64];
uniform float hot,spin;
uniform int probe;
out vec4 color;
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
float power5(float a){return sq(sq(a))*a;}
vec3 mapColor(vec3 x) {
  x=max(x,vec3(0.));
  vec3 low=x*(1.95*x+.16)/(x*(1.95*x+.70)+.26);
  return pow(clamp(low,0.,1.),vec3(.45455));
}
float randCell(vec3 q) {
  vec3 f=fract(q*.1031);f+=dot(f,f.yzx+33.33);
  return fract((f.x+f.y)*f.z);
}
// Studio reflections. Reflect the view ray into three long, cool and warm
// strip lights; roughness broadens each lobe, retaining its angular energy.
float boxLight(vec3 v,vec2 centre,vec2 radius,float r){
  vec2 p=abs(v.xy/max(.015,v.z)-centre)-radius;
  float b=.019+.54*r*r;
  float d=max(p.x,p.y);
  float spread=1.-smoothstep(0.,b,d);
  return spread*smoothstep(.05,.36,v.z)*radius.y/(radius.y+b*.72);
}
vec3 studio(vec3 r,float a){
  vec3 k=vec3(dot(rightv,r),dot(up,r),dot(axis,r));
  vec3 env=mix(vec3(.062,.078,.107),vec3(.52,.59,.68),smoothstep(-.56,.84,r.z));
  env+=vec3(4.8,4.6,4.05)*boxLight(k,vec2(-.94,.81),vec2(.69,.15),a);
  env+=vec3(1.85,2.45,3.1)*boxLight(k.yxz,vec2(.25,1.1),vec2(.8,.105),a);
  env+=vec3(4.65,4.96,5.3)*boxLight(vec3(k.x,k.z,k.y),vec2(.3,-.24),vec2(1.2,.165),a);
  env+=vec3(2.5,2.15,1.75)*boxLight(vec3(-k.z,k.y,k.x),vec2(.66,-.01),vec2(.055,.85),a);
  env+=vec3(2.4,3.28,3.7)*boxLight(vec3(k.x,k.y,-k.z),vec2(-1.,.33),vec2(.5,.46),a);
  env+=vec3(.29,.205,.139)*exp(-9.*abs(k.y+.32));
  return env;
}
vec3 direct(vec3 l,vec3 radiance,vec3 n,vec3 v,float nv,vec3 base,vec3 f0,float metallic,float rough){
  vec3 h=normalize(v+l);
  float nl=max(.001,dot(n,l)),nh=sat(dot(n,h)),vh=sat(dot(v,h));
  float alpha=max(.125,rough*rough);
  float d=sq(alpha)/(3.14159265*sq(max(.0001,(nh*nh*(sq(alpha)-1.)+1.))));
  float k=.125*sq(1.+rough);
  float vis=1./max(.007,4.*(nl*(1.-k)+k)*(nv*(1.-k)+k));
  vec3 f=f0+(1.-f0)*power5(1.-vh);
  return radiance*nl*(base*.3183099*(1.-metallic)*(1.-f)+f*d*vis);
}
void main(){
  if(probe>0){color=vec4(float(probe)/255.,0.,0.,1.);return;}
  vec4 m=palette[mid*2],g=palette[mid*2+1];
  float metal=m.a,rough=g.x,coat=g.y;
  int kind=int(g.z+.5);
  vec3 albedo=m.rgb;
  vec3 V=normalize(eye-P);
  vec3 n=normalize(N);
  if(dot(n,V)<0.)n=-n;
  float nv=clamp(dot(n,V),.014,1.);
  float R=length(L.yz);
  float rad=atan(L.z,L.y);
  float detail=1.-smoothstep(.00027,.0018,max(length(dFdx(L)),length(dFdy(L))));
  float noise=randCell(floor(L*2150.))-.5;
  if(kind==1){
    float score=sin(R*17540.+2.*sin(351.*R))*.045+sin(R*4203.)*.052;
    rough+=.028*noise+.026*detail*sin(R*5189.);
    albedo*=.87+.11*noise*detail+score*detail+.013*sin(rad*29.)*(1.-spin);
  }else if(kind==2){
    vec2 weave=(L.yz+L.xx*.2)*2210.;
    float tow=sin(weave.x+weave.y)*sin(weave.x-weave.y)*detail;
    albedo*=1.22+tow*.34;
    rough+=.039*tow;
  }else if(kind==3){
    albedo*=.69+detail*noise*.15;
    rough+=.055*noise*detail;
  }else if(kind==4){
    albedo*=1.+.17*detail*sin((L.x+L.y-L.z)*3580.);
  }else if(kind==5){
    albedo*=vec3(1.03,.9,.79);
    rough+=noise*.025*detail;
  }
  rough=clamp(rough,.08,.93);
  vec3 f0=mix(vec3(.046),albedo,metal);
  vec3 refl=reflect(-V,n);
  float shade=.08+.92*pow(ao,1.31);
  vec3 ext=studio(refl,rough);
  if(kind==3)ext=mix(vec3(.6,.68,.73)*(.69+.52*refl.z),ext,.36);
  vec3 sky=mix(vec3(.14,.17,.212),vec3(.68,.76,.85),sat(n.z*.51+.49));
  vec3 rgb=albedo*(1.-metal)*sky*shade;
  vec3 f=f0+(max(vec3(1.-rough),f0)-f0)*power5(1.-nv);
  rgb+=ext*f*(1.-.68*rough)*(.19+.81*shade);
  rgb+=coat*ext*(.033+.7*power5(1.-nv))*mix(.31,1.,shade);
  vec3 key=normalize(axis*.76+up*.94-rightv*.88);
  vec3 side=normalize(axis*.42+rightv*1.14+up*.14);
  vec3 rim=normalize(-axis*.85-rightv*.32+up*.96);
  rgb+=direct(key,vec3(3.1,2.95,2.75),n,V,nv,albedo,f0,metal,rough)*shade;
  rgb+=direct(side,vec3(.75,1.02,1.47),n,V,nv,albedo,f0,metal,rough)*shade;
  rgb+=direct(rim,vec3(2.5,3.1,3.65),n,V,nv,albedo,f0,metal,rough)*mix(.16,1.,shade);
  rgb+=vec3(.62,.67,.78)*pow(1.-nv,3.4)*(.35+.65*n.z*n.z)*mix(.25,1.,ao);
  if(kind==1&&hot>.001){
    float intensity=clamp(hot*(1.2-.3*abs(R-.137)/.04)*(.99+.035*sin(R*982.)),0.,1.16);
    rgb*=1.-.68*clamp(intensity,0.,1.);
    rgb+=vec3(2.65,.115,.011)*pow(intensity,3.)+vec3(.29,.081,.006)*pow(intensity,6.);
  }
  if(kind==6)rgb+=vec3(.17);
  float dither=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.005837))));
  color=vec4(mapColor(rgb*.82)+(dither-.5)*.004,1.);
}
