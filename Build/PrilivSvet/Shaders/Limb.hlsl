// Additive atmospheric shell. UE 5.8, PC D3D SM5. Distances are in kilometres.
// The opaque Earth already contains the vertical atmospheric column. This pass
// covers the extra slant path through the upper atmosphere near the horizon.
cbuffer View : register(b0) {float4 v[360];};
cbuffer Priliv : register(b3) {float4 k[26];};
struct In {
 centroid float4 T:TEXCOORD10;
 centroid float4 N:TEXCOORD11;
 nointerpolation uint id:INSTANCE_ID;
 float4 fog:TEXCOORD7;
 float3 W:TEXCOORD9;
 float4 P:SV_Position;
 bool face:SV_IsFrontFace;
};
float3 world(float3 p) {
 float3 q=float3(.8660254*p.x-.50*p.y,.50*p.x+.8660254*p.y,p.z);
 return float3(.96592583*q.x-.25881905*q.z,q.y,.25881905*q.x+.96592583*q.z);
}
float4 main(In f):SV_Target {
 float3 ray=normalize(f.P.x*v[44].xyz+f.P.y*v[45].xyz+f.P.z*v[46].xyz+v[47].xyz);
 float4 E=k[5];
 float3 light=normalize(k[3].xyz);
 float t=dot(E.xyz,ray);
 float3 p=t*ray-E.xyz;
 float h=length(p)-E.w;
 float3 n=normalize(p);
 float mu=dot(n,light);
 float cosAngle=dot(light,ray);
 float dust=saturate(k[1].y);
 float day=smoothstep(-.155,.175,mu);
 float noon=smoothstep(-.035,.32,mu);
 float slant=sqrt(saturate(-h*.00030));
 float upper=exp(-max(h,0)/22.-slant*2.9)*exp(min(h,0)/192.);
 float low=exp(-max(h,0)/9.+min(h,0)/57.);
 float edge=exp(-max(h,0)/32.+min(h,0)/111.);
 float sunward=pow(saturate(.5+.5*cosAngle),12.);
 float phase=.77+.23*cosAngle*cosAngle;
 float3 sky=lerp(float3(.073,.286,.928),float3(.39,.265,.185),dust);
 float3 cyan=lerp(float3(.216,.628,1.028),float3(.61,.355,.222),dust);
 float3 sunset=float3(1.04,.273,.048);
 float3 rgb=(sky*upper*.84+cyan*low*1.18)*phase*noon;
 rgb+=lerp(sunset,float3(.76,.923,1.16),noon)*edge*(.22+.53*sunward);
 rgb+=sunset*(1.-noon)*low*.49;
 rgb*=day*k[4].w*.72;
 // Faint absorption band outside the bright arc, followed by the high blue haze.
 rgb+=sky*exp(-abs(h-51.)/39.)*.057*smoothstep(-.23,.14,mu);
 rgb+=float3(.006,.015,.026)*exp(-abs(h-72.)/12.)*(1.-day)*(1.-dust);
 rgb*=(1.-smoothstep(184.,265.,h))*step(0.,t)*saturate(f.fog.w);
 // Ionised air at the illuminated contact no longer has a blue fringe.
 float fade=0,heat=0;
 [unroll] for(int j=0;j<3;++j){
    float a=k[8].w-(j==0 ? 0. : j==1 ? 42. : 89.);
    float3 normal=world(j==0?k[8].xyz:j==1?k[16].xyz:k[17].xyz);
    float d=length(n-normalize(normal));
    float hot=smoothstep(-.80,2.15,a)*(1.-smoothstep(19.,53.,a));
    float width=(j==0 ?.34:.28)*(1.-.68*exp(-max(0.,a)*.25));
    float weight=1.-smoothstep(.28*width,1.29*width,d);
    fade=max(fade,weight*hot);
    heat+=hot*exp(-d*d/(width*width*1.31));
 }
 rgb*=1.-.94*fade;
 rgb+=float3(.69,.167,.034)*heat*(upper*.69+edge*.19)*saturate(f.fog.w);
 return float4(min(v[358].zzz,rgb*v[160].z),0);
}
