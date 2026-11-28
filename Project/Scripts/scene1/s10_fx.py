# S10 (v1.3, user's edit 2026-11-28, items 6-7): atmospheric entry, steam at landing, the blow of the wave - new versions.
# The old ones were flat pictures laid over the screen (M_PP_Plasma, M_PP_Veil): they do not belong to the glass or to the
# world, and with the free look they turn together with the head. The new ones live in the scene:
#   - plasma: a second material on the inner canopy glass (overlay), in ship space: filaments racing from the nose
#     backward over the glass, thicker along the lower edge and where the glass is seen at a grazing angle; it flickers;
#   - steam at landing: a volume around the ship (ray-marched noise in a box), it swells, drifts and thins out.
# Everything is driven by the collection MPC_Fx2 (values by time: fx(t) below). In the editor:
#   import s10_fx as F; F.build(); F.install()     -> builds the materials, hooks into T.apply_time
import unreal, math, importlib
import mu, s1u, s3_timeline as T
from mu import *
from s3_timeline import ease, sstep, lerp, n1

MPC2 = '/Game/Scene1/MPC_Fx2'
# the entry in stages: a thin glow along the frames and at the nose -> the full sheath -> it tears into shreds -> gone
PLASMA = [(51.0, 0.0), (53.0, 0.18), (55.5, 0.45), (57.5, 1.0), (63.0, 1.0), (65.0, 0.8), (67.5, 0.35), (69.5, 0.0)]
TEAR = [(63.0, 0.0), (65.5, 0.6), (68.5, 1.0)]
NOISE3 = r'''
struct U {
 float h3(float3 p){ return frac(sin(dot(p, float3(12.9898, 78.233, 37.719))) * 43758.5453); }
 float n3(float3 p){ float3 i = floor(p), f = frac(p); f = f*f*(3.0 - 2.0*f);
   return lerp(lerp(lerp(h3(i), h3(i + float3(1,0,0)), f.x), lerp(h3(i + float3(0,1,0)), h3(i + float3(1,1,0)), f.x), f.y),
               lerp(lerp(h3(i + float3(0,0,1)), h3(i + float3(1,0,1)), f.x), lerp(h3(i + float3(0,1,1)), h3(i + float3(1,1,1)), f.x), f.y), f.z); }
};
U u;
'''


def collection():
    want = ['Plasma', 'PlasmaTear', 'Steam', 'SteamAge', 'Cloud', 'FxTime']
    c = unreal.load_asset(MPC2 + '.' + MPC2.rsplit('/', 1)[1]) if EAL.does_asset_exist(MPC2) else None
    have = [str(q.get_editor_property('parameter_name')) for q in c.get_editor_property('scalar_parameters')] if c else []
    if c is None or any(n not in have for n in want):
        c = mu.mpc_asset(MPC2, scalars=[(n, 0.0) for n in want], vectors=[])
    return c


def edge_uv(label='ck_glass', reach_cm=30.0):
    """how far every point of a pane is from its frame: written into UV channel 1 of the glass (x: 0 at the frame ... 1 at
    reach_cm and deeper). The plasma is hottest where the frames shed the gas. Run once after an import of the cockpit."""
    from collections import defaultdict
    a = s1u.find(label); sm = a.static_mesh_component.static_mesh
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if sub.get_num_uv_channels(sm, 0) < 2: sub.add_uv_channel(sm, 0)
    d = sm.get_static_mesh_description(0)
    tris = []
    for i in range(d.get_polygon_count() * 2 + 16):
        pid = unreal.PolygonID(i)
        if not d.is_polygon_valid(pid): continue
        vi = d.get_polygon_vertex_instances(pid)
        tris.append([(q, d.get_vertex_instance_vertex(q).id_value) for q in vi])
    edges = defaultdict(int)
    for t in tris:
        v = [x[1] for x in t]
        for e in ((v[0], v[1]), (v[1], v[2]), (v[2], v[0])): edges[(min(e), max(e))] += 1
    bnd = set()
    for (x, y), n in edges.items():
        if n == 1: bnd.add(x); bnd.add(y)
    allv = set(x[1] for t in tris for x in t)
    par = {v: v for v in allv}
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for t in tris:
        for x in t[1:]: par[find(x[1])] = find(t[0][1])
    pos = {v: d.get_vertex_position(unreal.VertexID(v)) for v in allv}
    pos = {v: (q.x, q.y, q.z) for v, q in pos.items()}
    isl_b = defaultdict(list)
    for v in bnd: isl_b[find(v)].append(pos[v])
    dist = {}
    for v in allv:
        if v in bnd: dist[v] = 0.0; continue
        x, y, z = pos[v]; best = 1e18
        for bx, by, bz in isl_b[find(v)]:
            q = (x - bx) ** 2 + (y - by) ** 2 + (z - bz) ** 2
            if q < best: best = q
        dist[v] = min(1.0, math.sqrt(best) / reach_cm)
    for t in tris:
        for q, v in t: d.set_vertex_instance_uv(q, unreal.Vector2D(dist[v], 0.0), 1)
    sm.build_from_static_mesh_descriptions([d], False, False)
    EAL.save_loaded_asset(sm, False)
    return len(allv), len(bnd), sub.get_num_uv_channels(sm, 0)


