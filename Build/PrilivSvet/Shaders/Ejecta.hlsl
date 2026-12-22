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
// Smooth value noise in the pre-impact rest frame. All the new
// surfaces share this domain, even after their pivots have separated.
float grain3(float3 p){
 float3 u=frac(p);
 p=floor(p);
 u=u*u*(3.-2.*u);
 float4 h=dot(p,float3(1.,137.,59.))+float4(0.,1.,137.,138.);
 float4 a=frac(h*.1031),b=frac((h+59.)*.1031);
 a*=a+33.33; b*=b+33.33;
 a=frac(a*(a+a)); b=frac(b*(b+b));
 float4 c=lerp(a,b,u.z);
 return lerp(lerp(c.x,c.y,u.x),lerp(c.z,c.w,u.x),u.y);
}
float3 rotateChart(float3 p){
 return float3(.80*p.y+.60*p.z,-.80*p.x+.36*p.y-.48*p.z,-.60*p.x-.48*p.y+.64*p.z);
}
float3 splinter(float3 rest,float3 p,float3 G,float3 V,float3 L,float3 delta,float3 sun,float life,float2 source){
 float3 dx=ddx(p),dy=ddy(p);
 float3 plane=cross(dx,dy);
 plane*=rsqrt(max(1.e-18,dot(plane,plane)));
 plane*=dot(plane,V)<0.?-1.:1.;
 G=dot(G,plane)<0.?-G:G;
 float3 N=normalize(lerp(plane,G,.37));
 float3 chart=rest*.0141;
 float strata=grain3(chart);
 float band=grain3(rotateChart(chart)*2.37+strata*.73);
 float chips=grain3(chart*5.43+band*.66);
 float sand=grain3(rotateChart(chart)*12.1+chips*.67);
 float fine=grain3(chart*27.4+strata*.51);
 float relief=.42*strata+.26*band+.17*chips+.10*sand+.05*fine;
 float seam=abs(.58*strata+.27*band+.15*chips-.51);
 float cut=1.-smoothstep(.001,.014+fwidth(seam)*.25,seam);
 float grit=saturate(.45+(relief-.5)*2.6+.44*(sand-.5)+.51*(fine-.5));
 float cavity=saturate(.38+(relief-.52)*2.5);
 float3 a=cross(dy,N),b=cross(N,dx);
 float det=dot(dx,a);
 float3 grad=(a*ddx(relief)+b*ddy(relief))*sign(det);
 float3 n=normalize(N-grad*(12.8/max(.0001,abs(det))));
 float3 rock=lerp(float3(.023,.024,.033),float3(.146,.144,.146),grit)*(.97-.52*cavity)*(.91-.53*cut);
 float lit=saturate(dot(n,L))*smoothstep(-.14,.23,dot(plane,L));
 float nl=saturate(.21-.81*dot(normalize(delta),n));
 float edge=pow(saturate(1.-dot(n,V)),3.);
 float3 sky=float3(.048,.086,.159)+k[7].rgb*k[7].w*(.19+.86*nl);
 float3 rgb=rock*(sky+sun*lit);
 rgb+=float3(.069,.091,.131)*edge*(.25+.75*lit)*(1.-cavity);
 // Keep a dark crust between molten seams. A front sweeps out from
 // the contact, then cracks cool faster than warm buried material.
 float zone=exp2(-max(0.,source.x)*.005-source.y*.00098);
 float front=smoothstep(-.12,.16,life-source.y*.00095);
 float hot=exp2(-life*.51)*zone;
 float echo=exp2(-life*.16)*zone;
 float melt=pow(saturate((band-.36)*1.43+.27*chips+.16*fine),2.);
 float fleck=(.82*cut+.43*pow(cavity,3.)+.041)*melt;
 float window=front*(.13+.87*zone);
 float pulse=window*exp2(-life*(.40+.74*chips));
 rgb+=float3(2.22,.343,.046)*fleck*pulse+float3(.54,.076,.015)*fleck*echo;
 rgb+=float3(4.13,.98,.27)*rock*(.07+.93*nl)*hot;
 float alt=max(0.,length(delta)-k[5].w);
 float air=exp2(-alt*.0061)*(.075+.91*nl);
 rgb+=float3(.129,.023,.005)*air*(.24+1.26*grit);
 return rgb;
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
 bool solid=f.UV.w<0.;
 uint u=(solid?uint(-f.UV.w):uint(f.id))*747796405u+2891336453u;
 u=((u>>((u>>28)+4u))^u)*277803737u;
 float grain=smoothstep(.54,1.,float(((u>>22)^u)&65535u)/65535.);
 float age=k[8].w;
 float life=max(0.,f.UV.z);
 float remaining=solid?512.:max(0.,f.UV.w);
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
 // A brief aerodynamic orange rim precedes the first surface contact.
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
 // Use the actual volume chart for macroscopic rocks. A uniform
 // temperature pulse across a whole slab would erase all surface detail.
 [flatten] if(solid){
    rgb=splinter(f.W,p,G,V,L,delta,sun,life,f.UV.xy);
 }
 Out o;
 o.colour=float4(min(v[358].zzz,max(0.,rgb)*v[160].z),0.);
 o.a=o.b=o.c=0;
 return o;
}
