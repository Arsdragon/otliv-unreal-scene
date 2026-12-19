// Depth-bounded single-scattering plume. Ray coordinates and the support
// points of all three impacts share the free observer's kilometre frame.
cbuffer View:register(b0){float4 v[360];};
cbuffer Shot:register(b3){float4 k[26];};
struct In{
 centroid float4 T:TEXCOORD10;
 centroid float4 N:TEXCOORD11;
 float4 C:COLOR0;
 float4 UV:TEXCOORD0;
 nointerpolation uint id:INSTANCE_ID;
 float4 Fog:TEXCOORD7;
 float3 W:TEXCOORD9;
 float4 P:SV_Position;
 bool face:SV_IsFrontFace;
};
Texture2D<float4> matter:register(t3);
SamplerState wrapNoise:register(s1);
float3 world(float3 p) {
 float3 q=float3(.8660254*p.x-.50*p.y,.50*p.x+.8660254*p.y,p.z);
 return float3(.96592583*q.x-.25881905*q.z,q.y,.25881905*q.x+.96592583*q.z);
}
// Depth to first opaque intersection. In kilometres in the eye frame.
float nearBody(float3 rd,float4 body){
 float a=dot(rd,body.xyz);
 float3 d=a*rd-body.xyz;
 float z=body.w*body.w-dot(d,d);
 return z<=0||a<=0 ? 1.e6 : a-sqrt(max(0,z));
}
float4 h4(float4 q){
 float4 a=frac(q*.1031);
 a*=a+33.33;
 return frac((a+a)*a);
}
float f3(float3 p){
 float3 b=floor(p),a=frac(p);
 a=a*a*(3-2*a);
 float id=dot(b,float3(1,47,173));
 float4 i=h4(id+float4(0,1,47,48));
 float4 j=h4(id+float4(173,174,220,221));
 i=lerp(i,j,a.z);
 float2 q=lerp(i.xz,i.yw,a.x);
 return lerp(q.x,q.y,a.y);
}
float3 rot(float3 v) {
 return float3(.00*v.x+.80*v.y+.60*v.z, -.80*v.x+.36*v.y-.48*v.z, -.60*v.x-.48*v.y+.64*v.z);
}
float detail(float3 p) {
 float3 q=rot(p);
 float2 uv=float2(.68*q.x-.735*q.z,q.y);
 float2 st=float2(.735*q.x+.68*q.z,.74*q.y+.67*uv.x);
 float2 f=matter.SampleLevel(wrapNoise,uv,1.1).rg;
 float2 g=matter.SampleLevel(wrapNoise,st,1.3).gb;
 return .34*f.r+.18*f.g+.29*g.r+.19*g.g;
}
float3 blackbody(float temp) {
 float w=saturate(temp);
 float3 coal=float3(.08,.012,.004)*saturate(w*4);
 float3 lava=float3(1.1,.089,.006)*pow(w,2.4);
 float3 ash=float3(2.7,.55,.035)*pow(w,6.);
 float3 core=float3(10.,4.65,1.25)*pow(w,16.);
 return coal+lava+ash+core;
}
float4 main(In f):SV_Target {
 float clock=k[8].w;
 float age=clock-(clock<40.5 ? 0. : clock<86. ? 42. : 89.);
 if(age<-.9||age>=39.)return 0;
 float4 source=clock<40.5 ? k[8] : clock<86. ? k[16] : k[17];
 float scale=clock<40.5 ? 1. : clock<86. ? .76 : .89;
 float3 rd=normalize(f.P.x*v[44].xyz+f.P.y*v[45].xyz+f.P.z*v[46].xyz+v[47].xyz);
 float4 E=k[5],M=k[6];
 float3 up=normalize(world(source.xyz));
 float3 C=E.xyz+E.w*up;
 // Once the shell has opened there is no longer a solid sphere between
 // the camera and the gas. Opaque fragments still depth-test the volume.
 float stopAt=nearBody(rd,E);
 if(clock<14.){
    float stopRock=nearBody(rd,M);
    float release=smoothstep(6.,14.,clock);
    stopAt=min(stopAt,stopRock+release*6800.);
 }
 float along=dot(C,rd);
 float3 delta=C-rd*along;
 float t=max(0,age);
 float birth=smoothstep(-.9,.15,age);
 float expand=1-exp(-t*.134);
 float cool=1-smoothstep(10,62,t);
 float flame=1.-smoothstep(8,42,t);
 float erupt=1-exp(-t*.66);
 float width=290.+575.*erupt+960.*expand+380.*smoothstep(12.,60.,t);
 float outer=scale*(width+300.+400.*expand);
 float spanSq=outer*outer-dot(delta,delta);
 if(spanSq<=0)return 0;
 float span=sqrt(spanSq);
 float first=max(0,along-span);
 float last=min(along+span,stopAt);
 if(last<=first)return 0;
 float press=exp(-.7*t);
 float depth=48.+98.*erupt+162.*expand;
 float hMax=150.+375.*erupt+445.*expand;
 float3 sum=0; float trans=1.;
 float n=frac(52.982*frac(dot(f.P.xy,float2(.06711056,.00583715))));
 float stepKm=clamp((last-first)/62.,8.,110.);
 float dr=first+stepKm*(.18+.64*n);
 [loop] for(int i=0;i<64&&dr<last;i++,dr+=stepKm){
    float3 p=(rd*dr-C)/scale;
    float y=dot(p,up);
    float3 flat=p-y*up;
    float h=length(p+up*(E.w/scale))-E.w/scale;
    if(h>hMax*1.8||h<0)continue;
    float rho=length(flat);
    float3 axis=flat/max(1.,rho);
    float r=rho/width;
    if(r>1.28)continue;
    float3 ray=axis*(.18*rho+520)-up*.21*h;
    float jet=f3(.0094*ray+3.81)+.45*f3(.0227*ray-1.5);
    float rise=saturate(1.8*(jet-.50));
    // Advect a three-dimensional field in both the radial and rising
    // directions. Bound the expansion near the axis to avoid streaking.
    float lift=t/(1+.033*t);
    float sweep=(1.-exp(-.145*t));
    float3 pos=p-flat*(.58*sweep/(.91+.65*r))-up*(54.*lift);
    pos+=rot(axis)*(.18*rho*rise)+rot(up)*(.041*h*sweep);
    pos+=float3(-1.,1.3,.6)*t*3.6;
    float3 q=rot(pos*.0046);
    float a=f3(q);
    q=rot(q*2.07)+float3(2.34,1.45,2.2)+a*.64;
    float b=f3(q);
    q=rot(q*2.17)+2.2+b*.7;
    float c=f3(q);
    float d=f3(rot(q*2.24)+c);
    float micro=detail((pos+up*(31*c)+rot(axis)*18.*d)*.00143);
    float cloud=(a-.5)*.78+(b-.5)*.64+(c-.5)*.48+(d-.5)*.34+(micro-.5)*.92;
    float noise=cloud+.23*(rise-.4);
    float wall=saturate((1.04-r)*4+noise*1.9)*smoothstep(1.28,1.16,r);
    float eject=.60+.65*rise;
    float fill=1-smoothstep(.55,1.15,h/hMax/eject-.75*noise+.24*r);
    float air=wall*fill;
    if(air<=0)continue;
    float height=h/depth;
    float horizon=exp(-max(0.,height)*1.45);
    float dist=1.-r;
    float gas=saturate(.57+1.35*noise-.18*r-.078*height);
    float smoke=gas*gas*air;
    float push=saturate((dist*1.45+.29)+noise*.74);
    float plasma=saturate(1.-height*.58+.9*noise)*push*air;
    float temp=saturate(.60+dist*.43-.29*height+noise*.98-(1.-flame)*.54+.44*press);
    float3 emission=blackbody(temp);
    float3 dust=float3(.123,.081,.059)*(.43+.68*micro)*(.35+1.1*cool);
    float lit=exp(-height*.65)*(.45+.55*push);
    dust+=float3(.65,.099,.023)*lit*flame;
    float3 col=lerp(dust,emission,saturate((plasma*3.2+lit*.41)*(.22+.78*cool)));
    float density=.0064*smoke+.0069*plasma+.0016*air*horizon;
    float od=1.-exp(-max(0.,density*stepKm/scale));
    sum+=trans*od*col;
    trans*=1-od;
    if(trans<.012)break;
 }
 float alpha=saturate((1.-trans)*birth*(1.-smoothstep(22,39,t)));
 return float4(min(v[358].zzz,v[160].z*sum/max(.000015,1.-trans)),alpha);
}
