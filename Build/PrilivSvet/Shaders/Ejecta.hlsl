// Ballistic ejecta. Read the actual world position after the instance's
// vertex motion. Colour depends on distance from each collision, never
// on the view direction or where a particle lies on screen.
cbuffer View : register(b0){float4 v[359];};
cbuffer Priliv : register(b2){float4 k[26];};
Texture2D<float4> relief:register(t2);
Texture2D<float4> albedo:register(t3);
Texture2D<float4> orm:register(t4);
SamplerState sr:register(s0);
SamplerState sa:register(s1);
SamplerState so:register(s2);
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
float3 world(float3 p){
 float3 q=float3(.8660254*p.x-.50*p.y,.50*p.x+.8660254*p.y,p.z);
 return float3(.96592583*q.x-.25881905*q.z,q.y,.25881905*q.x+.96592583*q.z);
}
float umbra(float3 P,float3 L,float4 body){
 float3 to=body.xyz-P;
 float z=dot(to,L);
 float d=length(to-z*L)-body.w;
 float w=max(12.,z*.012);
 return 1.-smoothstep(0.,120.,z)*(1.-smoothstep(-w,w,d));
}
float3 bounce(float3 delta,float3 N,float3 normal,float age,float grain,float3 rock){
 float t=smoothstep(-.45,.84,age)*(1.-smoothstep(18.,39.,age));
 if(t<=0.)return 0.;
 float3 d=world(normal)*(k[5].w+124.)-delta;
 float r=max(1.,length(d));
 float facing=saturate(.18+.82*dot(d/r,N));
 // The surface horizon cuts off fragments on the opposite hemisphere.
 float height=length(delta)-k[5].w;
 float gate=saturate((height+950.-dot(-d,delta)/length(delta))*.002);
 float lumen=t*gate;
 float w=lumen/(1.+r*r*.00000073);
 float3 light=rock*float3(3.92,1.27,.36)*w*(.052+.95*facing);
 // Superheated melt droplets cool rapidly as they leave the curtain.
 float melt=exp2(-r*.00161)*lumen*grain;
 light+=float3(6.1,1.15,.051)*melt*(.19+.93*facing);
 light+=float3(12.,5.,.8)*melt*melt;
 return light;
}
Out main(In f){
 float4 ws=f.P.x*v[44]+f.P.y*v[45]+f.P.z*v[46]+v[47];
 float3 p=.01*ws.xyz/max(1.e-12,ws.w);
 float3 V=-normalize(p),L=normalize(k[3].xyz);
 float3 G=normalize(f.N.xyz),T=normalize(f.T.xyz),B=normalize(cross(G,T))*f.N.w;
 float2 uv=f.UV.xy;
 float2 xy=relief.Sample(sr,uv).rg*2.-1.;
 float3 N=normalize(G*sqrt(max(.008,1.-dot(xy,xy)))+xy.x*T+xy.y*B);
 float3 delta=p-k[5].xyz;
 float3 E=-normalize(delta);
 float3 base=albedo.Sample(sa,uv).rgb;
 float ao=.14+.86*orm.Sample(so,uv).r;
 float3 rock=base*ao;
 float shadow=umbra(p,L,k[5])*umbra(p,L,k[6]);
 float3 sun=k[4].rgb*k[4].w*shadow;
 float3 sky=k[7].rgb*k[7].w*(.07+.93*saturate(dot(E,N)));
 float3 rgb=rock*(sun*saturate(dot(L,N))+sky+float3(.023,.04,.067));
 float rim=pow(1.-saturate(dot(N,V)),3.);
 rgb+=rim*(.035*sky+.044*sun*saturate(dot(N,L)+.075))*ao;
 // Instance index is constant throughout each flight, including in pause.
 uint u=uint(f.id)*747796405u+2891336453u;
 u=((u>>((u>>28)+4u))^u)*277803737u;
 float grain=smoothstep(.54,1.,float(((u>>22)^u)&65535u)/65535.);
 float age=k[8].w;
 float life=max(0.,f.UV.z);
 float remaining=max(0.,f.UV.w);
 float mineral=saturate(.46+.92*(orm.Sample(so,uv).g-.48)+.67*xy.x-.47*xy.y);
 // Broken edges cool much faster in the first few seconds of flight.
 float retained=exp2(-life*(.24+.47*mineral));
 float peak=grain*(.14+mineral)*retained;
 [branch] if(age>-.1){
    // The new pieces launched at the contacts retain a small amount
    // of heat, even as they separate from the main column of vapour.
    float fresh=peak*peak*step(-.1,age-life)*(.23+.77*ao);
    rgb+=float3(1.39,.164,.024)*fresh+float3(.93,.411,.132)*fresh*fresh;
    // The oblique strikes at 8:49 and 8:59 use the same terrain events
    // as the ocean, so their bounce light follows the moving horizon.
    if(age>13.&&age<33.){
        float4 mark=age<22.?k[15]:k[10];
        float strength=smoothstep(-.35,.38,mark.w)*(1.-smoothstep(.73,4.7,mark.w));
        float3 target=world(mark.xyz)*(k[5].w+56.)-delta;
        float d2=dot(target,target);
        float cover=1./(1.+d2*.000018);
        float diffuse=saturate(.29+.77*dot(target*rsqrt(max(1.,d2)),N));
        rgb+=float3(4.38,1.57,.42)*rock*cover*strength*(.22+.78*diffuse);
        rgb+=float3(1.78,.314,.027)*cover*strength*grain*(.21+.89*mineral);
    }
 }
 // A brief aerodynamic orange rim precedes the last surface crossing.
 float entry=(1.-smoothstep(.025,1.22,remaining))*(1.-smoothstep(12.,161.,length(delta)-k[5].w));
 rgb+=float3(.84,.141,.019)*entry*(.19+grain)*(.21+.76*rim+.69*mineral);
 // Incandescent splinters leave the fissure on a much shorter cooling
 // curve than the underlying rock. Light remains on the Moon-facing edge.
 [branch] if(age < -91. && age > -193.){
    float phase=age+131.;
    float3 dc=p-k[6].xyz;
    float away=max(0.,length(dc)-k[6].w);
    float plume=exp2(-away*.0041);
    float boost=smoothstep(-7.,1.2,phase)*(1.-smoothstep(5.,24.,phase));
    float speck=.24+.76*mineral;
    float ember=plume*(.11+1.02*boost)*grain*grain*(.11+.89*speck)*(.37+.92*retained);
    float nl=saturate(dot(-normalize(dc),N));
    rgb+=rock*float3(3.8,.81,.154)*boost*plume*(.11+nl);
    rgb+=float3(1.,.19,.031)*ember*(.63+2.1*nl)+float3(2.5,.91,.16)*ember*ember;
 }
 rgb+=bounce(delta,N,k[8].xyz,age,grain,rock);
 rgb+=bounce(delta,N,k[16].xyz,age-42.,grain,rock);
 rgb+=bounce(delta,N,k[17].xyz,age-89.,grain,rock);
 Out o;
 o.colour=float4(min(v[358].zzz,max(0.,rgb)*v[160].z),0.);
 o.a=o.b=o.c=0;
 return o;
}
