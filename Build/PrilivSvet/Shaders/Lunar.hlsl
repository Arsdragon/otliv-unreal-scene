// Outside of the lunar crust. All clocks and kilometre vectors are supplied
// by the scene. The Moon can be inspected from either side of the terminator.
cbuffer View : register(b0){float4 v[359];};
cbuffer Priliv : register(b2){float4 k[26];};
cbuffer Material : register(b3){float4 m[2];};
Texture2D<float4> relief:register(t2);
Texture2D<float4> rock:register(t3);
Texture2D<float4> fault:register(t4);
Texture2D<float4> grains:register(t5);
Texture2D<float4> heightmap:register(t6);
SamplerState sr:register(s0);
SamplerState sa:register(s1);
SamplerState sf:register(s2);
SamplerState sg:register(s3);
SamplerState sh:register(s4);
struct In {
 centroid float4 T:TEXCOORD10;
 centroid float4 N:TEXCOORD11;
 float4 UV:TEXCOORD0;
 nointerpolation uint id:INSTANCE_ID;
 float3 W:TEXCOORD9;
 float4 P:SV_Position;
 bool face:SV_IsFrontFace;
};
struct Out {
 float4 colour:SV_Target0;
 float4 a:SV_Target1;
 float4 b:SV_Target2;
 float4 c:SV_Target3;
};
// Self shadow over the altimetry atlas. The tangent basis and texture use
// the same longitude direction. Near the poles bound the angular step.
float shade(float2 uv,float sunHeight,float2 delta) {
 float shade=0;
 if(sunHeight>-.03&&sunHeight<.72) {
    float ll=max(.001,length(delta));
    float2 trace=delta*float2(.159155/max(.055,sin(uv.y*3.141593)),.31831)/ll;
    float rise=max(0.,sunHeight)/ll;
    float origin=heightmap.SampleLevel(sh,uv,0).r;
    [loop] for(int i=1;i<=13;i++) {
       float step=.00044*pow((float)i,1.786);
       float sampleHeight=heightmap.SampleLevel(sh,uv+trace*step,.208*i).r;
       float dh=.011326*(sampleHeight-origin)-rise*step;
       shade=max(shade,smoothstep(.000016,.000191,dh));
    }
 }
 return 1.-shade;
}
// Crew vehicle. A separate UV chart for each surface finish allows metal,
// glazed and ceramic parts to share the opaque celestial pass.
float3 orbiter(float2 footprint,float2 uv,float3 N,float3 V,float3 L) {
 float2 st=float2((frac(uv.x)-.035)/.93,uv.y);
 int id=(int)floor(uv.x)-4;
 float incidence=saturate(dot(N,L));
 float view=saturate(dot(N,V));
 float3 ref=reflect(-V,N);
 float3 earth=normalize(k[5].xyz);
 float3 n=normalize(k[8].xyz);
 float3 z=float3(.8660254*n.x-.50*n.y,.50*n.x+.8660254*n.y,n.z);
 float3 axis=float3(.96592583*z.x-.25881905*z.z,z.y,.25881905*z.x+.96592583*z.z);
 float3 flame=normalize(k[5].xyz+k[5].w*axis);
 float age=k[8].w;
 float flash=smoothstep(-.76,.52,age)*(1.-smoothstep(10.,31.,age));
 float facing=saturate(.1+.90*dot(N,flame));
 float gleam=pow(saturate(dot(N,normalize(L+V))),id==3 ? 146. : 43.);
 float litEarth=saturate(.13+dot(N,earth));
 float rim=pow(1.-view,4.);
 float3 sky=float3(.015,.029,.063)+float3(.196,.355,.51)*smoothstep(.4,.88,dot(earth,ref));
 float3 gas=float3(1.,.29,.088)*flash;
 sky+=2.1*gas*pow(saturate(dot(flame,ref)),15.);
 float2 grid=st*float2(25.,10.);
 float2 divider=abs(frac(grid-.5)-.5);
 float2 span=max(footprint,.002);
 float2 seam=(1.-smoothstep(.013,.016+span,divider))*(1.-smoothstep(.24,.68,span));
 float panel=max(seam.x,seam.y);
 float mark=frac(sin(dot(floor(grid),float2(98.1,317.2)))*8491.);
 float3 skin=float3(.43,.456,.498)*(.87+.14*mark-.29*panel);
 float3 tile=float3(.026,.029,.042)*(.72+.57*mark-.47*panel);
 float3 base=id==0 ? skin : id==1 ? tile : id==2 ? float3(.016,.021,.031) :
             id==3 ? float3(.005,.024,.05) : id==4 ? float3(.245,.287,.35) :
             id==5 ? float3(.041,.043,.057) : id==6 ? float3(.006,.007,.009) :
             id==7 ? float3(.041,.144,.245) : float3(.138,.134,.131);
 float3 direct=k[4].rgb*k[4].w*incidence;
 float3 blue=float3(.051,.068,.097)+float3(.076,.145,.213)*litEarth;
 float spec=id==3 ? .73 : id==4||id==8 ? .36 : .057;
 float3 lit=base*(direct+blue+gas*(.057+.91*facing));
 lit+=lerp(spec,.36,rim)*(sky+gleam*float3(1.67,1.52,1.11));
 if(id==6)lit*=.18;
 if(id==9)lit=float3(5.,.048,.013);
 if(id==10)lit=float3(.029,2.55,1.07);
 if(id==11)lit=float3(.68,1.25,1.95);
 return lit;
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
Out main(In f) {
 float4 ws=f.P.x*v[44]+f.P.y*v[45]+f.P.z*v[46]+v[47];
 float3 R=ws.xyz/max(1.e-12,ws.w);
 float3 V=-normalize(R),L=normalize(k[3].xyz);
 float3 G=normalize(f.N.xyz),T=normalize(f.T.xyz),B=normalize(cross(G,T))*f.N.w;
 float2 uv=f.UV.xy;
 float2 footprint=fwidth(uv)*float2(25./.93,10.);
 [branch] if(uv.x>3.){
     Out craft;
     float3 rgb=orbiter(footprint,uv,G,V,L);
     craft.colour=float4(min(max(0.,rgb)*v[160].z,v[358].zzz),0.);
     craft.a=craft.b=craft.c=0;
     return craft;
 }
 float2 nv=relief.Sample(sr,uv).rg*2.-1.;
 float3 N=normalize(G*sqrt(max(.006,1-dot(nv,nv)))+m[0].x*(nv.x*T+nv.y*B));
 float mu=dot(G,L),vis=saturate(dot(V,G)),illum=saturate(dot(N,L));
 float occlusion=shade(uv,mu,float2(dot(T,L),dot(B,L)));
 float3 soil=rock.Sample(sa,uv).rgb;
 float lum=dot(soil,float3(.299,.587,.114));
 float3 albedo=soil*float3(1.18,1.17,1.13)*clamp(.69+lum*1.85,.69,1.32);
 float3 mask=fault.Sample(sf,uv).rgb;
 float3 sand=grains.Sample(sg,uv*float2(12.,6.)).rgb;
 float grain=grains.Sample(sg,uv*float2(43.,21.5)).r;
 float3 eyeEarth=normalize(k[5].xyz-k[6].xyz);
 float3 fromEarth=R*.01-k[5].xyz;
 float altitude=max(length(fromEarth)-k[5].w,0.);
 float3 towardSurface=-normalize(fromEarth);
 float reach=saturate((10000.-length(k[6].xyz-k[5].xyz))/2100.);
 float incidence=saturate(dot(N,eyeEarth));
 float moonlight=saturate(dot(N,V));
 float bounce=saturate(.24+dot(N,eyeEarth)*.67+moonlight*.15);
 float soft=lerp(.85*incidence+.15*saturate(dot(G,eyeEarth)+.2),bounce,.35+.65*reach);
 float balance=lerp(.65,1.0,moonlight);
 float ls=.34+1.08/(.5+saturate(mu)+vis);
 float3 direct=k[4].rgb*k[4].w*illum*occlusion*ls*k[1].z*smoothstep(-.02,.035,mu);
 float3 indirect=k[7].rgb*k[7].w*soft*balance*(1.-.38*reach);
 float3 nearSky=float3(.083,.116,.164)*reach*(.48+.50*moonlight)*(.68+.5*sand.g);
 float3 col=albedo*(direct+indirect+nearSky);
 // Narrow grazing sunlight on the highest rims. No halo on the far side.
 float grazing=pow(1-vis,4.1)*smoothstep(-.21,.52,mu);
 col+=float3(.64,.58,.49)*grazing*occlusion*k[1].z*reach;
 // Heating is limited to the leading hemisphere. Cracks in cold areas
 // remain dark even as the base of the disc is being vaporised.
 float t=k[8].w;
 float age=t-(t<40.5 ? 0. : t<86. ? 42. : 89.);
 float hot=smoothstep(-.92,1.2,age)*(1.-smoothstep(19.,40.,age));
 float pressure=exp(-max(0.,altitude+60.*(sand.g-.5))/(280.+180.*saturate(age/14.)));
 float angle=saturate(.28+.89*dot(N,towardSurface));
 float fire=hot*angle*pressure;
 float width=max(0.,k[0].z)*saturate(k[0].z*2.8+1.-1.2*mask.b);
 float w=max(.0001,width*(.62+.18*sand.b+.74*fire));
 float seam=1.-smoothstep(.20*w,w,mask.r);
 float grit=(1.-smoothstep(0.,.81*w,saturate(mask.g*2.198)))*(1.-smoothstep(w,4.*w,mask.r));
 float fissure=saturate(seam+.46*grit)*smoothstep(.001,.07,width);
 float depth=1.-smoothstep(0.,.49*w,mask.r);
 float az=saturate((1.-mask.b)*1.12+.44*(sand.b-.6));
 float molten=pow(saturate(depth),2.1)*saturate((w-.09)*3.6)*az;
 float red=molten*(.42+.71*sand.r+.39*grain)*max(k[0].w,8.*hot)*(.039*(1.-hot)+.0016+fire*1.25);
 col*=1.-.84*fissure;
 col+=float3(1.,.155,.023)*red+float3(.88,.565,.15)*smoothstep(1.75,4.7,red)*red*.39;
 float3 radiance=albedo*(float3(4.1,.77,.14)+float3(8.,3.3,.5)*fire*fire);
 col+=radiance*fire*(.58+.6*sand.g+.29*grain)*(.85+fissure*.85);
 col+=float3(.075,.015,.005)*exp(-altitude/620.)*hot;
// No global flash. The heat moves along the original branches and only
// their exposed margins return a warm glow to the neighbouring regolith.
 [branch] if(t < -87. && t > -194.) {
    float tick=t+514.;
    float3 xAxis=normalize(k[16].xyz),yAxis=normalize(k[17].xyz);
    float3 n=normalize(R*.01-k[6].xyz);
    float3 siteN=mul(float3x3(xAxis,yAxis,cross(xAxis,yAxis)),n);
    float flux=0.;
    [loop] for(int i=0;i<ventCount;i++){
        float dt=tick-origins[i].w;
        if(dt< -1.85||dt>12.)continue;
        float d2=dot(siteN-origins[i].xyz,siteN-origins[i].xyz);
        float w=1./(.36+strikes[i].w);
        float lag=dt-sqrt(d2)*4.2*w;
        float ignition=smoothstep(-1.21,.36,lag)*exp2(-.63*max(0.,lag));
        flux+=ignition*exp2(-d2*27.*w*w)*strikes[i].w;
    }
    float fault=saturate(1.-mask.r*(1.29+.46*grain));
    float rough=saturate(.55+2.26*(sand.g-.52)+1.43*(grain-.47)-.37*sand.b);
    float rise=smoothstep(355.,381.,tick);
    float pulse=flux*(.86+1.25*rough)*smoothstep(.065,.37,width)*(.36+.64*rise);
    float ember=saturate(.62*fault+.74*depth+.092*fault*grit);
    float crest=pulse*ember*ember*(.45+1.22*az)*(.63+.79*rough);
    col+=float3(1.12,.126,.012)*crest;
    col+=float3(.65,.39,.095)*crest*crest*.11;
    col+=float3(.89,.28,.076)*albedo*pulse*(.067+1.46*fault);
 }

 // The upper green band follows the physical cut. Initial shock
 // acceleration is slow enough to see a front racing up the first slab.
 [branch] if(age>0.&&age<14.){
    float3 u=t<40.5 ? k[8].xyz : t<86. ? k[16].xyz : k[17].xyz;
    float3 a=float3(.8660254*u.x-.50*u.y,.50*u.x+.8660254*u.y,u.z);
    float3 up=normalize(float3(.96592583*a.x-.25881905*a.z,a.y,.25881905*a.x+.96592583*a.z));
    float gap=length(fromEarth-k[5].w*up);
    float fast=step(40.5,t);
    float hotEdge=saturate((mask.g-.515)*2.22);
    float gritMix=1.93*(sand.g-.43)+2.21*(grain-.47)+.71*(sand.r-.39);
    float rug=saturate(.39+gritMix);
    float front=age-.18-gap*lerp(.00204,.00093,fast)+.58*(rug-.35)+.41*(mask.b-.58);
    float opened=age-lerp(4.51,.29,fast)-gap*.00079;
    float onset=smoothstep(-.12,.86,front);
    float pressure=onset*exp2(-max(0.,opened-.32)*.93);
    float spread=smoothstep(270.,2050.,gap);
    pressure*=1.-smoothstep(1660.,3020.,gap);
    pressure*=1.-smoothstep(7.8,13.8,age);
    pressure*=lerp(1.,.49,spread)*(1.-smoothstep(550.,1370.+720.*fast,altitude));
    float s=hotEdge*(.79+.46*rug);
    float crack=smoothstep(.42,.96,s);
    float crust=saturate(.69-1.8*(grain-.35)+.53*(sand.b-.53));
    float flow=crack*(.055+.67*rug+.56*rug*rug)*pressure;
    float core=flow*flow*(.46+.84*grain);
    // Cool sections remain as crushed seams between glowing pockets.
    col*=1.-(.57+.37*crust)*onset*crack*(1.-smoothstep(3.,7.,age));
    col+=float3(1.81,.17,.020)*flow+float3(1.32,.91,.25)*core*core;
    col+=albedo*float3(2.09,.48,.126)*s*pressure*(.34+.83*rug);
 }

 // Radiance reflected at the two smaller, earlier contacts.
 [branch] if(t>14.8&&t<31.5) {
    float4 p0=t<22.?k[15]:k[10];
    float3 dp0=float3(.8660254*p0.x-.5*p0.y,.5*p0.x+.8660254*p0.y,p0.z);
    float3 dir0=normalize(float3(.96592583*dp0.x-.25881905*dp0.z,dp0.y,.25881905*dp0.x+.96592583*dp0.z));
    float3 hotPoint=(k[5].w+68.)*dir0-fromEarth;
    float sep=length(hotPoint);
    float falloff=rcp(1.+sep*sep*.000013);
    float pulse=smoothstep(-.21,.31,p0.w)*(1.-smoothstep(.6,4.92,p0.w));
    float facing=saturate(.18+dot(N,hotPoint/max(1.,sep)));
    col+=float3(2.43,.491,.077)*falloff*pulse*(.071+.76*facing+.27*falloff);
 }
 Out o;
 o.colour=float4(min(max(0,col)*v[160].z,v[358].zzz),0);
 o.a=o.b=o.c=0;
 return o;
}
