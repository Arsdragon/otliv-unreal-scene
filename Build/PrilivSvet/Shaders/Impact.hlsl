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
// Vent profiles from tools/vents.py
static const int ventCount = 19;
static const float4 origins[ventCount] = {
 float4(0.2622184,-0.9624782,-0.0698373,330.1000000),
 float4(-0.9328120,-0.3593913,-0.0264501,346.8000000),
 float4(-0.7208508,0.3470568,-0.5999381,356.3000000),
 float4(0.0401338,-0.9501129,-0.3093134,365.1000000),
 float4(-0.5686792,0.1832773,-0.8018812,370.3000000),
 float4(-0.9419894,0.1498832,-0.3003180,377.4000000),
 float4(0.4976542,-0.8612275,-0.1030895,380.1000000),
 float4(-0.9622304,-0.1100629,0.2489955,382.4000000),
 float4(0.0633434,0.1661902,-0.9840571,382.4500000),
 float4(-0.4386099,0.4742536,0.7633511,382.9000000),
 float4(-0.4468070,-0.8286133,-0.3372885,383.2000000),
 float4(-0.8897622,-0.2724834,0.3661639,383.5000000),
 float4(-0.6893639,-0.6552973,-0.3088088,384.3000000),
 float4(-0.8587121,0.2664199,-0.4377602,384.5000000),
 float4(0.7804505,-0.5899962,0.2068852,385.2000000),
 float4(-0.5708428,0.3311291,0.7513268,385.7000000),
 float4(-0.7848595,0.1294309,0.6060060,386.2000000),
 float4(-0.9465771,-0.2767514,-0.1655306,389.3000000),
 float4(-0.4466272,0.3792713,-0.8103564,389.7000000)
};
static const float4 strikes[ventCount] = {
 float4(-0.9623529,-0.2661764,0.0550180,0.4500000),
 float4(0.0934326,-0.1703125,-0.9809506,0.4900000),
 float4(0.6746008,0.5499300,-0.4924335,0.4800000),
 float4(-0.9988000,-0.0294510,-0.0391316,0.6200000),
 float4(0.6690708,0.6701453,-0.3213246,0.5300000),
 float4(0.2923709,0.8058741,-0.5148653,0.6600000),
 float4(-0.8040395,-0.4134628,-0.4272809,0.7400000),
 float4(-0.2418616,-0.0742184,-0.9674681,0.8300000),
 float4(-0.9482140,0.3175457,-0.0074083,0.8600000),
 float4(0.7478170,0.6636780,0.0173554,0.9500000),
 float4(0.8258948,-0.5269628,0.2005191,1.1400000),
 float4(-0.0139013,-0.7856941,-0.6184590,0.9200000),
 float4(0.7244121,-0.6223316,-0.2965308,1.2400000),
 float4(0.4893602,0.6798825,-0.5461559,1.0900000),
 float4(-0.4922969,-0.7838894,-0.3783665,0.9100000),
 float4(-0.7911850,-0.4664348,-0.3955564,0.8600000),
 float4(-0.6013896,-0.3949034,-0.6945371,0.8800000),
 float4(0.2515619,-0.3125523,-0.9159845,0.8400000),
 float4(0.7171356,-0.3898382,-0.5777047,1.0200000)
};
// End vent profiles
// Before atmospheric entry, a pressure drop ejects rock and vapour through
// narrow faults. Integrate the sunlit dust and the incandescent base of the
// expanding sheet. There is no luminous sphere or billboard at the source.
float4 release(float3 rd,float clock){
 float3 mx=normalize(k[16].xyz);
 float3 my=normalize(k[17].xyz);
 float3 mz=normalize(cross(mx,my));
 float3x3 moonBasis=float3x3(mx,my,mz);
 float3 eye=mul(moonBasis,-k[6].xyz);
 float3 ray=mul(moonBasis,rd);
 float3 sun=mul(moonBasis,normalize(k[3].xyz));
 float stopAt=min(nearBody(rd,k[5]),nearBody(rd,float4(k[6].xyz,k[6].w*.992)));
 float3 energy=0;
 float tau=0;
 float pixel=frac(52.982*frac(dot(rd,float3(53.113,328.625,81.31))));
 [loop] for(int j=0;j<ventCount;j++){
    float a=clock-origins[j].w;
    if(a<=0.||a>=14.)continue;
    float3 up=origins[j].xyz;
    float3 east=strikes[j].xyz;
    float3 side=cross(up,east);
    float size=strikes[j].w*1.38;
    float thrust=1.-exp(-a*.84);
    float lengthKm=(32.+132.*thrust+48.*a)*size;
    float root=(71.+73.*thrust+6.*a)*size;
    float3 base=up*(k[6].w-19.);
    float3 mid=base+up*(lengthKm*.43);
    float bound=.70*lengthKm+root*1.61;
    float3 D=mid-eye;
    float along=dot(D,ray);
    float3 lateral=D-ray*along;
    float spanSq=bound*bound-dot(lateral,lateral);
    if(spanSq<0.)continue;
    float span=sqrt(spanSq);
    float start=max(0.,along-span);
    float stop=min(stopAt,along+span);
    if(stop<=start)continue;
    float3x3 local=float3x3(east,side,up);
    float3 O=mul(local,eye-base);
    float3 V=mul(local,ray);
    float stepKm=max(4.6,(stop-start)/35.);
    float life=smoothstep(0.,.52,a)*(1.-smoothstep(6.,14.,a));
    float jet=exp(-max(0.,a-.87)*.32);
    float3 seed=float3(j*13.2+5.,j*3.11-4.,j*6.452);
    float sunlit=saturate(.21+dot(up,sun));
    float backlit=pow(saturate(dot(sun,ray)),6.);
    float d=start+stepKm*(.445+.11*pixel);
    float trans=1.;
    float3 radiance=0.;
    [loop] for(int i=0;i<36&&d<stop;i++,d+=stepKm){
        float3 p=O+V*d;
        float z=p.z/lengthKm;
        if(z<-.09||z>1.31)continue;
        // Fan-shaped release with a steeper spine on one lip. Retain
        // parallax between the wide base and the high ballistic filaments.
        float h=max(0.,p.z);
        float2 sheet=p.xy-float2(.21*sin(4.14*j),.117*cos(1.91*j))*h;
        float2 spread=float2(root+.34*h,.21*root+.365*h);
        float2 xy=sheet/spread;
        float r2=dot(xy,xy);
        if(r2>2.2)continue;
        float3 flow=float3(sheet.x/(1.+.002*h),sheet.y/(.69+.0025*h),
                 (p.z-size*(46.*a+22.*thrust))/(1.+.076*a));
        float3 q=rot(flow*(.0124/size))+seed;
        float n=f3(q);
        float b=f3(rot(q*2.04)+1.76*n);
        float c=f3(rot(q*4.64)+.96*b+2.1);
        float grit=detail(.096*q+float3(n*.09,b*.074,c*.17));
        float turbulence=.92*(n-.5)+.68*(b-.5)+.46*(c-.5)+.91*(grit-.5);
        float spine=f3(float3(xy*float2(6.5,3.3),.21*z)+seed);
        float edge=1.-smoothstep(.31,1.05,r2-.85*turbulence);
        float top=1.-smoothstep(.26,.91,z-.55*turbulence-.65*(spine-.55)+.23*r2);
        float filament=.25+1.82*spine*spine;
        float ash=saturate(.48+1.57*turbulence+.23*spine);
        float body=ash*ash*top*edge;
        float pressure=exp(-h/max(8.,size*(28.+76.*thrust)));
        float seam=exp(-.94*xy.x*xy.x-3.8*xy.y*xy.y);
        float heat=saturate((.34+.72*pressure+.54*turbulence+.26*spine-.24*r2)*jet);
        float alongFront=exp(-z*z*2.3)*smoothstep(.36,.76,spine+.44*turbulence);
        heat=saturate(heat*.80+.36*alongFront*sqrt(jet));
        float3 powder=lerp(float3(.035,.042,.059),float3(.425,.391,.357),sunlit);
        powder*=.52+.72*grit+.74*backlit+.58*spine;
        powder+=float3(1.30,.286,.039)*sqrt(jet)*pressure;
        float3 ember=blackbody(heat*.93)*(.31+.76*seam+.34*grit);
        ember+=float3(1.,.185,.023)*alongFront*jet*(1.1+.68*spine);
        float density=(.019*body*filament+.021*jet*seam*pressure*edge)/size;
        float od=1.-exp(-stepKm*density*life/(1.+.10*a));
        radiance+=trans*od*(powder+ember);
        trans*=1.-od;
        if(trans<.012)break;
    }
    // Accumulate overlapping sheets without changing the result when a
    // pair of sources exchange order during a camera rotation.
    energy+=radiance;
    tau+=1.-trans;
 }
 if(tau<.00005)return 0;
 return float4(min(v[358].zzz,v[160].z*energy/tau),saturate(tau));
}

float4 main(In f):SV_Target {
 float clock=k[8].w;
 if(clock < -90.){
    float3 view=normalize(f.P.x*v[44].xyz+f.P.y*v[45].xyz+f.P.z*v[46].xyz+v[47].xyz);
    return release(view,clock+514.);
 }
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
