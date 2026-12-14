#version 300 es
precision highp float;
layout(location=0) in vec3 p;
uniform vec4 pose;
out float contact;
void main(){
  float s=sin(pose.w),c=cos(pose.w);
  vec3 P=pose.xyz+mat3(1,0,0,0,c,s,0,-s,c)*p;
  float h=clamp((P.z+.0005)/1.5,0.,1.);
  gl_Position=vec4(P.xy*.22,h*2.-1.,1.);
  contact=h;
}
//@@FRAGMENT@@
#version 300 es
precision highp float;
in float contact;
out vec4 color;
void main(){
  float z=contact*1.5;
  color=vec4(exp(-z*18.),exp(-z*5.1),exp(-z*2.),1.);
}
