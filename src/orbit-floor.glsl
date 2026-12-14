#version 300 es
precision highp float;
out vec2 uv;
void main(){
  uv=gl_VertexID==0?vec2(-1.,-1.):gl_VertexID==1?vec2(3.,-1.):vec2(-1.,3.);
  gl_Position=vec4(uv,1.,1.);
}
//@@FRAGMENT@@
#version 300 es
precision highp float;
in vec2 uv;
uniform vec3 eye, up, rightv, axis;
uniform vec2 plane;
uniform vec4 anchors[5];
uniform float level,foot;
out vec4 color;
void main(){
  vec2 light=(uv-vec2(-.06,.24))*vec2(.98,.78);
  vec3 bg=mix(vec3(.038,.073,.095),vec3(.225,.28,.312),exp(-.92*dot(light,light)));
  bg+=.065*vec3(1.,.83,.61)*exp(-7.*dot(uv-vec2(-.57,.35),uv-vec2(-.57,.35)));
  vec3 r=normalize(-axis+up*uv.y/plane.y+rightv*uv.x/plane.x);
  if(r.z<-.002&&eye.z>level){
    float k=(level-eye.z)/r.z;
    vec3 hit=eye+k*r;
    float shadow=1.;
    float bloom=0.;
    for(int i=0;i<5;i++){
      vec4 s=anchors[i];if(s.w<.00001)continue;
      vec2 d=(hit.xy-s.xy)/s.w;
      float blur=dot(d,d);
      shadow*=1.-.48*exp(-blur*.57)*s.z;
      shadow*=1.-.68*exp(-blur*5.)*s.z;
      bloom=max(bloom,exp(-.12*blur)*s.z);
    }
    float t=smoothstep(-.97,-.14,uv.y);
    float m=1.-.13*t;
    vec3 ground=vec3(.126,.161,.183)*m+vec3(.056,.054,.05)*bloom;
    float dist=smoothstep(-.09,.34,foot)*exp(-min(10.,.07*k*k*foot*foot));
    float d=1.-dist*(1.-shadow);
    bg=mix(bg,ground,.32*(1.-t)*smoothstep(.02,.2,foot));
    bg*=d;
  }
  bg*=1.-.13*max(abs(uv.x),abs(uv.y));
  float grain=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.005837))));
  color=vec4(bg+(grain-.5)*.007,1.);
}
