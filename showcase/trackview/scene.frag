#version 300 es
precision highp float;
precision highp int;
uniform vec3 eye,axis,focus;
uniform sampler2D sky;
uniform int lightCount;
uniform float clipAt;
in vec3 P,albedo;
in vec2 st;
flat in int kind;
out vec4 color;
const vec3 sun=vec3(-.46,-.866,.216);
void main(){
  vec3 V=eye-P;
  float dist=length(V);
  vec3 n=normalize(cross(dFdx(P),dFdy(P)));
  if(dot(n,V)<0.)n=-n;
  if(eye.z<0. && P.z<.12)discard;
  if(P.z>.12 && dist<clipAt && abs(dot(axis,P-focus))>1.3)discard;
  V/=dist;
  float facing=max(0.,dot(n,sun));
  float overcast=clamp(.49+.44*n.z,.12,1.);
  vec3 w=vec3(.65,.8,.985)*(.42+.53*overcast)+vec3(1.,.68,.335)*facing*.74;
  vec3 c=albedo*w;
  if(kind>=20&&kind<=22){
    float ramp=float(kind-20);
    c=vec3(.104,.166,.217)+ramp*vec3(.118,.143,.163)+.13*c;
    float haze=pow(max(0.,dot(-V,sun)),4.);
    c+=haze*vec3(.37,.247,.15);
    color=vec4(c,1.);return;
  }
  if(kind==10||kind==9){
    vec3 d=reflect(-V,n);
    vec3 env=textureLod(sky,vec2(.45-.1591549*atan(d.y,d.x),.5+.31830989*asin(clamp(d.z,-1.,1.))),3.).rgb;
    float factor=kind==10?.42:.21;
    c=mix(c,env*vec3(.64,.78,.96),factor);
    c+=vec3(1.,.78,.59)*pow(max(0.,dot(d,sun)),72.)*.77;
  }
  if(kind==11)c*=vec3(.67,.78,.85);
  if(kind==13)c=albedo*vec3(.91,.965,1.);
  if(kind==14||kind==15)c=albedo*1.39;
  if(kind>=31&&kind<=35)c=(kind<=30+lightCount)?vec3(1.,.112,.042):vec3(.155,.039,.026);
  float haze=pow(max(0.,dot(-V,sun)),6.);
  float fog=1.-exp(-max(0.,dist-16.)*.0039);
  vec3 air=vec3(.403,.546,.653)+vec3(.55,.31,.116)*haze;
  c=mix(c,air,fog*.78);
  c+=vec3(.27,.122,.032)*haze*.36;
  float vign=clamp(.52+.48*dot(V,axis),.55,1.);
  color=vec4(c*vign,1.);
}
