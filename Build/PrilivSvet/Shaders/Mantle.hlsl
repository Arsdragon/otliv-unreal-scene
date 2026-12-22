// Freshly opened faces. Evaluate the mineral field in the original solid's
// coordinates, including on the moving pieces. Directions and heating from
// the surface below use the current world transform.
cbuffer View : register(b0) {float4 v[359];};
cbuffer GPUScene : register(b1) {uint4 tile;};
cbuffer Priliv : register(b2) {float4 k[26];};
StructuredBuffer<float4> instances:register(t0);
StructuredBuffer<float4> primitives:register(t1);
Texture2D<float4> stone:register(t2);
SamplerState smp:register(s0);
struct In {
 centroid float4 T:TEXCOORD10;
 centroid float4 N:TEXCOORD11;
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
void frame(uint id,float3 world,out float3 local,out float3x3 basis) {
 // Each fracture is one static mesh component. Use its primitive rotation
 // with a uniform scale of one visual Moon radius per 173740 world units.
 uint item=(id>>tile.x)*tile.z+(id&tile.y);
 uint p=(asuint(instances[item].x)&0xfffff)*44;
 float3 origin=primitives[p+1].xyz+instances[item+(2u<<tile.x)].xyz;
 basis=float3x3(normalize(primitives[p+5].xyz),
                 normalize(primitives[p+6].xyz),
                 normalize(primitives[p+7].xyz));
 float3 offset=world-v[128].xyz+(v[125].xyz*2097152.-origin);
 float size=length(primitives[p+5].xyz);
 float radius=(size>.33 ? size : rcp(max(.0001,size)));
 local=mul(basis,offset)*(.0002/max(.002,radius));
}
float3 irregular(float3 p,float3 w){
 return stone.Sample(smp,p.yz).rgb*w.x
       +stone.Sample(smp,p.zx).gbr*w.y
       +stone.Sample(smp,p.xy).brg*w.z;
}
float3 turn(float3 p){
 return float3(.80*p.y+.60*p.z,-.80*p.x+.36*p.y-.48*p.z,-.60*p.x-.48*p.y+.64*p.z);
}
float3 weight(float3 n){
 float3 w=n*n; w*=w;
 return w/(w.x+w.y+w.z+.00001);
}
float3 exposed(float3 p,float3 normal,float3 V,uint id){
 float3 pos; float3x3 m;
 frame(id,p,pos,m);
 float3 N=dot(V,normal)>0. ? normal : -normal;
 float3 nr=mul(m,N);
 float3 veins=irregular(pos*.211+float3(.13,.28,.33),weight(nr));
 float3 stones=irregular(turn(pos)*1.79+.011*veins,weight(turn(nr)));
 float3 fines=irregular(pos*7.24-.014*stones,weight(nr));
 // Strata run across the thickness of the plate. Iron-rich pockets
 // preferentially fracture at discontinuities in this field.
 float relief=.60*veins.g+.28*stones.b+.12*fines.r;
 float grit=saturate(.53+(relief-.475)*2.68+.81*(stones.r-.47)+.52*(fines.r-.45));
 float shell=length(pos);
 float depth=1.-smoothstep(.23,1.,shell);
 float cavity=saturate((.5-relief)*5.+.12);
 float seam=abs(veins.b+stones.r*.28+fines.r*.09-.642);
 float cut=1.-smoothstep(.001,.011+fwidth(seam)*.38,seam);
 // Perturb a low relief along the image derivative basis. The underlying
 // object-space chart is stationary when the camera pans and rolls.
 float3 dp=ddx(p),dq=ddy(p);
 float3 a=cross(dq,N),b=cross(N,dp);
 float det=dot(dp,a);
 float3 grad=(a*ddx(relief)+b*ddy(relief))*sign(det);
 float3 n=normalize(N-grad*(1280./max(1.,abs(det))));
 float3 L=normalize(k[3].xyz);
 float3 delta=p*.01-k[5].xyz;
 float altitude=max(length(delta)-k[5].w,0.);
 float3 nadir=-normalize(delta);
 float4 sun=k[4];
 float lit=saturate(dot(L,n));
 float nl=saturate(.21+.82*dot(nadir,n));
 float rim=pow(saturate(1.-dot(V,n)),3.);
 float3 sky=float3(.051,.093,.166)+k[7].rgb*k[7].w*(.19+.86*nl);
 float3 flux=lit*sun.rgb*sun.w*k[1].z+sky;
 float3 rock=lerp(float3(.027,.028,.035),float3(.145,.138,.133),grit);
 float3 rgb=flux*rock*(.92-.52*cavity)*(.88-.43*cut);
 rgb+=float3(.086,.115,.159)*rim*(.33+.68*lit)*(1.-cavity);
 float time=k[8].w;
 float age=time-(time<40.5 ? 0. : time<86. ? 42. : 89.);
 float quenched=1.-smoothstep(4.,33.,max(0.,time-6.));
 float entry=smoothstep(-1.,1.45,age)*(1.-smoothstep(16.,38.,age));
 float heat=entry*exp(-altitude/635.);
 float pressure=heat*(.23+.91*nl);
 // Bounce from hot vapour is a broad source underneath the broken piece.
 rgb+=rock*pressure*(float3(5.6,1.21,.24)+heat*float3(10.7,4.8,1.9));
 float window=saturate(k[0].w*.10+.37*entry);
 float vein=cut*(.2+.8*grit)*saturate((.47-stones.g)*7.+.41);
 float melt=(vein+.25*cavity*cavity)*saturate(.059+.9*depth)*(.18+.82*quenched);
 melt*=window*(.62+.95*stones.g);
 // Shallow hot veins cool first when they meet vacuum. The insulated
 // interior remains incandescent for longer in the wider openings.
 float stage=time+131.;
 float onset=smoothstep(-4.4,1.9,stage);
 float fissure=onset*(1.-smoothstep(6.,65.,stage));
 float soot=saturate(.42+(grit-.4)*.73+.57*cavity+.31*stones.b);
 float veinsHot=(.18+.82*smoothstep(.04,.85,soot))*fissure;
 float strata=saturate(.52+.74*(stones.g-.39)-.67*(fines.b-.48));
 float lobe=saturate(.27+1.13*depth+.23*strata-.31*grit);
 float torn=pow(saturate(1.-abs(grit*.79+fines.b*.21-.52)*4.3),2.);
 float fracture=saturate(1.45*(.73*stones.r+.27*fines.b-.298));
 float rip=veinsHot*lobe*(.013+.29*torn+1.02*vein+.25*cavity)*(.29+1.73*fracture);
 rgb+=float3(1.14,.18,.026)*rip;
 rgb+=float3(.51,.29,.07)*rip*rip;
 rgb+=float3(1.26,.133,.011)*melt;
 rgb+=float3(1.03,.23,.021)*pow(max(0.,heat),1.5)*(.22+1.63*vein);
 // Fresh impacts break through old, cooled rock. Exposed mineral bands
 // catch the contact flash and the smallest rivulets cool first.
 float opening=smoothstep(.15,2.8,age)*(1.-smoothstep(6.5,17.,age));
 float jet=opening*exp2(-altitude*.00083);
 float fleck=saturate(.32+.89*(veins.r-.5)+1.61*(stones.g-.41)+1.1*(fines.b-.47));
 float pocket=pow(saturate(.43*torn+.51*fleck+.43*cavity+.26*strata),3.1);
 float flow=jet*(.41+1.44*depth)*(.32+1.68*fleck);
 rgb+=float3(.093,.038,.019)*jet;
 rgb+=float3(1.54,.198,.018)*flow*(.27*vein+.18*pocket+.075*torn);
 rgb+=float3(1.76,.61,.086)*flow*vein*pocket;
 // Radiance reflected at the two smaller, earlier contacts.
 [branch] if(time>14.8&&time<31.5) {
    float4 p0=time<22.?k[15]:k[10];
    float3 dp0=float3(.8660254*p0.x-.5*p0.y,.5*p0.x+.8660254*p0.y,p0.z);
    float3 dir0=normalize(float3(.96592583*dp0.x-.25881905*dp0.z,dp0.y,.25881905*dp0.x+.96592583*dp0.z));
    float3 hotPoint=(k[5].w+68.)*dir0-delta;
    float sep=length(hotPoint);
    float falloff=rcp(1.+sep*sep*.000013);
    float pulse=smoothstep(-.21,.31,p0.w)*(1.-smoothstep(.6,4.92,p0.w));
    float facing=saturate(.18+dot(n,hotPoint/max(1.,sep)));
    rgb+=float3(2.43,.491,.077)*falloff*pulse*(.071+.76*facing+.27*falloff);
 }
 return rgb;
}
Out main(In f){
 float4 wp=f.P.x*v[44]+f.P.y*v[45]+f.P.z*v[46]+v[47];
 float3 p=wp.xyz/max(1.e-12,wp.w);
 float3 rgb=exposed(p,normalize(f.N.xyz),-normalize(p),f.id);
 Out o;
 o.colour=float4(min(v[358].zzz,max(rgb,0)*v[160].z),0.);
 o.a=o.b=o.c=0;
 return o;
}
