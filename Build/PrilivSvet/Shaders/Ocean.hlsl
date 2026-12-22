// Reworked from Project/Scripts/scene2/s2_build.py in v1.0-scene2.
// The original day map, cloud atlas, light mask and noise are always sampled
// in planet coordinates. No screen-aligned planet textures.
cbuffer View:register(b0){ float4 viewData[359]; };
cbuffer Priliv:register(b2){ float4 shot[26]; };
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
#define Texture2DSample(A,B,C) A.Sample(B,C)
#define Texture2DSampleLevel(A,B,C,D) A.SampleLevel(B,C,D)
#define Texture2DSampleGrad(A,B,C,D,E) A.SampleGrad(B,C,D,E)
float3 localDir(float3 w){
 float3 p=float3(.96592583*w.x+.25881905*w.z,w.y,-.25881905*w.x+.96592583*w.z);
 return float3(.8660254*p.x+.50*p.y,-.50*p.x+.8660254*p.y,p.z);
}
Texture2D<float4> Day:register(t2);
SamplerState DaySampler:register(s0);
Texture2D<float4> Masks:register(t3);
SamplerState MasksSampler:register(s1);
Texture2D<float4> Cloud:register(t4);
SamplerState CloudSampler:register(s2);
Texture2D<float4> Noise:register(t5);
SamplerState NoiseSampler:register(s3);
Texture2D<float4> Crack:register(t6);
SamplerState CrackSampler:register(s4);

