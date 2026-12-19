// The five close flybys and the final shard have real-scale surfaces.
// Use centimetres for UE scene data and metres inside the body chart.
cbuffer View : register(b0){float4 v[359];};
cbuffer GPUScene : register(b1){uint4 tile;};
cbuffer Priliv : register(b2){float4 k[26];};
cbuffer Material : register(b3){float4 m[2];};
StructuredBuffer<float4> instances:register(t0);
StructuredBuffer<float4> primitives:register(t1);
Texture2D<float4> relief:register(t2);
Texture2D<float4> grit:register(t3);
Texture2D<float4> feldspar:register(t4);
Texture2D<float4> albedo:register(t5);
Texture2D<float4> orm:register(t6);
SamplerState sr:register(s0);
SamplerState sg:register(s1);
SamplerState sf:register(s2);
SamplerState sa:register(s3);
SamplerState so:register(s4);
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
void frame(uint id,float3 world,out float3 p,out float3x3 basis) {
 uint item=(id>>tile.x)*tile.z+(id&tile.y);
 uint idx=(asuint(instances[item].x)&0xfffff)*44;
 float3 origin=primitives[idx+1].xyz+instances[item+(2u<<tile.x)].xyz;
 basis=float3x3(normalize(primitives[idx+5].xyz),normalize(primitives[idx+6].xyz),
                normalize(primitives[idx+7].xyz));
 p=.01*mul(basis,world-v[128].xyz+(v[125].xyz*2097152.-origin));
}
float radial(float3 q){
 float2 st=q.xy/max(.0001,dot(abs(q),1.));
 if(q.z<0.)st=(1.-abs(st.yx))*float2(q.x<0.?-1.:1.,q.y<0.?-1.:1.);
 float2 uv=(1472.+256.*(1.+clamp(st,-.998,.998)))/2048.;
 return 9.+(11./3.)*dot(orm.SampleLevel(so,uv,0).rgb,1.);
}
float aperture(float3 pos,float3 L){
 // Finite angular size of the sun plus the depth footprint of the map.
 // Steepen the increments as the penumbra widens with occluder distance.
 float blocked=0.;
 float h=radial(pos);
 float reliability=1.-smoothstep(.21,.78,abs(length(pos)-h));
 float bias=clamp(h-length(pos),-.09,.125);
 [loop]for(int i=1;i<=24;i++){
    float s=.168*i+.023*i*i;
    float3 q=pos+L*s;
    float r=length(q);
    if(r>19.87||blocked>.999)break;
    float width=.108+.016*s;
    float over=radial(q)-r-bias*exp2(-s*1.8);
    blocked=max(blocked,smoothstep(.117-width*.5,.117+width*1.52,over));
 }
 return 1.-blocked*reliability;
}
float3 strata(float3 p,float3 n) {
 float3 u=n*n; u*=u;
 u=u/(u.x+u.y+u.z+.00001);
 return feldspar.Sample(sf,p.yz).rgb*u.x
       +feldspar.Sample(sf,p.zx).gbr*u.y
       +feldspar.Sample(sf,p.xy).brg*u.z;
}
float3 basalt(In f,float3 R){
 float3 L=normalize(k[3].xyz),V=-normalize(R);
 float3 G=normalize(f.N.xyz),T=normalize(f.T.xyz),B=normalize(cross(G,T))*f.N.w;
 float3 pos; float3x3 basis;
 frame(f.id,R,pos,basis);
 float3 localN=mul(basis,G);
 float range=length(R)*.01;
 bool hero=k[8].w>=132.8&&length(pos)>8.9&&length(pos)<20.1;
 float2 uv=f.UV.xy;
 float3 chips=strata(pos*float3(.174,.112,.238)+.31,localN);
 float3 gritfield=strata(pos*1.137+.018*chips,localN);
 float3 fine=strata(pos*6.13,localN);
 float2 nrm=relief.Sample(sr,uv).rg*2.-1.;
 float2 pattern=uv*max(2.,m[0].x);
 float2 rot=float2(.7986*pattern.x-.6018*pattern.y,.6018*pattern.x+.7986*pattern.y);
 float2 low=grit.Sample(sg,.37037*rot+.31).rg*2.-1.;
 float2 hi=grit.Sample(sg,pattern).rg*2.-1.;
 float2 extra=grit.Sample(sg,rot*2.723+.16).rg*2.-1.;
 float micro=.855-.59*smoothstep(24.,109.,range);
 float2 bump=lerp(low,hi,smoothstep(.28,.68,chips.g))+.32*extra;
 float2 xy=nrm*1.18+micro*bump;
 float3 N=normalize(G*sqrt(max(.28,1.-dot(nrm,nrm)))+xy.x*T+xy.y*B);
 float3 sampleBase=albedo.Sample(sa,uv).rgb;
 float3 masks=orm.Sample(so,uv).rgb;
 float area=.073+.927*pow(saturate(masks.x),1.01);
 // Discontinuous layers of basalt and exposed, brighter silicates. Let the
 // existing occlusion bake darken the floor of the fractures.
 float salt=saturate((.49*chips.y+.32*gritfield.x+.19*fine.z-.5)*3.4+.53);
 float seam=abs(chips.x+.24*gritfield.z+.082*fine.x-.586);
 float cut=1.-smoothstep(.0005,.012+.23*fwidth(seam),seam);
 float variation=.78+.405*salt+.19*(fine.y-.51)-.14*cut;
 float luma=dot(sampleBase,float3(.26,.61,.13));
 float3 base=lerp(luma.xxx,sampleBase,.40)*lerp(float3(.74,.773,.858),float3(1.,.999,.965),salt)*variation;
 float skyVisibility=saturate(dot(N,normalize(k[5].xyz))+.09);
 float3 sun=k[4].rgb*k[4].w;
 float3 sky=k[7].rgb*min(.66,k[7].w);
 float incidence=saturate(dot(N,L));
 float geom=smoothstep(-.073,.24,dot(G,L));
 float shadow=1.;
 // A remote fragment may have only the tiny, resident mips. The chart
 // starts in the streamed levels. Do not sample a coarser level as shape.
 uint width,height;
 orm.GetDimensions(width,height);
 float resolved=smoothstep(200.,960.,float(width))*(1.-smoothstep(47.,89.,range));
 [branch] if(hero&&resolved>0.&&incidence*geom>.001)
    shadow=lerp(1.,aperture(pos,mul(basis,L)),resolved);
 float direct=geom*shadow;
 float3 reflected=sky*(.071+.92*skyVisibility)+float3(.014,.025,.054);
 float3 rgb=base*(reflected*area+sun*incidence*direct*sqrt(area));
 float grazing=1.-saturate(dot(N,V));
 float gloss=pow(saturate(dot(N,normalize(L+V))),lerp(47.,16.,masks.g));
 rgb+=sun*direct*area*incidence*(.016+.068*salt)*gloss;
 rgb+=pow(grazing,3.)*(sky*skyVisibility*.148+sun*incidence*.063*direct)*area;
 // Dull red earthlight on the planet-facing rim as the final mass arrives.
 float3 planet=normalize(k[5].xyz);
 float hot=smoothstep(5.,101.,k[8].w);
 float facing=saturate(dot(N,planet)*1.07+.114);
 rgb+=float3(.96,.26,.069)*hot*area*facing*(base+.097*pow(grazing,2.17));
 return rgb;
}
Out main(In f){
 float4 ws=f.P.x*v[44]+f.P.y*v[45]+f.P.z*v[46]+v[47];
 float3 R=ws.xyz/max(1.e-12,ws.w);
 float3 rgb=basalt(f,R);
 Out o;
 o.colour=float4(min(v[358].zzz,max(0.,rgb)*v[160].z),0.);
 o.a=o.b=o.c=0;
 return o;
}
