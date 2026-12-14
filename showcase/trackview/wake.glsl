#version 300 es
precision highp float;
layout(location=0) in vec3 p;
layout(location=1) in vec2 attr;
uniform vec3 eye,rightv,axis,up;
uniform vec2 plane,shift;
uniform float nearZ,clock,power,flame;
out float intensity;
void main(){
  float freq=mix(77.4,52.7,flame);
  float pulse=pow(max(0.,sin(clock*freq+attr.y)),1.9);
  vec3 rel=p-eye;
  float z=dot(-axis,rel);
  float atten=smoothstep(.38,2.8,z)*(1.-smoothstep(29.,86.,z));
  intensity=attr.x*pulse*power*atten;
  const float farZ=5700.;
  gl_Position=vec4(vec2(dot(rel,rightv),dot(rel,up))*plane+z*shift,
    ((farZ+nearZ)*z-2.*nearZ*farZ)/(farZ-nearZ),z);
}
//@@FRAGMENT@@
#version 300 es
precision highp float;
uniform float flame;
in float intensity;
out vec4 color;
void main(){
  vec3 sparkle=vec3(1.,.43,.11)*(1.-exp(-intensity*.07))+vec3(.18,.38,.44)*(1.-exp(-intensity*.024));
  vec3 mist=vec3(.64,.79,.87)*(1.-exp(-intensity*.12));
  color=vec4(mix(mist,sparkle,flame),1.);
}