float square(float x){return x*x;}
// Smooth 3D gradient noise in planet coordinates. The leading edge of the
// blast is narrower than a cloud. Avoid magnifying the cloud atlas' block
// boundaries or the rectangular lattice of its baked grain in this band.
float waveCorner(int3 cell, float3 q){
 uint h=asuint(cell.x)*0x9e3779b1u ^ asuint(cell.y)*0x85ebca77u ^ asuint(cell.z)*0xc2b2ae3du;
 h^=h>>16; h*=0x7feb352du; h^=h>>15; h*=0x846ca68bu; h^=h>>16;
 float3 g=float3(uint3(h,h>>10,h>>20)&1023u)*(2./1023.)-1.;
 float r=max(.57-dot(q,q),0.);
 float w=square(r*r);
 return w*dot(q,g);
}
float flow(float3 p){
 float3 c=floor(p+dot(p,float3(1./3.,1./3.,1./3.)));
 float3 q=p-c+dot(c,float3(1./6.,1./6.,1./6.));
 float3 order=step(q.yzx,q);
 float3 u=min(order,1.-order.zxy);
 float3 v=max(order,1.-order.zxy);
 return 51.*(waveCorner(int3(c),q)+waveCorner(int3(c+u),q-u+1./6.)+
             waveCorner(int3(c+v),q-v+1./3.)+waveCorner(int3(c)+1,q-.5));
}
float4 ridgeWarp(float3 n,float angularSize){
 float3 q=float3(.8*n.z+.6*n.y,.8*n.y-.6*n.z,-n.x);
 float a=flow(q*25.+float3(2.9,3.17,-1.3));
 float b=flow(n.zxy*63.2+q*.21+.64*a);
 float c=flow(q.yxz*164.7+n*7.5+.73*b+.23*a);
 // Project fine spray in two different directions in the moving shell.
 // Keep the high frequency octaves below the angular pixel limit.
 float2 u=float2(.783*q.z+.622*q.x,.72*q.x-.64*q.z+.26*q.y)*6.17;
 float2 v=float2(.83*q.y-.56*q.z,.24*q.z+.92*q.x+.31*q.y)*10.74;
 float lod=max(.35,log2(max(.0001,angularSize*2900.)));
 float2 small=Noise.SampleLevel(NoiseSampler,u+float2(a+b,c)*.052,lod).rg;
 float2 tiny=Noise.SampleLevel(NoiseSampler,v+float2(c,a)*.048,lod+.73).gb;
 float grain=dot(float4(small,tiny)-.5,float4(.81,.64,.57,.42));
 return float4(a,b,c*(1.-smoothstep(.002,.009,angularSize)),grain);

}
float3 ocean(float2 UV,float3 Nl,float3 Ll,float3 Vl,float4 Ml) {
float4 SunCol=shot[4],ImpactDir=shot[8],ImpactA=shot[9];
float CityLights=shot[0].y,GlobalDust=shot[1].y,T=shot[1].w,Tide=shot[2].w;
float3 N = normalize(Nl), L = normalize(Ll), V = normalize(Vl);
float mu = dot(N, L);
float3 dayc = Texture2DSample(Day, DaySampler, UV).rgb;
float3 mk = Texture2DSample(Masks, MasksSampler, UV).rgb;
float water = mk.g;
float cl = max(sqrt(saturate(1.0 - N.z * N.z)), 0.05);
float3 E = normalize(float3(N.y, -N.x, 1e-5));
float3 Nn = normalize(float3(-N.x * N.z, -N.y * N.z, 1.0 - N.z * N.z) + 1e-5);
float n1 = Texture2DSample(Noise, NoiseSampler, UV * float2(24.0, 12.0)).g;
float n2 = Texture2DSample(Noise, NoiseSampler, UV * float2(110.0, 55.0)).b;

// ---- the main impact: a front running over the planet
float3 Id = normalize(ImpactDir.xyz);
float iang = acos(clamp(dot(N, Id), -1.0, 1.0));
float ion = step(0.0, ImpactDir.w);
float rf = ImpactA.x;
float4 turbulence=0;
float angularSize=max(length(ddx(N)),length(ddy(N)));
[branch] if (ion>.5) turbulence=ridgeWarp(N,angularSize);
float displacement=dot(turbulence,float4(.020,.012,.0077,.010));
float edge=iang+displacement+.0026*(n2-.5);
float inside = ion * (1.0 - smoothstep(rf - 0.05, rf, edge));
// round the impact: the angle round it (0..1) for the rays of ejecta and the streaks of what falls back
float3 T1 = normalize(cross(Id, float3(0.0, 0.0, 1.0)) + 1e-5); float3 T2 = cross(Id, T1);
float phi = atan2(dot(N, T2), dot(N, T1)) / 6.2832 + 0.5;
float back = max(rf - edge, 0.0);                          // how far behind the front this point is, radians
float torn = ion * smoothstep(0.0, 0.06, back);            // the front has passed
float burn = ion * smoothstep(0.0, 0.40, back);            // 0 at the front .. 1 deep behind it: the surface dies gradually
float dieL = ion * smoothstep(0.0, 0.10, back);            // the land under the falling ejecta dies fast, the oceans slowly
float ray1 = Texture2DSampleLevel(Noise, NoiseSampler, float2(phi * 24.0, iang * 0.9), 1.0).r;          // long rays
float ray2 = Texture2DSampleLevel(Noise, NoiseSampler, float2(phi * 96.0, iang * 3.0 + 0.37), 0.0).g;   // fine streaks
float n3 = Texture2DSample(Noise, NoiseSampler, UV * float2(64.0, 32.0)).r;

// ---- small impacts
float3 addE = 0; float clear = 0; float dome = 0; float trail = 0;
[loop]
for (int i = 0; i < 6; i++)
{
    float age = shot[10+i].w;
    if (age < -4.0) continue;
    // the fire trail: a thin glowing line coming in from the Moon's side, its head reaches the point at age 0; a smoky tail stays
    float3 Ni = normalize(shot[10+i].xyz);
    float3 tg = normalize(normalize(Ml.xyz) - Ni * dot(normalize(Ml.xyz), Ni) + 1e-5);
    float ts = atan2(dot(N, tg), dot(N, Ni)); float tw = dot(N, normalize(cross(Ni, tg)));
    float sh = max(-age, 0.0) * 0.015;
    if (ImpactDir.w<0. && dot(N, Ni) > 0.9)
    {
        float along = ts - sh;
        // The head has a smooth leading edge, a wider vapour envelope
        // and a short afterglow as energy transfers to the surface.
        float burning=smoothstep(-4.,-2.93,age)*(1.-smoothstep(-.08,.36,age));
        float alongWake=max(0.,along);
        float nose=min(0.,along);
        float fade=exp2(-alongWake*94.)*(1.-smoothstep(.033,.078,alongWake));
        float trailWidth=.00139+.034*alongWake;
        float dist=square(tw/trailWidth)+square(nose/.00246);
        float trl=exp(-dist)*fade;
        float gas=exp(-dist*.28)*fade;
        float spark=exp(-square(along/.0039)-square(tw/.00121));
        addE+=burning*((trl+spark)*float3(1.39,.71,.19)+
                        gas*(.19+1.3*n3)*float3(.81,.17,.032));
        trail = max(trail, exp(-square(tw / (0.003 + 0.4 * max(along, 0.0) * 0.05))) * smoothstep(0.004, 0.012, along) * (1.0 - smoothstep(0.05, 0.09, along))
                           * exp(-max(age, 0.0) / 9.0) * saturate(age + 4.0) * 0.55);
    }
    if (age < 0.0) continue;
    float a = acos(clamp(dot(N, Ni), -1.0, 1.0)) + (n2 - 0.5) * 0.003;
    float sz = 0.6 + 0.8 * frac(i * 0.618 + 0.3);
    float rr = sz * (0.006 + 0.050 * (1.0 - exp(-age / 9.0)));      // the ring in the clouds runs out...
    float rw = 0.00114 + rr * 0.088;                                    // ...gets wider...
    float ringI = .45 * exp(-age / 4.15);                              // ...and dies in some fifteen seconds
    float rd = .00001 + 0.013 * sz * (1.0 - exp(-age / 20.0));                 // the brown dome of ejecta grows slowly
    clear = max(clear, (1.0 - smoothstep(rr * 0.80, rr, a)) * 0.85 * (0.3 + 0.7 * exp(-age / 30.0)));
    float puff=saturate(.29+1.95*(n2-.39)+1.7*(n3-.44));
    float crescent=(.54+.44*dot(N-Ni,tg)/max(.001,a));
    float sector=saturate(puff*crescent+.06);
    float faceDist=(a-rr*(.901+n3*.21))/rw;
    float ridge=exp(-square(faceDist));
    addE+=lerp(float3(.41,.546,.744),float3(1.,.62,.27),inside)*sector*ridge*ringI;
    clear=max(clear,ridge*sector*ringI*.44);
    // The detached dust becomes a patchy downrange veil. Avoid a row
    // of opaque discs over the cloud tops after the flash has passed.
    float wake=(a+.18*ts)*(.82+.43*(1.-puff)+.24*n3);
    float envelope=1.-smoothstep(rd*.27,rd*1.77,wake);
    float swirls=saturate(.23+1.26*(n3-.34)+.48*sector);
    dome=max(dome,envelope*swirls*saturate(age/2.8)*exp2(-age*.031));
    // A luminous contact behind the low airborne curtain. Transport
    // heat away from the leading edge at a finite speed on the sphere.
    [branch] if(ImpactDir.w>14.&&age<31.&&a<.208){
        float lift=1.-exp(-1.61*age);
        float shockRadius=.012+.061*lift+.006*age;
        float turbulence=.82+.32*puff+.15*n1;
        float shell=a*turbulence+.006*(n3-.5);
        float rock=1.-smoothstep(.013,.063,shell);
        float wave=exp(-square((shell-shockRadius)/(.004+.005*lift)));
        float fusion=exp(-max(0.,shell-.012)*39.)*smoothstep(.0,.21,age);
        float fleck=saturate(.11+.83*puff+.64*(n2-.34));
        addE+=float3(1.74,.52,.088)*wave*lift*exp2(-age*.54)*(.17+.83*sector);
        addE+=float3(3.7,1.01,.186)*fusion*exp2(-age*.42)*(.12+.94*fleck);
        addE+=float3(.84,.116,.018)*rock*lift*fleck*exp2(-age*.12);
    }
    float transfer=smoothstep(0.,.095,age)*exp2(-age*4.5);
    float cone=exp(-square(a/(.0044*sz)));
    float spray=saturate(.61+puff*.52+.81*(n3-.53));
    addE+=float3(4.9,2.69,.71)*transfer*cone*spray;
    addE+=float3(1.27,.195,.046)*transfer*exp(-abs(a)/(.008*sz))*(.1+sector);
    // the spot: bright orange at first, then it smoulders for a long time (it shows more in the dark behind the main front)
    float flare=exp(-age/5.6);
    float distanceToMelt=a*(.85+.28*n3)/(.0031*sz);
    float core=exp(-square(distanceToMelt));
    float halo=exp(-distanceToMelt*.46);
    addE+=float3(.91,.28,.062)*core*(.046+2.1*flare+inside*.13)*(.27+1.13*puff);
    addE+=float3(.81,.129,.021)*halo*(.012+.47*flare)*(.47+n3);
}

// ---- fire trails of the fragments coming in (5:20-6:50): thin bright strokes, a short flash at the end
[loop]
for (int j = 0; j < 8; j++)
{
    float ma = shot[18+j].w;
    if (ma < -3.0) continue;
    float3 Mi = normalize(shot[18+j].xyz);
    if (dot(N, Mi) < 0.95) continue;
    float3 mt = normalize(normalize(Ml.xyz) - Mi * dot(normalize(Ml.xyz), Mi) + 1e-5);
    float ms_ = atan2(dot(N, mt), dot(N, Mi)) - max(-ma, 0.0) * 0.022;
    float mw = dot(N, normalize(cross(Mi, mt)));
    // Individual re-entry heads and short, widening trails. The tail
    // fades in place after the flash, following the tangent of the track.
    float track=max(ms_,0.);
    float power=.71+.44*frac(j*.769);
    float sootW=.00087+track*(.063+.054*n2);
    float dur=smoothstep(-3.,-2.44,ma)*exp(-max(ma,0.)*7.);
    float bend=mw+(n2-.5)*track*.062;
    float glow=exp(-square(bend/sootW))*smoothstep(-.002,.0005,ms_)*dur;
    float arc=glow*exp(-track*64.)*(.75+.45*n2)*power;
    float head=exp(-square(ms_/.0028)-square(mw/.00135));
    addE+=float3(1.,.414,.12)*arc*2.67+float3(2.4,2.,1.56)*head*power*dur;
    addE+=float3(.128,.029,.006)*dur*exp(-square(ms_/.025)-square(mw/.0068));
    // A glancing arrival leaves an elongated taper of hot gas on the
    // actual entry bearing. Both the head and the wake cool in place.
    float flight=max(0.,ma);
    float release=smoothstep(-.085,.045,ma)*exp2(-flight*4.9);
    float streak=square(ms_/(.0036+.0067*flight))+
                 square((mw+.0012*(n1-.5))/(.00156+.0046*flight));
    float coreLight=exp(-streak)*release;
    float fireTrail=exp(-.26*streak)*release*(.5+.76*n3);
    addE+=power*(float3(3.7,1.76,.49)*coreLight+float3(.99,.23,.041)*fireTrail);
}

// ---- clouds and their shadow
float3 Lt = L - N * mu;
float2 duv = float2(dot(Lt, E) / cl / 6.2832, -dot(Lt, Nn) / 3.1416) * (0.0035 / max(mu, 0.15));
// the tides (3:40-4:30): two cloud spirals turn at the edges of the bulge under the Moon
float2 cuv = UV;
float3 Md = normalize(Ml.xyz);
// Rotate only the cloud displacement with the tide. The day map and
// cloud atlas have the same longitude throughout the opening orbit.
float early=1.-smoothstep(126.,160.,T);
float storm=Tide*(1.-.887*early);
float tideN = storm * pow(abs(dot(N, Md)), 3.0);                    // the bulge under the Moon and on the far side
if (storm > 0.001)
{
    float3 Ns = N;
    float3 side = normalize(cross(Md, float3(0.0, 0.0, 1.0)) + 1e-5);
    for (int k = 0; k < 3; k++)
    {
        float sg = k == 1 ? -1.0 : 1.0;
        float3 Cc = normalize(Md + (k == 2 ? float3(0.0, 0.0, -0.55) : sg * 0.45 * side + float3(0.0, 0.0, 0.25 * sg)));
        float rot = sg * storm * 4.23 * exp(-acos(clamp(dot(Ns, Cc), -1.0, 1.0)) / 0.20);
        Ns = Ns * cos(rot) + cross(Cc, Ns) * sin(rot) + Cc * dot(Cc, Ns) * (1.0 - cos(rot));
    }
    // Add a delta to the original UV, including at the date line.
    float longitude=atan2(N.y*Ns.x-N.x*Ns.y,dot(N.xy,Ns.xy));
    cuv+=float2(longitude/6.2831853,(asin(clamp(N.z,-1.,1.))-asin(clamp(Ns.z,-1.,1.)))/3.14159265);
}
float2 gx = ddx(UV), gy = ddy(UV);                                      // the mips of the plain map also for the turned one
// Displace the high cirrus at grazing angles. Sample upwind and
// downwind too, keeping the derivatives of the undisplaced atlas.
float airMass=1.-saturate(dot(N,V));
float close=saturate((11700.-length(shot[5].xyz))/3280.);
float2 shift=float2(dot(V,E)/cl,-dot(V,Nn)*2.)*.00042*(1.+1.35*airMass);
float warp=.12+.88*close;
float2 curl=(float2(n1,n3)-.5)*float2(.00032,.00064)*warp;
cuv+=curl;
float c0 = Texture2DSampleGrad(Cloud, CloudSampler, cuv, gx, gy).r;
float cs = Texture2DSampleGrad(Cloud, CloudSampler, cuv + duv, gx, gy).r;
float high=Texture2DSampleGrad(Cloud,CloudSampler,cuv+shift,gx,gy).r;
float lower=Texture2DSampleGrad(Cloud,CloudSampler,cuv-duv*.67,gx,gy).r;
float micro=Texture2DSample(Noise, NoiseSampler,UV*float2(168,84)).r;
float sheet=smoothstep(.028,.55,high)*(.84+.26*n2);
float facet=saturate(.52+2.55*(high-lower)+.29*(micro-.5)+.27*(n2-.5));
c0=smoothstep(.03,.73,c0); cs=smoothstep(.03,.66,cs);
c0=lerp(c0,max(c0,sheet*.6),.28+.47*airMass);
float c = saturate(c0 + (n2 - 0.5) * 0.35 * c0 * (1.0 - c0) * 2.0 + tideN * 0.30 * n1);      // the clouds thicken over the bulge
float keep = 1.0 - clear;
float rA = Texture2DSampleLevel(Noise, NoiseSampler, float2(phi * 30.0, iang * 1.3), 0.0).r;           // streaks drawn out from the centre
float rB = Texture2DSampleLevel(Noise, NoiseSampler, float2(phi * 9.0, iang * 0.45 + 0.21), 0.0).g;     // big billows
float soot = saturate(rA * 1.5 - 0.45) * saturate(rB * 1.6 - 0.3);                                       // no even pattern: streaks and billows of all sizes
float vort = smoothstep(0.08, 0.60, Texture2DSampleLevel(Cloud, CloudSampler, UV, 4.5).r);  // what is left of the cloud vortices, smeared
float csm = saturate(0.38 + 0.45 * vort + 0.50 * soot + 0.20 * ray1 * exp(-iang / 0.15));   // gaps between them: the dark surface shows
c = lerp(c, csm * (0.65 + 0.35 * burn), torn) * keep; cs = cs * (1.0 - torn) * keep;          // behind the front the old clouds cast no shadows: their crisp pattern showed through the smoke

// ---- surface
float3 ocean = float3(0.006, 0.026, 0.070) + (1.0 - mk.b) * float3(0.004, 0.030, 0.034);
ocean = lerp(ocean, ocean * 3.0 + float3(0.020, 0.060, 0.070), saturate(tideN * 1.6));                  // the raised water: lighter, shallower
float3 alb = lerp(dayc * 1.15, max(ocean, dayc), water);
float3 scorch = float3(0.020, 0.017, 0.015) * (0.6 + 0.8 * n1);          // charcoal, not rust
float3 sea = alb * float3(0.30, 0.26, 0.22) + float3(0.010, 0.006, 0.004);                 // the ocean under the smoke: dark, dull, still an ocean
float3 dead = lerp(scorch, sea, water * (1.0 - 0.7 * smoothstep(0.5, 1.0, burn)));
alb = lerp(alb, dead, lerp(burn, dieL, 1.0 - water) * ImpactA.z);
float rays = ion * pow(ray1, 3.0) * exp(-iang / 0.15) * smoothstep(0.0, 0.1, back) * ImpactA.z;
alb = lerp(alb, float3(0.12, 0.10, 0.085), saturate(rays * 2.2));                            // lighter dusty streaks thrown out of the crater

// the shadow of the Moon on the Earth
float3 PM = Ml.xyz - N; float tm = dot(PM, L);
float dm = length(PM - L * tm);
float soft=.004+.043*saturate(tm)+.032*max(0,1.8-length(Ml.xyz));
float ms = tm>0.0 ? lerp(.102,1.,smoothstep(max(0,Ml.w-soft),Ml.w+soft,dm)) : 1.;
ms=lerp(1.,ms,smoothstep(.005,.095,Ml.w));      // softer than the real one, the air fills it a little

float3 ext = exp(-float3(0.04, 0.10, 0.24) * (1.0 / max(mu, 0.03) - 1.0) * 0.30);
float3 sun = SunCol.rgb * SunCol.a * ext * saturate(mu) * ms;
float3 col = alb * sun * (1.0 - 0.63 * cs * (1.0 - c));
float3 lightSky=float3(.0065,.019,.035)*saturate(mu+.18)*SunCol.w;
col+=lightSky*(.52+.48*ms)*(1.-torn);
float3 H = normalize(L + V); float nh = saturate(dot(N, H));
// Ocean glint integrates an anisotropic distribution of wave slopes.
float2 vSlope=float2(dot(H,E),dot(H,Nn));
float wind=.47+.50*n1+.19*n3;
float2 glintAxis=mul(float2x2(.60,-.8,.8,.60),vSlope);
float shininess=exp(-(square(glintAxis.x)*169.+square(glintAxis.y)*755.)/wind)*smoothstep(.905,.994,nh);
float fres=.064+.69*pow(saturate(1.-dot(H,V)),5.);
float glitter=shininess*(.25+.93*micro+.82*n2)*(.38+.62*n1);
col+=sun*water*(1.-c)*(1.-burn)*(.031*pow(nh,26.) + (glitter*5.4+.35*pow(nh,96.))*fres*(1.+1.83*tideN));
float3 cloudc = lerp(float3(0.82, 0.84, 0.86), float3(0.30, 0.20, 0.15), GlobalDust * 0.7);
float tone = saturate(0.25 + 0.8 * vort * (0.6 + 0.8 * rB) - 0.9 * soot);                                     // the old clouds stay lighter, the soot is dark
float3 smokec = lerp(float3(.026,.025,.032),float3(.205,.207,.224),tone)*lerp(1.,.66,burn)*(.57+.59*rB+.32*n1);   // brown smoke, darker deeper in
cloudc*=lerp(.62,1.22,facet)*(.94+.12*micro);
float2 flowUV=UV*float2(6.,3.)+(n1-.5)*float2(.104,.091)+float2(.0032,-.0023)*max(0.,ImpactDir.w);
float3 haze=Noise.SampleLevel(NoiseSampler,flowUV,1.4).rgb;
float textureAmount=.76+.54*saturate(.56+2.*(n3-.51)+1.51*(haze.r-.42)+.62*(n1-.46));
cloudc=lerp(cloudc,smokec*textureAmount,torn);
col = lerp(col, cloudc * sun * (0.75 + 0.25 * c), c);
col += float3(0.50, 0.10, 0.02) * 0.15 * exp(-iang / 0.12) * c * torn * ImpactA.z;                 // the smoke near the impact is lit from below
col = lerp(col, float3(.125,.102,.083)*(.37+1.16*n2) * (sun + 0.02), dome);               // the domes of the small impacts stand above the clouds
col = lerp(col, float3(0.20, 0.15, 0.12) * (sun + 0.02), trail);                                      // the smoky tails of the fire trails

// ---- air over the surface
float nv = saturate(dot(N, V));
float path = 1.0 / (nv + 0.12);
float hz=saturate((.056+.019*close)*path);
float3 air = lerp(float3(.115,.325,.77), float3(0.40, 0.30, 0.22), GlobalDust);
col = col * (1.0 - hz * 0.6) + air * hz * SunCol.a * 0.55 * saturate(mu + 0.12) * ms;
col = lerp(col, col * float3(0.86, 0.76, 0.66) + float3(0.006, 0.004, 0.003), GlobalDust);      // dust in the air: browner and dimmer, not a red wash

// ---- night side: city lights
float night = 1.0 - smoothstep(-0.10, 0.06, mu) + (1.0 - ms) * 0.8;
// Moonlit cloud deck behind the terminator. City light is scattered by
// the underside of clouds and attenuated before it leaves the atmosphere.
float umbra=1.-smoothstep(-.26,.035,mu);
float coastal=Masks.SampleLevel(MasksSampler,UV,4.4).r;
float population=pow(saturate(mk.r),1.72);
float backlight=(1.-.75*torn)*(1.-GlobalDust*.79);
float veil=umbra*(.28+.72*early)*backlight;
col+=veil*(float3(.0035,.0075,.0185)*(.57+.71*(1.-water))+
           float3(.031,.052,.084)*c*(.41+.62*facet));
col+=veil*float3(.032,.079,.174)*pow(1.-nv,3.7)*(.39+.61*c);
col+=float3(.088,.049,.025)*coastal*CityLights*(.18+1.52*c)*veil;
float twilight=exp(-square((mu-.016)/.081))*(1.-torn);
col+=float3(.082,.031,.013)*(.078+.92*c)*twilight;
// aurora round the magnetic poles while the tide pulls: calm, pale green, curtains slowly moving; seen on the dark side
if (Tide > 0.001)
{
    for (int k = 0; k < 2; k++)
    {
        float3 Pm = normalize(float3(0.10, 0.06, k == 0 ? 1.0 : -1.0));
        float3 a1 = normalize(cross(Pm, float3(1.0, 0.0, 0.0))); float3 a2 = cross(Pm, a1);
        float pa = atan2(dot(N, a2), dot(N, a1)) / 6.2832 + 0.5;
        float ca = acos(clamp(dot(N, Pm), -1.0, 1.0));
        float cur = Texture2DSampleLevel(Noise, NoiseSampler, float2(pa * 14.0 + T * 0.004, T * 0.01), 0.0).g;
        float ring = exp(-square((ca - 0.32 - 0.03 * (cur - 0.5)) / 0.035)) * (0.35 + 0.9 * cur);
        col += float3(0.16, 0.62, 0.34) * 0.40 * Tide * ring * saturate(night + 0.15);
        // and along the night limb at high latitudes, where it is seen from the side
        col += float3(0.16, 0.62, 0.34) * 0.30 * Tide * pow(1.0 - nv, 2.5) * saturate(night) * smoothstep(0.30, 0.65, abs(N.z)) * (0.4 + 0.8 * cur);
    }
}
col += float3(1.0, 0.70, 0.40) * population * CityLights * saturate(night) * (1.0 - 0.85 * c) * (1.0 - torn) * (1.0 - GlobalDust * 0.6);

// ---- after the main impact: the front, the glowing crust, the molten centre
// The stress field is a distance atlas authored on the sphere. Small
// off-axis inclusions break up its edges. The bright narrow openings are
// modulated by local slag and by patches of smoke above the fissures.
float2 distortion=(float2(n2,n3)-.49)*float2(.00062,.0013);
float3 ck=Texture2DSampleGrad(Crack,CrackSampler,UV+distortion,gx,gy).rgb;
float dField=.59*ck.r+.41*max(0.,(ck.g-.061)*.613497);
float crust=saturate(.45+1.84*(n3-.44)+1.02*(n1-.45)+1.26*(n2-.46));
float vent=1.-smoothstep(.016+.009*crust,.058+.036*crust,dField);
float bank=1.-smoothstep(.035,.182,dField);
float overcast=saturate(.43*c+.46*c*soot+.45*c*vort+.28*(rB-.5));
float through=(.12+.88*crust)*(1.-.81*overcast);
float lines=(.85*vent+.165*bank)*through;
float behind = ion * (1.0 - smoothstep(rf * 0.78, rf * 0.92 + .000001, edge)) * exp(-iang / 0.6);
col += float3(.82,.126,.024)*.93*ImpactA.w*behind*lines*(.41+.97*n1);
// inside the circle: yellow-white at the impact, orange further out, dull dark red towards the front
float tI = saturate(iang / max(rf, 0.01));
float inner = ion * (1.0 - smoothstep(rf - 0.13, rf - 0.080, edge));
float cooled = 1.0 / (1.0 + max(ImpactDir.w, 0.0) / 50.0);
float3 hot = float3(1.0, 0.85, 0.55) * 2.2 * exp(-pow(iang / 0.07, 2.0)) * (0.35 + 0.65 * cooled)
           + float3(0.80, 0.20, 0.04) * 0.38 * exp(-pow(iang / 0.12, 2.0)) * (0.30 + 0.70 * cooled)
           + float3(0.36, 0.060, 0.014) * 0.03 * (1.0 - smoothstep(0.55, 0.95, tI));
col += inner * ImpactA.z * hot * (0.55 + 0.9 * n1) * (1.0 - 0.6 * c);
col += inner * ImpactA.z * float3(1.0, 0.45, 0.12) * 0.9 * pow(saturate(ray2), 2.5) * exp(-iang / 0.09) * (0.3 + 0.7 * cooled);      // hot rays out of the crater
col += burn * (1.0 - water) * (1.0 - c) * pow(saturate(rA * 1.8 - 1.25), 2.0) * saturate(n2 * 2.0 - 0.8) * float3(1.0, 0.30, 0.05) * 1.5;   // sparse, along the streaks             // the land smoulders
// right behind the front: a bright band - what was thrown up falls back and burns in the air
// uneven along the front (wider and narrower, brighter and dimmer), sparks from the surface noise: no regular radial stripes
float wob = (ray1 - 0.5) * 0.06 + (n3 - 0.5) * 0.035;
float bw = 0.030 + 0.055 * saturate(0.5 + 2.0 * (ray1 - 0.5) + (n1 - 0.5));
float band = ion * smoothstep(0.006, 0.020, back) * (1.0 - smoothstep(bw, bw + 0.05, back + wob * 0.5)) * saturate(ImpactA.z * 2.75);
float sp = pow(n2, 6.0) * 2.5 + pow(n3, 5.0) * 1.5;
col += band * (float3(1.0, 0.29, 0.06) * 0.26 + float3(1.0, 0.55, 0.22) * sp) * (0.21 + 1.4 * n1 * n3) * (.28+.72*exp(-max(0.,ImpactDir.w)/61.));
// the bank of rolling smoke behind the band, then the thin glowing line of the front itself
float wall = ion * smoothstep(0.05, 0.10, back + wob) * (1.0 - smoothstep(0.14, 0.30, back + wob * 1.6)) * saturate(ImpactA.z * 2.75);   // a rolling bank of uneven height
float bil = saturate(n3 * 1.5 - 0.2) * (0.5 + n2);
float3 wallc = float3(0.40, 0.31, 0.23) * SunCol.rgb * SunCol.a * (0.25 + 0.75 * saturate(mu + 0.15)) * (0.30 + 0.90 * bil)
             + float3(0.50, 0.12, 0.02) * (1.0 - bil) * 0.25;
col = lerp(col, wallc, wall * saturate(0.15 + 0.60 * bil));
// Hot high-pressure front, fractured into arcs by the local
// cloud banks. The wall cools before the bedrock loses its incandescence.
float surge=dot(turbulence,float4(-.26,.51,.64,-1.28));
float steam=saturate(.26+1.22*high-.54*lower+.33*n2);
float shock=.049+.951*saturate(.26+surge+.37*steam+.88*(micro-.45)+.59*(n2-.5));
float frontAge=max(ImpactDir.w,0.);
float energy=1./(1.+frontAge*.032);
// Integrate a thin bright crest over the pixel and soften the plume behind
// it. This also keeps the distant limb stable when the camera rolls.
float angularPixel=min(.018,fwidth(iang));
float thickness=.0039+.0038*saturate(.22+steam*.5+turbulence.y+.59*turbulence.z);
float filtered=sqrt(square(thickness)+.33*square(angularPixel));
float ridge=exp(-square((edge-rf)/filtered))*thickness/filtered;
float halo=exp(-square((edge-rf-.006)/(.014+.006*shock)));
float impulse=shock*energy*saturate(ImpactA.z*3.)*ion*(.61+.62*steam);
col+=impulse*(float3(1.,.352,.094)*(.64*ridge)+float3(.268,.128,.061)*(.75*halo));
float source=smoothstep(-.50,1.05,ImpactDir.w)*(1.-smoothstep(20.,70.,ImpactDir.w));
float radius=.035+.159*(1.-exp(-frontAge/5.));
float distance=max(0.,iang-radius);
float spill=exp(-distance*10.)*(.67+.52*n2);
float3 light=float3(.82,.177,.033)*spill+float3(.7,.44,.23)*spill*spill;
col+=source*light*(.45+.62*c+.24*facet)*(.68+.4*ray1);
col+=source*float3(.022,.044,.079)*airMass*pow(saturate(spill),.52);

col += ion * float3(1.0, 0.96, 0.90) * ImpactA.y * 28.0 * exp(-pow(iang / (0.05 + 0.25 * ImpactA.y), 2.0)); // the flash
// Later incoming slabs make separate basins and pressure fronts. The
// lunar plate cannot jump the main front to a new centre.
[unroll] for (int impactIndex=0;impactIndex<2;++impactIndex) {
    float age=ImpactDir.w-(impactIndex==0?42.:89.);
    if(age<-.7)continue;
    float3 axis=normalize(shot[16+impactIndex].xyz);
    float d=acos(clamp(dot(axis,N),-1.,1.));
    float t=max(0.,age);
    float flash=smoothstep(-.67,.42,age);
    float spread=(impactIndex==0?.92:1.)*(1.-exp(-.215*t));
    float rr=.030+.127*spread;
    float skin=d+.74*displacement-.013*turbulence.x+.008*turbulence.z+.004*(n2-.5);
    float reach=max(0.,skin-rr);
    float eddy=saturate(.37+1.1*(n1-.44)+.85*(n3-.44)+.52*(n2-.41));
    float emission=exp(-reach*(12.+9.*eddy))*flash*(.43+.65*eddy+.27*n2);
    float arc=.002+.020*t/(1.+.014*t);
    float wave=exp(-square((skin-arc)/(.007+.00044*t)))*exp(-t*.043);
    float basin=flash*(1.-smoothstep(arc*.53,arc,skin))*(1.-smoothstep(.12,.55,skin));
    float fissure=(vent+.174*bank)*through;
    float subduction=basin*bank*overcast;
    col+=float3(.082,.009,.002)*subduction;
    float flame=exp(-t*.051);
    col*=1.-basin*(.23+.32*n3+.16*crust);
    col+=emission*float3(1.,.241,.057)*(.024+flame*1.06+.107*eddy);
    col+=emission*emission*float3(3.,1.44,.39)*exp(-t*.26);
    col+=flash*float3(1.4,.49,.098)*wave*shock;
    col+=basin*float3(.93,.126,.021)*fissure*(.51+.84*flame)*(.57+n2);
    col+=basin*float3(.56,.296,.065)*square(fissure)*square(crust);
    col+=basin*float3(.034,.043,.066)*vort*(.12+.9*n3)*overcast;
}
col += addE;
return col;
}
Out main(In f){
 float3 rd=normalize(f.P.x*viewData[44].xyz+f.P.y*viewData[45].xyz+f.P.z*viewData[46].xyz+viewData[47].xyz);
 float4 E=shot[5],M=shot[6];
 float4 moon=float4(localDir(M.xyz-E.xyz),M.w)/E.w;
 float3 colour=ocean(f.UV.xy,localDir(f.N.xyz),localDir(shot[3].xyz),localDir(-rd),moon);
 Out o;
 o.colour=float4(min(max(0,colour)*viewData[160].z,viewData[358].zzz),0.);
 o.a=o.b=o.c=0;
 return o;
}
