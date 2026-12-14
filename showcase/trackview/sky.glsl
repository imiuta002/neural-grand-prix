#version 300 es
precision highp float;
out vec2 raster;
void main(){
  raster=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2))*2.-1.;
  gl_Position=vec4(raster,1.,1.);
}
//@@FRAGMENT@@
#version 300 es
precision highp float;
uniform vec3 axis,rightv,up;
uniform vec2 plane,shift;
uniform sampler2D sky;
in vec2 raster;
out vec4 color;
const float PI=3.14159265;
vec3 environment(vec3 v){
  vec3 d=normalize(v*vec3(1.,1.,1.38));
  vec2 coord=vec2(.45-atan(d.y,d.x)/(2.*PI),.5+asin(d.z)/PI);
  vec3 sky=textureLod(sky,coord,.4).rgb;
  sky=pow(sky,vec3(1.35,1.18,1.03))*vec3(1.03,1.04,1.);
  return sky;
}
void main(){
  vec2 uv=(raster-shift)/plane;
  vec3 d=normalize(-axis+rightv*uv.x+up*uv.y);
  vec3 c=environment(d);
  vec3 sun=normalize(vec3(-.52,-.98,.22));
  float a=dot(sun,d);
  c+=vec3(1.,.62,.29)*pow(max(0.,a),18.)*.25;
  color=vec4(c,1.);
}
