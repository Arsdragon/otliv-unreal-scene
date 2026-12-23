// Three permutations of the DX11 instance vertex stage for M_FragD.
// TUMBLE_PASS 0 colour, 1 depth, 2 velocity. All three use the same
// fixed clock and rigid motion. Source positions are in centimetres.
#if TUMBLE_PASS==2
cbuffer View : register(b0){float4 v[171];};
cbuffer Motion : register(b2){uint4 frame;};
cbuffer Local : register(b3){uint4 local[7];};
cbuffer Priliv : register(b4){float4 k[3];};
Buffer<float> before : register(t4);
Buffer<float> coords : register(t5);
#else
cbuffer View : register(b0){float4 v[150];};
cbuffer Local : register(b2){uint4 local[7];};
cbuffer Priliv : register(b3){float4 k[3];};
#if TUMBLE_PASS==0
Buffer<float2> atlas : register(t4);
Buffer<float> coords : register(t5);
Buffer<float4> tangents : register(t6);
#else
Buffer<float> coords : register(t4);
#endif
#endif
cbuffer Scene : register(b1){uint4 tile;};
StructuredBuffer<uint> visible : register(t0);
StructuredBuffer<uint4> instances : register(t1);
StructuredBuffer<float4> custom : register(t2);
StructuredBuffer<float4> primitives : register(t3);
struct In {
 float4 p:ATTRIBUTE0;
 uint draw:ATTRIBUTE13;
 uint number:SV_InstanceID;
 uint vertex:SV_VertexID;
};
struct Out {
#if TUMBLE_PASS==0
 float4 tangent:TEXCOORD10;
 float4 normal:TEXCOORD11;
 float4 uv:TEXCOORD0;
 nointerpolation uint id:INSTANCE_ID;
 float3 original:TEXCOORD9;
#endif
 precise float4 pos:SV_POSITION;
#if TUMBLE_PASS==2
 float4 current:TEXCOORD6;
 float4 previous:TEXCOORD7;
 nointerpolation uint id:INSTANCE_ID;
#endif
 float clip:SV_ClipDistance;
};
struct Rigid {
 float3 row0,row1,row2,scale;
};
// Decode the signed scale and octahedral basis of a GPU Scene instance.
Rigid basis(uint4 a) {
 Rigid r;
 float2 d=(float2(a.x&65535,a.x>>16)-32768.)/32767.;
 float2 p=float2(d.x+d.y,d.x-d.y);
 float3 z=normalize(float3(p,2.-abs(p.x)-abs(p.y)));
 float2 adjust=z.xy/(1.+z.z);
 float3 e=float3(1,0,0)-float3(adjust,1.)*z.x;
 float3 f=float3(0,1,0)-float3(adjust,1.)*z.y;
 float t=(float(a.y&32767)-16384.)*.00004316100603;
 float s=sqrt(max(0.,1.-t*t));
 float3 x=(a.y&32768)!=0 ? s*e+t*f : t*e+s*f;
 float3 y=cross(z,x);
 float power=asfloat(((a.w>>16)<<23)+0xf8800000u);
 r.scale=(float3(a.z&65535,a.z>>16,a.w&65535)-32768.)*power;
 r.row0=x*r.scale.x;
 r.row1=y*r.scale.y;
 r.row2=z*r.scale.z;
 return r;
}
float3 transform(Rigid r,float3 x) {
 return x.x*r.row0+(x.y*r.row1+x.z*r.row2);
}
struct Spin { float3 axis; float co,si; };
Spin rotation(float3 velocity, float launch, float radius, float age) {
 // The seed belongs to the rock, even after a restart with a different
 // visible set. Small fragments have larger angular velocities.
 uint state=asuint(launch)*0x9E3779B9u+asuint(velocity.x)*0x7F4A7C15u;
 state^=state>>16u;
 state*=0x7FEB352Du;
 state^=state>>15u;
 float3 axis=float3(state&511u,(state>>9u)&511u,(state>>18u)&511u)-255.5;
 float speed=(.117+.0202*float(state>>27u))*rsqrt(1.+radius*.047);
 Spin r;
 r.axis=normalize(axis);
 sincos(age*speed,r.si,r.co);
 return r;
}
float3 turn(Spin r,float3 z) {
 return z*r.co+cross(r.axis,z)*r.si+r.axis*(dot(r.axis,z)*(1.-r.co));
}
float4 project(float3 pos,uint base){
 return pos.x*v[base]+pos.y*v[base+1]+pos.z*v[base+2]+v[base+3];
}
float3 move(float3 pos,uint base) {
 return float3(dot(float4(pos,1),primitives[base+14]),
               dot(float4(pos,1),primitives[base+15]),
               dot(float4(pos,1),primitives[base+16]));
}
#include "Returns.hlsl"
// Two aligned float4s store flight and gravity data. A negative
// duration selects the second cut mesh in the middle instance slot.
float fall(float t) {return 3.1*t*t/(1.+t/48.);}
Out main(In input) {
 Out o=(Out)0;
 uint instance,flags;
 if(input.draw&0x80000000u){
    instance=asuint(primitives[(input.draw&0x7fffffffu)*44].y)+input.number;
    flags=1;
 }else{
    uint index=visible[input.draw+input.number];
    instance=index&0xffffffu;
    flags=(index>>24)&15u;
 }
 uint start=(instance>>tile.x)*tile.z+(instance&tile.y);
 uint stride=1u<<tile.x;
 uint2 header=instances[start].xy;
 uint key=header.x&0xfffffu;
 uint options=header.x>>20;
 // Inactive instances generate no primitives in any of the passes.
 o.pos=float4(0.,0.,0.,1.);
 o.clip=-1.;
 [branch] if(key==0xfffffu||(options&1024u)||!(options&4u)||(header.y>>24)<8u)return o;
 uint ref=key*44u;
 uint layout=asuint(primitives[ref+29].w);
 uint base=asuint(primitives[ref+28].w)+(header.y&0xffffffu)*(layout&0xffffffu);
 uint motion=base+((options&128u)?2u:((options&80u)?1u:0u));
 uint field=motion+((options&8u)?2u:0u)+((options&512u)?1u:0u)+
            ((options&32u)?1u:0u)+((options&256u)?(layout>>24):0u);
 float4 flight=custom[field];
 float4 release=custom[field+1];
 float launch=release.x;
 float age=k[2].z-launch;
 float left=flight.w-age;
 bool returned=flight.w<0.;
 [branch] if(!returned&&(age<0.||left<=0.))return o;
 Rigid r=basis(instances[start+stride]);
 float3 relative=asfloat(instances[start+2*stride].xyz);
 float3 high=primitives[ref+1].xyz;
 float3 center=relative+((high+v[88].xyz)+v[89].xyz);
 float3 extent=abs(r.scale);
 float radius=max(extent.x,max(extent.y,extent.z));
 Spin spin;
 uint mask=asuint(primitives[ref].x);
 bool dynamic=(flags&1u)&&(mask&32768u);
 float3 raw=input.p.xyz;
 [branch] if(local[6].z) {
    uint a=3u*input.vertex+local[6].x;
    raw=float3(coords[a],coords[a+1],coords[a+2]);
 }
 float3 localPoint=transform(r,raw);
 float3 drift;
 float3 rest=0.;
 [branch] if(returned){
    uint index=asuint(raw.x)&127u;
    uint row=4u*min(index,88u);
    float4 home=Returns[row];
    rest=raw*.01+home.xyz;
    age=k[2].z-home.w;
    [branch] if(age<-.00012)return o;
    age=max(0.,age);
    float4 vertical=Returns[row+2u];
    spin.axis=Returns[row+3u].xyz;
    float angle=vertical.w*(age-3.8*(1.-exp(-age/3.8)));
    sincos(angle,spin.si,spin.co);
    drift=100.*(home.xyz+Returns[row+1u].xyz*age-vertical.xyz*fall(age));
    left=-2.-float(index);
 }else{
    // Lunar debris starts its descent on the compressed gravity clock.
    // Rebounds (length 2) feel ground gravity from their own launch.
    spin=rotation(flight.xyz,launch,radius,age);
    bool rebound=dot(release.yzw,release.yzw)>2.;
    float u=rebound?age:max(0.,min(age,k[2].z-131.));
    float3 gravity=release.yzw*(rebound?.5:1.);
    drift=100.*(flight.xyz*age-gravity*fall(u));
 }
 float3 delta=turn(spin,localPoint)-localPoint+drift;
 float3 original=center+transform(r,input.p.xyz);
 precise float3 pos=original+(dynamic?delta:0.);
 if(mask&0x40000000u)pos=pos.x*v[64].xyz+pos.y*v[65].xyz+pos.z*v[66].xyz;
 o.pos=project(pos,0u);
 o.clip=dot(float4(pos,1.),v[149]);
#if TUMBLE_PASS==0
 uint j=input.vertex+local[0].w;
 float3 tan=tangents[2u*j].xyz;
 float4 normal=tangents[2u*j+1u];
 tan=tan-normal.xyz*dot(tan,normal.xyz);
 float3 T=transform(r,tan/extent);
 float3 N=transform(r,normal.xyz/extent);
 o.tangent=float4(dynamic?turn(spin,T):T,0.);
 o.normal=float4(dynamic?turn(spin,N):N,normal.w*((options&1u)?-1.:1.));
 o.uv=float4(atlas[j*local[0].y],age,left);
 o.id=instance;
 o.original=returned?rest:original;
#elif TUMBLE_PASS==2
 // Keep UE's history transform, including instance-local motion. The
 // release clock is scene time, unchanged across passes of the same frame.
 float3 prior=input.p.xyz;
 if(local[6].z&&asuint(v[169].y)==frame.x&&!asuint(v[170].z)){
    uint u=input.vertex*3u;
    prior=float3(before[u],before[u+1],before[u+2]);
 }
 float3 then,offset;
 if(options&8u){
    Rigid old=basis(asuint(custom[motion]));
    then=custom[motion+1].xyz;
    offset=transform(old,prior);
 }else{
    then=move(relative,ref);
    offset=move(relative+transform(r,prior),ref)-then;
 }
 float3 history=then+((high+v[123].xyz)+v[124].xyz)+offset;
 float3 oldDelta=turn(spin,offset)-offset+drift;
 history+=dynamic?oldDelta:0.;
 if(mask&0x40000000u)history=history.x*v[68].xyz+history.y*v[69].xyz+history.z*v[70].xyz;
 o.previous=project(history,98u);
 o.current=o.pos;
 o.id=instance;
 float bias=asint(v[160].x)>1?.001*o.pos.w:0.;
 o.previous.z+=bias;
 o.pos.z+=bias;
#endif
 return o;
}
