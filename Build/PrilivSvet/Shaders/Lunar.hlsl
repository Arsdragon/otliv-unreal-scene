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
 float grit=(1.-smoothstep(0.,.81*w,mask.g))*(1.-smoothstep(w,4.*w,mask.r));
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
 Out o;
 o.colour=float4(min(max(0,col)*v[160].z,v[358].zzz),0);
 o.a=o.b=o.c=0;
 return o;
}