def build_plasma():
    c2 = collection()
    m = new_mat('M_PlasmaGlass', shading=unreal.MaterialShadingModel.MSM_UNLIT, blend=unreal.BlendMode.BLEND_ADDITIVE, two_sided=True)
    g = G(m)
    wp = g.wpos()
    lp = g.node(unreal.MaterialExpressionTransformPosition, transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    g.link(wp, '', lp, '')
    nrm = g.node(unreal.MaterialExpressionVertexNormalWS); cam = g.node(unreal.MaterialExpressionCameraVectorWS)
    am = g.mpc(c2, 'Plasma'); tear = g.mpc(c2, 'PlasmaTear'); tm = g.mpc(c2, 'FxTime'); br = g.scalar('Brightness', 5.0)
    uv1 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    code = NOISE3 + r'''
float3 p = P * 0.01;                         // metres in the space of the ship; +Y is the nose, Z is up
float s = p.y;
float2 c = float2(p.x, p.z - 2.55);           // across the axis of the ship, from the line through the nose
float r = length(c); float th = atan2(c.y, c.x);
float rho = r - s*0.55;                       // grows along the flow: outward from the nose and back over the canopy
float edge = 1.0 - saturate(E.x);             // 1 at the frame of the pane, 0 in its middle
// the flow wavers: the lines are not straight rays
float w1 = u.n3(float3(th*1.2, rho*0.7 - T*1.0, 3.0)) - 0.5;
float w2 = u.n3(float3(th*3.1, rho*1.6 - T*2.2, 8.0)) - 0.5;
float tw = th + w1*0.9 + w2*0.35;
// the glowing gas: tongues with gaps. Far back, and while the sheath tears, only the densest tongues are left
float body = u.n3(float3(tw*2.2, rho*1.0 - T*2.6, 1.0))*0.55 + u.n3(float3(tw*5.0, rho*2.1 - T*4.4, 7.0))*0.30 + u.n3(float3(tw*11.0, rho*4.0 - T*7.0, 2.0))*0.15;
float back = smoothstep(2.6, 6.2, s);         // 1 at the nose ... 0 at the rear of the canopy
float lo = lerp(0.56, 0.38, back) + 0.26*Tear;
float tongues = smoothstep(lo, lo + 0.30, body);
// thin fast threads and sparks - short bright dashes carried away: the speed
float st1 = u.n3(float3(tw*26.0, rho*0.8 - T*7.0, 5.0)); float st2 = u.n3(float3(tw*75.0, rho*1.3 - T*16.0, 9.0));
float threads = smoothstep(0.35, 0.90, st1)*0.55 + pow(smoothstep(0.55, 0.95, st2), 2.0)*0.85;
float2 sc = float2(tw*95.0, rho*4.5 - T*24.0); float2 ci = floor(sc); float2 cf = frac(sc);
float spark = step(0.945, u.h3(float3(ci, 4.0))) * smoothstep(0.5, 0.05, abs(cf.x - 0.5)) * smoothstep(0.0, 0.3, cf.y) * smoothstep(1.0, 0.55, cf.y);
float hub = smoothstep(0.25, 0.9, r);         // no converging lines at the nose itself: there is only the glow of the shock
float core = exp(-r*r*2.6);                   // the shock in front of the nose: the hottest place
float rim = pow(edge, 5.0);                   // the frames shed hot gas: a narrow hot line along every frame
float fres = pow(1.0 - saturate(abs(dot(normalize(N), normalize(V)))), 1.5);
// the light breathes unevenly: slow surges, a quick tremble
float flick = (0.60 + 0.40*u.n3(float3(T*3.1, 1.7, 4.2))) * (0.80 + 0.20*u.n3(float3(T*9.7, 5.5, 2.0))) * (0.93 + 0.07*sin(T*41.0)) + 0.45*pow(u.n3(float3(T*1.3, 8.1, 6.6)), 4.0);
float grow = smoothstep(0.12, 0.55, Am);      // first only a thin glow along the frames and at the nose, then the body
float kbody = (0.85*tongues*tongues) * (0.50 + 0.50*threads) * hub * (0.25 + 0.75*back + 0.5*fres) * grow;
float khot = core*1.0 + rim*(0.25 + 0.75*tongues)*(0.40 + 0.60*back)*0.8;
float k = (kbody + khot*0.9 + spark*0.8*grow*(0.25 + 0.75*back)) * flick * Am;
float heat = saturate(khot*1.1 + kbody*0.20);
float3 col = lerp(float3(1.0, 0.16, 0.05), float3(1.0, 0.40, 0.24), saturate(k*1.4));      // deep orange -> orange-pink
col = lerp(col, float3(1.0, 0.86, 0.66), saturate(heat*heat*heat*1.2));                   // white-yellow only where it is hottest
return col * k * Br * (1.0 + 1.2*heat);
'''
    o = g.custom(code, [('P', lp), ('N', nrm), ('V', cam), ('T', tm), ('Am', am), ('Tear', tear), ('E', uv1), ('Br', br)], 'f3')
    g.out(o, MP.MP_EMISSIVE_COLOR); g.done()
    a = s1u.find('ck_glass'); a.static_mesh_component.set_overlay_material(m)
    return m


STEAM = [(99.9, 0.0), (100.5, 1.0), (116.0, 1.0), (128.0, 0.0)]
T_TOUCH = 100.0
BOX_C, BOX_E = (0.0, 0.0, 11.0), (36.0, 36.0, 12.0)          # metres: the box the steam lives in (the mesh and the shader)


def build_steam():
    """the cloud thrown up by the engines at touchdown: noise marched along the ray inside a box around the ship"""
    c2 = collection()
    m = new_mat('M_SteamVol', shading=unreal.MaterialShadingModel.MSM_UNLIT, blend=unreal.BlendMode.BLEND_ALPHA_COMPOSITE, two_sided=True)
    g = G(m)
    cam = g.node(unreal.MaterialExpressionCameraPositionWS); v = g.node(unreal.MaterialExpressionCameraVectorWS)
    dep = g.node(unreal.MaterialExpressionSceneDepth); side = g.node(unreal.MaterialExpressionTwoSidedSign)
    scr = g.node(unreal.MaterialExpressionScreenPosition)
    am = g.mpc(c2, 'Steam'); age = g.mpc(c2, 'SteamAge')
    col = g.vec('Color', (1.0, 1.0, 1.0)); br = g.scalar('Brightness', 1.5)
    code = NOISE3.replace('};' + chr(10) + 'U u;', ' float fbm3(float3 p){ return 0.55*n3(p) + 0.30*n3(p*2.17 + 3.1) + 0.15*n3(p*4.6 + 7.7); }' + chr(10) + '};' + chr(10) + 'U u;') + r'''
Alpha = 0.0;
if (Am <= 0.001 || Side > 0.0) return float3(0.0, 0.0, 0.0);         // drawn once: by the far walls of the box
float3 ro = Cam * 0.01; float3 rd = normalize(-V);                    // metres
float3 bc = float3(BCX, BCY, BCZ), be = float3(BEX, BEY, BEZ);
float3 inv = 1.0 / (rd + float3(1e-5, 1e-5, 1e-5));
float3 ta = (bc - be - ro) * inv, tb = (bc + be - ro) * inv;
float3 tmn = min(ta, tb), tmx = max(ta, tb);
float t0 = max(max(tmn.x, tmn.y), max(tmn.z, 0.0)); float t1 = min(min(tmx.x, tmx.y), tmx.z);
t1 = min(t1, Depth * 0.01 / max(dot(rd, ResolvedView.ViewForward), 0.05));     // nothing behind what is solid
if (t1 <= t0) return float3(0.0, 0.0, 0.0);
const int N = 28; float ds = (t1 - t0) / N;
float jit = frac(sin(dot(UV, float2(12.9898, 78.233)) + Age * 3.7) * 43758.5453);
float3 L = normalize(float3(-0.9848, 0.0, 0.1736));
float a = Age;
float R = 5.0 + 10.0*(1.0 - exp(-a/4.0)) + 0.5*a;     // the ring of the blast runs outward over the water
float sr = 3.5 + 0.5*a; float H = min(5.0 + 2.6*a, 20.0); // ...gets wider and taller
float thr = 0.02 + 0.018*a;                             // ...and is eaten away as it ages
float amp = Am * 1.8 / pow(1.0 + a/6.0, 1.1);
float3 drift = float3(-0.25*a, 0.0, 0.0);
float Tr = 1.0; float3 C = float3(0.0, 0.0, 0.0);
for (int i = 0; i < N; i++) {
  float3 p = ro + rd * (t0 + (i + jit) * ds);
  float r = length(p.xy - drift.xy); float z = p.z;
  float rr = (r - R)/sr;                                              // (not pow(): a negative base gives NaN and kills the cloud)
  float ring = exp(-rr*rr) + 1.3*exp(-r*r/90.0)*saturate(1.0 - a/5.0);  // the ring, and at first a burst around the ship itself
  float hgt = pow(saturate(1.0 - z/H), 0.7) * smoothstep(-0.3, 0.5, z);
  float3 e = (p - float3(1.0, 0.0, 2.6)) / float3(7.0, 2.1, 1.75);
  float keep = smoothstep(1.0, 1.15, length(e));                       // none of it inside the ship
  float3 q = p*0.22 + float3(a*0.05, 0.0, -a*0.55);              // the billows climb
  float base = saturate(ring*hgt) * keep;
  // the smooth shape is eaten by the noise from its edges: billows, not a haze
  float d = saturate(base*1.5 - (1.0 - u.fbm3(q))*1.9 - thr) * amp;
  if (d > 0.001) {
    float d2 = saturate(base*1.5 - (1.0 - u.n3(q + L*0.38))*1.9 - thr) * amp;
    float sh = exp(-2.6*d2);                                           // how much sun gets here
    float up = saturate(z/H);
    float3 c = lerp(float3(0.40, 0.45, 0.53), float3(1.0, 0.98, 0.95), sh*(0.50 + 0.50*up));
    float al = 1.0 - exp(-d * ds * 0.38);
    C += Tr * al * c; Tr *= 1.0 - al;
    if (Tr < 0.02) break;
  }
}
Alpha = 1.0 - Tr;
return C * Col * Br;
'''
    code = code.replace('BCX', '%.1f' % BOX_C[0]).replace('BCY', '%.1f' % BOX_C[1]).replace('BCZ', '%.1f' % BOX_C[2])
    code = code.replace('BEX', '%.1f' % BOX_E[0]).replace('BEY', '%.1f' % BOX_E[1]).replace('BEZ', '%.1f' % BOX_E[2])
    o = g.custom(code, [('Cam', cam), ('V', v), ('Depth', dep), ('Side', side), ('UV', scr, 'ViewportUV'), ('Am', am), ('Age', age), ('Col', col), ('Br', br)],
                 'f3', outs=[('Alpha', 'f1')])
    g.out(o, MP.MP_EMISSIVE_COLOR); g.out(o, MP.MP_OPACITY, 'Alpha')
    # the far walls of the box lie behind the water and the ground: without this the steam is cut off along the waterline
    # (the ray itself stops at whatever is solid, see Depth above)
    m.set_editor_property('disable_depth_test', True)
    g.done()
    a = s1u.find('SteamVol')
    if a is None:
        a = s1u.spawn(unreal.StaticMeshActor, 'SteamVol', loc=(0, 0, 0), folder='Props')
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(EAL.load_asset('/Engine/BasicShapes/Cube')); c.set_material(0, m)
    a.set_actor_location(unreal.Vector(BOX_C[0] * 100.0, BOX_C[1] * 100.0, BOX_C[2] * 100.0), False, False)
    a.set_actor_scale3d(unreal.Vector(BOX_E[0] * 2.0, BOX_E[1] * 2.0, BOX_E[2] * 2.0))
    c.set_editor_property('cast_shadow', False); c.set_editor_property('translucency_sort_priority', -5)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property('affect_distance_field_lighting', False)
    return m


CLOUD = [(74.6, 0.0), (75.0, 1.0), (80.6, 1.0), (81.0, 0.0)]      # the ship is between 2.9 km and 0.5 km: the layer is 1.0 - 2.2 km
CLOUD_BOT, CLOUD_TOP = 1000.0, 2200.0
CLOUD_C, CLOUD_E = (-10000.0, 0.0, 1600.0), (6500.0, 3000.0, 1300.0)       # metres: the box the camera is inside of meanwhile


def build_cloud():
    """the break through the cloud layer: a slab of cloud between two heights, marched along the ray around the camera.
    From above its top comes up at us, inside it is a white-out with wisps streaming past, then the base lifts away
    and the sea opens. (The old version was a flat veil over the screen.)"""
    c2 = collection()
    m = new_mat('M_CloudVol', shading=unreal.MaterialShadingModel.MSM_UNLIT, blend=unreal.BlendMode.BLEND_ALPHA_COMPOSITE, two_sided=True)
    g = G(m)
    cam = g.node(unreal.MaterialExpressionCameraPositionWS); v = g.node(unreal.MaterialExpressionCameraVectorWS)
    dep = g.node(unreal.MaterialExpressionSceneDepth); side = g.node(unreal.MaterialExpressionTwoSidedSign)
    scr = g.node(unreal.MaterialExpressionScreenPosition)
    en = g.mpc(c2, 'Cloud'); tm = g.mpc(c2, 'FxTime'); br = g.scalar('Brightness', 1.5)
    code = NOISE3.replace('};' + chr(10) + 'U u;', ' float fbm3(float3 p){ return 0.55*n3(p) + 0.30*n3(p*2.17 + 3.1) + 0.15*n3(p*4.6 + 7.7); }' + chr(10) + '};' + chr(10) + 'U u;') + r'''
Alpha = 0.0;
if (En <= 0.001 || Side > 0.0) return float3(0.0, 0.0, 0.0);
float3 ro = Cam * 0.01; float3 rd = normalize(-V);                    // metres
float t0 = 2.5;                                                        // just outside the glass
float t1 = min(700.0, Depth * 0.01 / max(dot(rd, ResolvedView.ViewForward), 0.05));
if (t1 <= t0) return float3(0.0, 0.0, 0.0);
const int N = 24;
float jit = frac(sin(dot(UV, float2(12.9898, 78.233)) + T * 3.7) * 43758.5453);
float3 L = normalize(float3(-0.9848, 0.0, 0.1736));
float3 flow = float3(1.0, 0.0, -0.18) * (T * 0.9);                     // the wisps stream past: we fly forward and down
float Tr = 1.0; float3 C = float3(0.0, 0.0, 0.0); float tp = t0;
for (int i = 0; i < N; i++) {
  float f = (i + jit) / N; float tt = t0 + (t1 - t0) * f * f;         // short steps near the eye, long ones far away
  float ds = tt - tp; tp = tt;
  float3 p = ro + rd * tt;
  float prof = smoothstep(BOT - 120.0, BOT + 180.0, p.z) * smoothstep(TOP + 120.0, TOP - 180.0, p.z);
  if (prof > 0.001) {
    float3 q = (p - ro) * float3(0.0045, 0.016, 0.016) + flow;       // stretched along the flight: shreds rushing past
    float d = saturate(prof * (0.30 + 1.55*u.fbm3(q)) - 0.52);
    if (d > 0.001) {
      float d2 = saturate(prof * (0.30 + 1.55*u.n3(q + L*0.5)) - 0.52);
      float sh = exp(-2.2*d2);
      float3 c = lerp(float3(0.42, 0.47, 0.55), float3(1.0, 0.99, 0.97), sh);
      float al = 1.0 - exp(-d * ds * 0.028);
      C += Tr * al * c; Tr *= 1.0 - al;
      if (Tr < 0.02) break;
    }
  }
}
// inside the layer the eye has nothing to hold on to: lighter and darker masses rush past
float wv = u.n3(rd*3.5 + float3(T*2.6, 0.0, T*0.6))*0.65 + u.n3(rd*9.0 + float3(T*6.0, 1.7, T*1.1))*0.35;
Alpha = (1.0 - Tr) * En;
return C * (0.78 + 0.44*wv) * (Br * En);
'''
    code = code.replace('BOT', '%.1f' % CLOUD_BOT).replace('TOP', '%.1f' % CLOUD_TOP)
    o = g.custom(code, [('Cam', cam), ('V', v), ('Depth', dep), ('Side', side), ('UV', scr, 'ViewportUV'), ('En', en), ('T', tm), ('Br', br)],
                 'f3', outs=[('Alpha', 'f1')])
    g.out(o, MP.MP_EMISSIVE_COLOR); g.out(o, MP.MP_OPACITY, 'Alpha')
    m.set_editor_property('disable_depth_test', True)
    g.done()
    a = s1u.find('CloudVol')
    if a is None:
        a = s1u.spawn(unreal.StaticMeshActor, 'CloudVol', loc=(0, 0, 0), folder='Props')
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(EAL.load_asset('/Engine/BasicShapes/Cube')); c.set_material(0, m)
    a.set_actor_location(unreal.Vector(CLOUD_C[0] * 100.0, CLOUD_C[1] * 100.0, CLOUD_C[2] * 100.0), False, False)
    a.set_actor_scale3d(unreal.Vector(CLOUD_E[0] * 2.0, CLOUD_E[1] * 2.0, CLOUD_E[2] * 2.0))
    c.set_editor_property('cast_shadow', False); c.set_editor_property('translucency_sort_priority', -6)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property('affect_distance_field_lighting', False)
    return m


def fx(t):
    """values of the new effects at story time t"""
    return {'Plasma': round(ease(PLASMA, t)[0], 4), 'PlasmaTear': round(ease(TEAR, t)[0], 4), 'FxTime': round(t, 4), 'Steam': round(ease(STEAM, t)[0], 4), 'SteamAge': round(max(0.0, t - T_TOUCH), 3), 'Cloud': round(ease(CLOUD, t)[0], 4)}


def apply(t):
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); c2 = EAL.load_asset(MPC2)
    for k, v in fx(t).items(): unreal.MaterialLibrary.set_scalar_parameter_value(w, c2, k, float(v))
    # the old flat plasma over the screen is switched off (a post-process material is all-or-nothing: any weight above
    # zero showed it in full, so in the game it used to pop in at 0:52 and out at 1:08)
    T.A('PPV_Plasma').set_editor_property('blend_weight', 0.0)
    T.A('PPV_Spray').set_editor_property('blend_weight', 0.0)
    T.A('PPV_Cloud').set_editor_property('blend_weight', 0.0)          # and the flat veil of the cloud layer - to the cloud volume          # the flat white veil at touchdown gives way to the steam volume
    # the fire lights the cockpit: a warm flickering light in front of the panel
    am = ease(PLASMA, t)[0]; la = T.A('PlasmaGlow'); lc = la.point_light_component
    fl = flick(t); gi = round(60.0 * am * fl, 2)
    lc.set_intensity(gi); lc.set_visibility(gi > 0.0)
    lc.set_light_color(unreal.LinearColor(1.0, 0.46 + 0.10 * min(fl, 1.2), 0.20))
    if gi > 0.0:                          # the light trembles a little in front of the panel: the shadows of the frames move
        la.set_actor_location(_ship_point(t, (5.9 + 0.10 * n1(t * 7.0, 51), 0.12 * n1(t * 5.3, 52), 3.25 + 0.08 * n1(t * 6.1, 53))), False, False)


def flick(t):
    """the same uneven breathing as in the material (not the same numbers: the eye only reads the rhythm)"""
    slow = 0.60 + 0.40 * (0.5 + 0.5 * n1(t * 3.1, 61)); quick = 0.80 + 0.20 * (0.5 + 0.5 * n1(t * 9.7, 62))
    surge = 0.45 * max(0.0, n1(t * 1.3, 63)) ** 4
    return slow * quick * (0.93 + 0.07 * math.sin(t * 41.0)) + surge


def _ship_point(t, p):
    sx, sy, sz, sp, syaw, sr = T.ship_pose(t)
    v = unreal.MathLibrary.greater_greater_vector_rotator(unreal.Vector(p[0] * 100.0, p[1] * 100.0, p[2] * 100.0), unreal.Rotator(pitch=sp, yaw=syaw, roll=sr))
    return unreal.Vector(v.x + sx * 100.0, v.y + sy * 100.0, v.z + sz * 100.0)


_prev = [None]
def install():
    if _prev[0] is None: _prev[0] = T.apply_time
    base = _prev[0]
    def both(t):
        base(t); apply(t)
    T.apply_time = both
    return 'hooked'
