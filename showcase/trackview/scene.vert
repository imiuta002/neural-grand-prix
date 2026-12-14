#version 300 es
precision highp float;
layout(location=0) in vec3 p;
layout(location=1) in vec4 attr;
layout(location=2) in vec2 uv;
uniform vec3 eye,rightv,axis,up;
uniform vec2 plane,shift;
uniform float nearZ;
out vec3 P,albedo;
out vec2 st;
flat out int kind;
void main(){
  P=p;st=uv;albedo=attr.rgb/255.;kind=int(attr.a+.5);
  vec3 rel=p-eye;
  float z=dot(-axis,rel);
  const float farZ=5700.;
  float bias=kind>=3&&kind<=7?6.e-7:0.;
  gl_Position=vec4(vec2(dot(rel,rightv),dot(rel,up))*plane+z*shift,
    ((farZ+nearZ)*z-2.*nearZ*farZ)/(farZ-nearZ)-z*bias,z);
}
