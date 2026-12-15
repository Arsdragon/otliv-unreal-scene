// Optional offline light bake for the meshes. Build a shared library against
// Embree 4. No external ray-tracing libraries are needed by the game.
#include <embree4/rtcore.h>
#include <cmath>
#include <algorithm>
#include <cstring>
#include <vector>

struct Point {float x,y,z;};
static Point plus(Point a,Point b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
static Point times(Point a,float t){return {a.x*t,a.y*t,a.z*t};}
static Point cross(Point a, Point b){
    return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};
}
static Point normal(Point a){
    return times(a,1.f/std::sqrt(std::max(1.e-18f,a.x*a.x+a.y*a.y+a.z*a.z)));
}

extern "C" int visibility(const float *positions,const float *normals,const int *triangles,
                          int vertices,int faces,int samples,float reach,float offset,float *results){
    auto device=rtcNewDevice("threads=2");
    if(!device)return 1;
    auto scene=rtcNewScene(device);
    auto geom=rtcNewGeometry(device,RTC_GEOMETRY_TYPE_TRIANGLE);
    auto v=rtcSetNewGeometryBuffer(geom,RTC_BUFFER_TYPE_VERTEX,0,RTC_FORMAT_FLOAT3,12,vertices);
    auto t=rtcSetNewGeometryBuffer(geom,RTC_BUFFER_TYPE_INDEX,0,RTC_FORMAT_UINT3,12,faces);
    std::memcpy(v,positions,12*vertices);
    std::memcpy(t,triangles,12*faces);
    rtcCommitGeometry(geom);
    rtcAttachGeometry(scene,geom);
    rtcReleaseGeometry(geom);
    rtcCommitScene(scene);
    if(rtcGetDeviceError(device)!=RTC_ERROR_NONE)return 2;
    std::vector<Point> directions;
    for(int i=0;i<samples;i++){
        float phi=2.39996323f*float(i),a=(i+.5f)/samples;
        directions.push_back({std::sqrt(a)*std::cos(phi),std::sqrt(a)*std::sin(phi),std::sqrt(1-a)});
    }
    #pragma omp parallel for num_threads(2) schedule(static)
    for(int j=0;j<vertices;j++){
        auto r=positions+3*j;
        auto s=normals+3*j;
        Point n=normal({s[0],s[1],s[2]});
        Point loc=plus({r[0],r[1],r[2]},times(n,offset));
        Point a=normal(cross(n,std::abs(n.z)>.95f?Point{1,0,0}:Point{0,0,1}));
        Point b=cross(n,a);
        float blocked=0;
        for(auto d:directions){
            Point l=plus(plus(times(a,d.x),times(b,d.y)),times(n,d.z));
            RTCRayHit test{};
            test.ray.org_x=loc.x;test.ray.org_y=loc.y;test.ray.org_z=loc.z;
            test.ray.dir_x=l.x;test.ray.dir_y=l.y;test.ray.dir_z=l.z;
            test.ray.mask=0xffffffffu;test.ray.tnear=offset*.45f;
            test.ray.tfar=reach;
            test.hit.geomID=RTC_INVALID_GEOMETRY_ID;
            rtcIntersect1(scene,&test);
            if(test.hit.geomID!=RTC_INVALID_GEOMETRY_ID){
                float fade=1.f-test.ray.tfar/reach;
                blocked+=fade*(1.46f-.46f*fade);
            }
        }
        results[j]=std::clamp(1.f-blocked/samples,0.f,1.f);
    }
    rtcReleaseScene(scene);
    rtcReleaseDevice(device);
    return 0;
}
