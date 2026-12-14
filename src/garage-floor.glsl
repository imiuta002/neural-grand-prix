#version 300 es
precision highp float;
out vec2 raster;
void main(){
  vec2 p=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2))*2.-1.;
  raster=p;
  gl_Position=vec4(p,1.,1.);
}
//@@FRAGMENT@@
#version 300 es
precision highp float;
uniform vec3 eye,axis,up,rightv,accent;
uniform vec2 plane,offset;
uniform float night;
uniform sampler2D contacts,reflection;
in vec2 raster;
out vec4 color;
float sat(float v){return clamp(v,0.,1.);}
float hash(vec2 p){
  vec3 q=fract(p.xyx*.1031);q+=dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
float noise(vec2 p){
  vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
             mix(hash(i+vec2(0,1)),hash(i+vec2(1)),f.x),f.y);
}
float ao(vec2 xy){
  vec2 t=xy*.11+.5;
  vec4 s1=textureLod(contacts,t,1.4);
  vec4 s2=textureLod(contacts,t,3.25);
  vec4 s3=textureLod(contacts,t,4.85);
  vec4 s4=textureLod(contacts,t,5.9);
  return (1.-.57*s1.x)*(1.-.37*s2.y)*(1.-.36*s3.z)*(1.-.43*s4.z)*(1.-.42*s4.w);
}
float seam(vec2 p,float detail){
  vec2 g=abs(fract(p/2.6+.5)-.5)*2.6;
  return mix(1.,.65,.004/max(.004,detail)*(1.-smoothstep(.0,.0027+detail,min(g.x,g.y))));
}
void main(){
  vec2 uv=raster*.5+.5;
  vec2 q=(raster-offset)/plane;
  vec3 ray=normalize(-axis+rightv*q.x+up*q.y);
  float angle=dot(ray,vec3(0,0,1));
  float t=(eye.z+.0005)/max(.0001,-angle);
  vec2 P=eye.xy+ray.xy*t;
  float r=length(P);
  float vign=sat(1.-.29*dot(raster*vec2(.84,.89),raster*vec2(.84,.89)));
  vec3 hue=mix(vec3(.39,.64,.78),accent,.7);
  vec3 top=mix(vec3(.065,.10,.13),vec3(.024,.032,.057),night);
  vec3 wall=top+mix(vec3(.176,.199,.212),.114*hue,night)*exp(-1.45*pow(abs(raster.x+.26),2.)-2.8*pow(abs(raster.y-.57),2.));
  wall+=mix(vec3(.039,.051,.064),.088*hue,night)*exp(-3.8*abs(raster.x-.62));
  vec3 stage=wall;
  float dd=min(.4,max(length(dFdx(P)),length(dFdy(P))));
  if(angle<0.&&eye.z>-.00045&&r<22.){
    float rad=length((P-vec2(.1,.19))*vec2(1.,.73));
    float centre=exp(-.076*rad*rad);
    float fine=noise(P*231.)-.5;
    float grain=mix(0.,fine,1.-smoothstep(.001,.012,dd));
    float mottles=(noise(P*1.46)-.5)+.47*(noise(P*8.9)-.5);
    float mottling=(1.+.031*mottles+.058*grain)*seam(P+vec2(1.56,.72),dd);
    float s=r<4.5?ao(P):1.;
    vec3 floorColor=mix(vec3(.097,.124,.14),vec3(.042,.054,.062),night);
    floorColor+=mix(vec3(.254,.275,.294),vec3(.085,.12,.16)+.044*hue,night)*centre;
    float edge=abs(P.x)-1.58;
    float pools=exp(-1.45*abs(edge))*exp(-.17*P.y*P.y);
    floorColor+=pools*mix(vec3(.022,.046,.061),.189*hue,night);
    floorColor*=mottling;
    vec2 ts=vec2(textureSize(reflection,0));
    float mip=log2(max(2.,ts.y*.007));
    vec2 dist=vec2(grain*.53,mottles*1.72+grain)*.0028;
    vec4 reflected=mix(textureLod(reflection,uv+dist,mip),textureLod(reflection,uv+dist,mip+1.34),.45);
    float fresnel=pow(1.-sat(-angle),3.);
    vec3 copy=reflected.rgb-floorColor*reflected.w;
    floorColor+=copy*mix(.55,.91,s)*(.11+.24*fresnel+.051*night);
    floorColor*=s;
    stage=mix(floorColor,wall,smoothstep(3.6,16.,r));
  }
  float dither=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.005837))));
  color=vec4(stage*vign+(dither-.5)*.0052,1.);
}
