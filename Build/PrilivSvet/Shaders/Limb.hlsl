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
float3 blackbody(float temp) {
 float w=saturate(temp);
 float3 coal=float3(.08,.012,.004)*saturate(w*4);
 float3 lava=float3(1.1,.089,.006)*pow(w,2.4);
 float3 ash=float3(2.7,.55,.035)*pow(w,6.);
 float3 core=float3(10.,4.65,1.25)*pow(w,16.);
 return coal+lava+ash+core;
}
// Two independent contact plumes for the slabs that broke free first.
// These land between the three primary explosions. The emitting column
// is much lower and lies completely inside the atmospheric mesh.
float3 vapour(float3 ray,float4 earth,float3 axis,float age,float reach) {
 float3 center=earth.xyz+axis*earth.w;
 float closest=dot(center,ray);
 float3 miss=closest*ray-center;
 float d2=dot(miss,miss);
 if(d2>240100.||closest<0.)return 0.;
 float chord=sqrt(max(0.,240100.-d2));
 float lo=max(0.,closest-chord);
 float hi=min(reach,closest+chord);
 if(lo>=hi)return 0.;
 // Tilt the fastest jets up-range. Drift the hot fine material through
 // the slower, darker ejecta, letting it cool from the rim inwards.
 float3 x=normalize(cross(axis,float3(0,0,1.)));
 float3 y=cross(axis,x);
 float t=max(0.,age);
 float launch=1.-exp2(-t*2.13);
 float width=28.+131.*launch+22.*t;
 float height=24.+165.*launch*(1.-smoothstep(.7,4.9,t));
 float flash=smoothstep(-.09,.27,age)*(1.-smoothstep(1.1,5.8,t));
 float3 glow=0.;
 float dt=(hi-lo)/24.;
 float3x3 frame=float3x3(x,y,axis);
 float3 q=mul(frame,ray*(lo+.5*dt)-center);
 float3 stepVec=mul(frame,ray*dt);
 [loop] for(int j=0;j<24;++j,q+=stepVec){
    float h=q.z+.5*dot(q.xy,q.xy)/earth.w;
    float z=h/height;
    if(z<-.2||z>1.6)continue;
    float2 lateral=(q.xy-float2(.55,-.36)*h)/(width*(.81+.55*z));
    float r=length(lateral);
    if(r>=1.6)continue;
    float3 p=q*.017-float3(.91,-.63,2.31)*t;
    float rock=f3(p);
    float layer=f3(rot(p)*2.37-t);
    float grain=f3(rot(rot(p))*5.3);
    float noise=.56*rock+.28*layer+.16*grain;
    float branch=saturate(.15+(noise-.25)*1.52);
    float roof=.68+.42*(rock-.49)+.41*(layer-.5);
    float detail=saturate(1.81*(noise-.18)+.53*(grain-.47));
    float body=1.-smoothstep(.41,1.38,abs(z)/max(.18,roof));
    float envelope=body*(1.-smoothstep(.21,.74+.67*branch,r));
    float rim=saturate(1.13-.38*z-.49*r);
    float temp=flash*rim*(.52+.61*detail)*(1.-.44*smoothstep(.18,3.6,t));
    float3 hot=blackbody(temp)*(.18+1.61*detail);
    float3 aerosol=float3(.31,.076,.019)*branch*flash;
    glow+=(hot+aerosol)*envelope*dt/max(87.,width);
 }
 return glow;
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
 // Real secondary strikes. The plume base stays at the physical
 // support point when the viewer turns away from the main event.
 float timer=k[8].w;
 [branch] if(timer>14.8&&timer<145.){
    float z=E.w*E.w-dot(p,p);
    float reach=z>0.?t-sqrt(max(0.,z)):1.e6;
    [loop] for(int j=0;j<6;++j){
        float4 mark=k[10+j];
        float elapsed=mark.w;
        if(elapsed<0.||elapsed>6.1||dot(mark.xyz,mark.xyz)>2.)continue;
        float3 normal=normalize(world(mark.xyz));
        float3 foot=E.xyz+normal*E.w;
        float along=dot(foot,ray);
        float3 delta=foot-ray*along;
        float sep=dot(delta,delta);
        if(along>reach+485.||along<0.||sep>490000.)continue;
        float3 splash=vapour(ray,E,normal,elapsed,reach);
        float veil=(1.-smoothstep(130.,580.,sqrt(sep)))*smoothstep(0.,.37,elapsed);
        veil*=1.-smoothstep(1.07,5.41,elapsed);
        rgb=rgb*(1.-.72*veil)/(1.+.93*splash.r)+splash*max(0.,f.fog.w)*1.36;
    }
 }
 return float4(min(v[358].zzz,rgb*v[160].z),0);
}
