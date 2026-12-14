#version 300 es
precision highp float;
uniform vec3 eye,rightv,up,axis;
uniform vec2 plane,shift;
uniform float nearZ;
uniform vec4 origin[13];
out vec2 loc;
flat out int index;
void main(){
  vec4 point=origin[gl_InstanceID];
  index=gl_InstanceID;
  const vec2 verts[6]=vec2[](vec2(-1,-1),vec2(1,-1),vec2(1,1),vec2(-1,-1),vec2(1,1),vec2(-1,1));
  loc=verts[gl_VertexID]*vec2(2.6,4.2);
  vec2 pos=point.xy+mat2(point.z,point.w,-point.w,point.z)*loc;
  vec3 rel=vec3(pos,.012)-eye;
  float z=dot(-axis,rel);
  const float farZ=5700.;
  gl_Position=vec4(vec2(dot(rel,rightv),dot(rel,up))*plane+z*shift,
    ((farZ+nearZ)*z-2.*nearZ*farZ)/(farZ-nearZ)-z*.000001,z);
}
//@@FRAGMENT@@
#version 300 es
precision highp float;
precision highp int;
uniform vec4 contact[13];
in vec2 loc;
flat in int index;
out vec4 color;
float sq(float e){return e*e;}
void main(){
  vec4 p=contact[index];
  vec2 q=abs(loc-vec2(0.,p.w));
  float shade=.62*exp(-1.34*(sq(q.x/.99)+sq(q.y/(p.z*.85))));
  shade+=.24*exp(-2.35*(sq(q.x/.87)+sq(q.y/(p.z*.86))));
  shade+=.31*exp(-4.12*(sq(q.x/.90)+sq((q.y-p.z*.85)/.54)));
  vec2 rad=vec2(abs(loc.x)-p.x,abs(loc.y)-p.y);
  float tire=exp(-dot(rad*vec2(4.8,4.1),rad*vec2(4.8,4.1)));
  shade+=(1.-shade)*tire*.91;
  color=vec4(0.,0.,0.,clamp(shade,0.,.955));
}
