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
    want = ['Plasma', 'PlasmaTear', 'Steam', 'SteamAge', 'Cloud', 'FxTime', 'Spray', 'SprayCeil', 'Foam', 'FoamOut']
    c = unreal.load_asset(MPC2 + '.' + MPC2.rsplit('/', 1)[1]) if EAL.does_asset_exist(MPC2) else None
    if c is None:
        return mu.mpc_asset(MPC2, scalars=[(n, 0.0) for n in want], vectors=[])
    # new parameters are APPENDED: writing the whole list anew gives every parameter a new id, and every material built
    # before loses its parameters ("invalid parameter", the default material is shown) - it happened on 2026-11-28
    sp = list(c.get_editor_property('scalar_parameters')); have = [str(q.get_editor_property('parameter_name')) for q in sp]
    add = [n for n in want if n not in have]
    if add:
        for n in add:
            x = unreal.CollectionScalarParameter(); x.set_editor_property('parameter_name', n); x.set_editor_property('default_value', 0.0); sp.append(x)
        c.set_editor_property('scalar_parameters', sp); EAL.save_loaded_asset(c, False)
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
    m = new_mat('M_PlasmaGlass', shading=unreal.MaterialShadingModel.MSM_UNLIT, blend=unreal.BlendMode.BLEND_ALPHA_COMPOSITE, two_sided=True)
    g = G(m)
    wp = g.wpos()
    lp = g.node(unreal.MaterialExpressionTransformPosition, transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    g.link(wp, '', lp, '')
    nrm = g.node(unreal.MaterialExpressionVertexNormalWS); cam = g.node(unreal.MaterialExpressionCameraVectorWS)
    am = g.mpc(c2, 'Plasma'); tear = g.mpc(c2, 'PlasmaTear'); tm = g.mpc(c2, 'FxTime'); br = g.scalar('Brightness', 5.0)
    uv1 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    foam = g.mpc(c2, 'Foam'); fout = g.mpc(c2, 'FoamOut'); fbr = g.scalar('FoamBrightness', 1.6)
    code = NOISE3 + r'''
float3 p = P * 0.01;                         // metres in the space of the ship; +Y is the nose, Z is up
float s = p.y;
float2 c = float2(p.x*1.12 + 0.16, p.z - 2.50);  // across the axis of the ship; a little off-centre and stretched: no perfect fan
float r = length(c); float th = atan2(c.y, c.x);
float rho = r - s*0.55;                       // grows along the flow: outward from the nose and back over the canopy
float edge = 1.0 - saturate(E.x);             // 1 at the frame of the pane, 0 in its middle
// the flow wavers: the lines are not straight rays
float w1 = u.n3(float3(th*1.2, rho*0.7 - T*1.0, 3.0)) - 0.5;
float w2 = u.n3(float3(th*3.1, rho*1.6 - T*2.2, 8.0)) - 0.5;
float tw = th + w1*1.35 + w2*0.55 + 0.22*sin(rho*1.3 - T*0.7 + th*3.0);     // the flow wanders: every thread bends its own way
// the glowing gas: tongues with gaps. Far back, and while the sheath tears, only the densest tongues are left
float body = u.n3(float3(tw*2.2, rho*1.0 - T*2.6, 1.0))*0.55 + u.n3(float3(tw*5.0, rho*2.1 - T*4.4, 7.0))*0.30 + u.n3(float3(tw*11.0, rho*4.0 - T*7.0, 2.0))*0.15;
float back = smoothstep(2.6, 6.2, s);         // 1 at the nose ... 0 at the rear of the canopy
float lo = lerp(0.56, 0.38, back) + 0.26*Tear;
float tongues = smoothstep(lo, lo + 0.30, body);
// thin fast threads and sparks - short bright dashes carried away: the speed
float st1 = u.n3(float3(tw*26.0, rho*0.8 - T*7.0, 5.0)); float st2 = u.n3(float3(tw*75.0, rho*1.3 - T*16.0, 9.0));
float st3 = u.n3(float3(tw*140.0, rho*2.1 - T*21.0, 3.0));
float threads = smoothstep(0.35, 0.90, st1)*0.55 + pow(smoothstep(0.55, 0.95, st2), 2.0)*0.75 + pow(smoothstep(0.62, 0.97, st3), 3.0)*0.6;
// threads of different length: each is switched on and off along the flow; none of them reaches the nose itself
threads *= smoothstep(0.22, 0.62, u.n3(float3(tw*26.0, rho*0.33 - T*3.2, 2.2))) * smoothstep(0.45, 1.5, r);
float2 sc = float2(tw*95.0, rho*4.5 - T*24.0); float2 ci = floor(sc); float2 cf = frac(sc);
float spark = step(0.945, u.h3(float3(ci, 4.0))) * smoothstep(0.5, 0.05, abs(cf.x - 0.5)) * smoothstep(0.0, 0.3, cf.y) * smoothstep(1.0, 0.55, cf.y);
float grow = smoothstep(0.12, 0.55, Am);      // first only a thin glow along the frames and at the nose, then the body
float hub = smoothstep(0.25, 0.9, r);         // no converging lines at the nose itself: there is only the glow of the shock
float core = exp(-r*r*2.6) * smoothstep(1.25, 0.45, r);   // the shock in front of the nose: the hottest place (and nothing of it on the far panes)
float rim = pow(edge, 5.0);                   // the frames shed hot gas: a narrow hot line along every frame
float fres = pow(1.0 - saturate(abs(dot(normalize(N), normalize(V)))), 1.5);
// the light breathes unevenly: slow surges, a quick tremble
float flick = (0.60 + 0.40*u.n3(float3(T*3.1, 1.7, 4.2))) * (0.80 + 0.20*u.n3(float3(T*9.7, 5.5, 2.0))) * (0.93 + 0.07*sin(T*41.0)) + 0.45*pow(u.n3(float3(T*1.3, 8.1, 6.6)), 4.0);
float kbody = (0.85*tongues*tongues) * (0.50 + 0.50*threads) * hub * (0.25 + 0.75*back + 0.5*fres) * grow;
float khot = core*(0.45 + 0.55*grow) + rim*(0.25 + 0.75*tongues)*(0.40 + 0.60*back)*0.8;
float k = (kbody + khot*0.9 + spark*0.8*grow*(0.25 + 0.75*back)) * flick * Am;
float heat = saturate(khot*1.1 + kbody*0.20);
float3 col = lerp(float3(1.0, 0.16, 0.05), float3(1.0, 0.40, 0.24), saturate(k*1.4));      // deep orange -> orange-pink
col = lerp(col, float3(1.0, 0.86, 0.66), saturate(heat*heat*heat*1.2));                   // white-yellow only where it is hottest
float3 fire = col * k * Br * (1.0 + 1.2*heat);
// ---- the blow of the wave: white water thrown over the canopy from the nose and from above; then it breaks up into bubbles
Alpha = 0.0;
if (Fo > 0.001) {
  float arrive = (s - 3.0)/3.6 + 0.30*(p.z - 2.9);                    // the nose and the top are hit first
  float fn1 = u.n3(float3(p.x*3.6, s*1.8 + T*5.0, p.z*3.6 - T*3.0));     // sheets sliding back and down
  float fn2 = u.n3(float3(p.x*7.0, s*3.4 + T*11.0, p.z*7.0 - T*6.0));
  float fn3 = u.n3(float3(p.x*19.0, s*8.0 + T*17.0, p.z*19.0));
  float cover = smoothstep(0.0, 0.22, Fo*2.1 - (1.05 - arrive) + (fn1 - 0.5)*0.46 + (fn2 - 0.5)*0.34 + (fn3 - 0.5)*0.14);     // a ragged edge, not smooth blots
  float holes = smoothstep(0.0, 0.30, Fx*1.5 - (0.35 + 0.65*fn1) + (fn2 - 0.5)*0.35);    // it opens in patches as it passes
  float a = cover * (1.0 - holes);
  float tex = 0.55 + 0.30*fn2 + 0.25*fn3 - 0.25*fn1;                  // foam: lighter crests, greyer hollows
  float3 fc = float3(0.82, 0.88, 0.90) * tex * Fb * lerp(1.0, 0.55, Fx);
  fire = fire * (1.0 - a) + fc * a;
  Alpha = a * (0.94 + 0.06*fn3);
}
return fire;
'''
    o = g.custom(code, [('P', lp), ('N', nrm), ('V', cam), ('T', tm), ('Am', am), ('Tear', tear), ('E', uv1), ('Br', br), ('Fo', foam), ('Fx', fout), ('Fb', fbr)],
                 'f3', outs=[('Alpha', 'f1')])
    g.out(o, MP.MP_EMISSIVE_COLOR); g.out(o, MP.MP_OPACITY, 'Alpha'); g.done()
    a = s1u.find('ck_glass'); a.static_mesh_component.set_overlay_material(m)
    return m


STEAM = [(99.9, 0.0), (100.5, 1.0), (126.0, 1.0), (138.0, 0.0)]
T_TOUCH = 100.0
BOX_C, BOX_E = (0.0, 0.0, 11.0), (44.0, 44.0, 12.0)          # metres: the box the steam lives in (the mesh and the shader)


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
const int N = 36; float ds = (t1 - t0) / N;
// the start of the march is shifted by a pattern that changes every frame: the anti-aliasing of the game averages it away
float2 px = UV * ResolvedView.ViewSizeAndInvSize.xy + 5.588238 * float(ResolvedView.StateFrameIndexMod8);
float jit = frac(52.9829189 * frac(0.06711056*px.x + 0.00583715*px.y));
float3 L = normalize(float3(-0.9848, 0.0, 0.1736));
float a = Age;
float R = 6.0 + 22.0*(1.0 - exp(-a/9.0));              // the ring of the blast runs outward over the water and slows down
float sr = 3.0 + 0.25*a;                                 // ...and gets wider
float Hr = 2.2 + 0.12*a;                                 // it stays low: a roll of steam on the water
float Hc = 4.0 + 3.0*a;                                  // the first burst around the ship climbs fast
float colm = saturate(1.0 - a/6.5);                      // ...and is gone in six seconds
float ero = min(0.007*a, 0.17);                          // everything is eaten away as it ages: lumps -> shreds
float amp = Am / (1.0 + a/34.0);
float Tr = 1.0; float3 C = float3(0.0, 0.0, 0.0);
for (int i = 0; i < N; i++) {
  float3 p = ro + rd * (t0 + (i + jit) * ds);
  float r = length(p.xy); float z = p.z;
  float3 e = (p - float3(1.0, 0.0, 2.6)) / float3(7.0, 2.1, 1.75);
  float keep = smoothstep(1.0, 1.15, length(e));                       // none of it inside the ship
  float low = smoothstep(-0.2, 0.3, z);
  float rr = (r - R)/sr;                                              // (not pow(): a negative base gives NaN and kills the cloud)
  float ring = exp(-rr*rr) * saturate(1.0 - z/Hr);
  float disc = 0.62 * saturate(1.15 - r/R) * saturate(1.0 - z/(Hr*0.8));   // what is left behind the ring: shreds low on the water
  float burst = exp(-r*r/56.0) * colm * saturate(1.0 - z/Hc);
  float base = max(max(ring, disc), burst) * low * keep;
  if (base > 0.02) {
    // lumps: the noise is cut at a threshold, so the steam has an edge; it drifts outward with the ring and upward
    float2 dr = p.xy / max(r, 0.1);
    float3 q = float3(p.xy - dr*(a*0.9), p.z - a*(0.25 + 0.9*colm)) * 0.30;
    float n = u.fbm3(q);
    float th = 0.60 - 0.34*base + ero;
    float d = smoothstep(th, th + 0.10, n) * saturate(base*3.0) * amp;
    if (d > 0.002) {
      float n2 = u.n3(q + L*0.36)*0.62 + u.n3((q + L*0.36)*2.17 + 3.1)*0.38;       // towards the sun
      float sh = 1.0 - smoothstep(th - 0.04, th + 0.16, n2);                         // 1 = the sun reaches it
      float up = saturate(z / max(lerp(Hr, Hc, colm), 0.5));
      float3 c = lerp(float3(0.36, 0.42, 0.52), float3(1.0, 0.98, 0.94), saturate(sh*0.8 + 0.2*up));
      float al = 1.0 - exp(-d * ds * 1.1);
      C += Tr * al * c; Tr *= 1.0 - al;
      if (Tr < 0.02) break;
    }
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
float2 px = UV * ResolvedView.ViewSizeAndInvSize.xy + 5.588238 * float(ResolvedView.StateFrameIndexMod8);
float jit = frac(52.9829189 * frac(0.06711056*px.x + 0.00583715*px.y));         // changes every frame: the game's anti-aliasing averages it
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


# ---- the blow of the wave (7:32 - 7:44)
SPRAY = [(454.5, 0.0), (458.6, 1.0), (460.4, 1.0), (461.2, 0.0)]            # the canopy of spray over the sky
FRONT_T0, FRONT_T1 = 454.6, 459.3
def front_z(t):
    """height of the foam front (m): it starts at the crest and comes down the face faster and faster"""
    uu = min(max((t - FRONT_T0) / (FRONT_T1 - FRONT_T0), 0.0), 1.0)
    return 2220.0 - 2070.0 * uu ** 1.9 - 300.0 * max(0.0, t - FRONT_T1)
# how much of the glass the white water covers. Once the underwater picture has taken over (its own white veil, 459.95)
# the foam on the glass is switched off: left on, it shone through as a white rim along the frames of the canopy
FOAM = [(458.9, 0.0), (459.5, 0.42), (459.9, 1.0), (459.92, 1.0), (459.955, 0.0)]      # full at frame 11038, off at 11039 - where the underwater picture comes on
FOAM_OUT = [(460.55, 0.0), (462.6, 1.0)]                                      # ...and how far it has broken up into bubbles
# the light from above goes out as the ship is dragged down, and comes back as it rises to the surface (8:20): without the
# way back the picture jumped to full light at the moment of surfacing
DEEP = [(460.0, 0.0), (466.0, 0.6), (478.0, 1.0), (487.0, 1.0), (498.5, 0.0)]
SPRAY_C, SPRAY_E = (-300.0, 0.0, 700.0), (2500.0, 1500.0, 1600.0)


def build_spray():
    """before the blow the crest of the wave collapses: white water comes down the face at the ship (drawn on the face of
    the wave itself, by the depth of the scene), spray torn off the crest is blown over us and shuts the band of sky,
    and in the last second the spray is all around. Spray = how far the canopy has come (0..1), SprayCeil = the height
    of the foam front in metres (world). The first version - a fog above a ceiling - came out as a flat grey veil."""
    c2 = collection()
    m = new_mat('M_SprayVol', shading=unreal.MaterialShadingModel.MSM_UNLIT, blend=unreal.BlendMode.BLEND_ALPHA_COMPOSITE, two_sided=True)
    g = G(m)
    cam = g.node(unreal.MaterialExpressionCameraPositionWS); v = g.node(unreal.MaterialExpressionCameraVectorWS)
    dep = g.node(unreal.MaterialExpressionSceneDepth); side = g.node(unreal.MaterialExpressionTwoSidedSign)
    scr = g.node(unreal.MaterialExpressionScreenPosition)
    en = g.mpc(c2, 'Spray'); ce = g.mpc(c2, 'SprayCeil'); tm = g.mpc(c2, 'FxTime'); br = g.scalar('Brightness', 1.0)
    code = NOISE3.replace('};' + chr(10) + 'U u;', ' float fbm3(float3 p){ return 0.55*n3(p) + 0.30*n3(p*2.17 + 3.1) + 0.15*n3(p*4.6 + 7.7); }' + chr(10) + '};' + chr(10) + 'U u;') + r"""
Alpha = 0.0;
if (En <= 0.001 || Side > 0.0) return float3(0.0, 0.0, 0.0);
float3 ro = Cam * 0.01; float3 rd = normalize(-V);                    // metres
float dist = Depth * 0.01 / max(dot(rd, ResolvedView.ViewForward), 0.05);     // along the ray to what is solid
if (dist < 4.0) return float3(0.0, 0.0, 0.0);                          // the cockpit stays clear
const float Hc = 2138.0; float Xc = 150.0 * (460.0 - T);              // the crest: its height and where it is at this second
float3 C = float3(0.0, 0.0, 0.0); float A = 0.0;
float3 pw = ro + rd * min(dist, 20000.0);
if (pw.z < Hc + 250.0) {                                              // (the sky of the storm is a solid plane of overcast at 2600 m)
  // ---- the face of the wave: the crest has collapsed, white water comes down the slope at us
  float lob = u.n3(float3(pw.y*0.0035, T*0.22, 1.0))*0.60 + u.n3(float3(pw.y*0.012, T*0.5, 5.0))*0.28 + u.n3(float3(pw.y*0.045, pw.z*0.03, T*0.9))*0.12;
  float run = max(Hc - Front, 0.0);                                    // how far down the front has come
  float h = pw.z - (Front + (lob - 0.5) * (60.0 + 0.30*run));          // above the (lobed) front: the foam has passed here
  float halo = 30.0 + 0.10*dist;                                        // spray rolling ahead of the front
  if (h > -halo) {
    float3 q = float3(pw.y, (pw.z + 230.0*T)*0.5, pw.x*0.5);           // the pattern runs down with the water, stretched along the run
    float w3 = saturate(5000.0/dist - 1.0), w4 = saturate(1675.0/dist - 1.0);      // small detail only where it is bigger than a few pixels
    float n = (u.n3(q*0.0065)*0.46 + u.n3(q*0.017 + 3.1)*0.27 + u.n3(q*0.05 + 5.3)*0.17*w3 + u.n3(q*0.15 + 7.9)*0.10*w4) / (0.73 + 0.17*w3 + 0.10*w4);
    float body = saturate(h / (150.0 + 0.15*run));                      // 0 at the front, 1 well behind it
    float k = 1.0 + h/halo;
    float a = (h > 0.0) ? saturate((n - lerp(-0.30, 0.32, body)) * 4.0) : k*k * saturate(0.25 + 1.3*n) * 0.85;
    float3 c = lerp(float3(0.050, 0.058, 0.070), float3(0.170, 0.180, 0.188), saturate(n*1.5 - 0.25));     // grey in the hollows, white on the billows
    c *= 1.0 + 0.18*(1.0 - body);                                       // the front itself is the thickest and the whitest
    C = c * a; A = a;
  }
} else if (rd.z > 0.03) {
  // ---- the sky: spray torn off the crest is blown over us and shuts the sky
  float3 pc = ro + rd * ((Hc + 120.0 - ro.z) / rd.z);
  float reach = 1700.0 * En;                                           // metres in front of the crest
  float rg = u.n3(float3(pc.y*0.0016, T*0.3, 9.0))*0.6 + u.n3(float3(pc.y*0.006, pc.x*0.003 + T*0.5, 4.0))*0.4;
  float e = (pc.x - Xc) + reach * (0.55 + 0.9*rg);                     // > 0: under the canopy
  if (e > -400.0) {
    float3 q = float3(pc.x + 260.0*T, pc.y, T*14.0);                   // blown towards us
    float n = u.n3(q*float3(0.0016, 0.004, 0.07))*0.55 + u.n3(q*float3(0.005, 0.011, 0.07) + 2.7)*0.30 + u.n3(q*float3(0.016, 0.03, 0.07) + 5.1)*0.15;
    float a = saturate((e + (n - 0.5)*600.0) / 250.0);
    float3 c = lerp(float3(0.034, 0.037, 0.041), float3(0.009, 0.011, 0.014), saturate(e/900.0 + (n - 0.5)*0.8)) * (0.8 + 0.4*n);   // thin edges let the light through
    C = c * a; A = a;
  }
}
// ---- the white water arrives: spray all around, streaming past from up the slope
float eng = smoothstep(300.0, 30.0, Front - ro.z);
if (eng > 0.001) {
  // two shells of noise around the eye, the noise flies through them from up the slope: nearer = faster (no point that
  // everything streams out of: that looked drawn)
  float3 ax = float3(0.34, 0.0, 0.94);
  float3 f1 = rd*14.0 - ax*(T*38.0); float3 f2 = rd*45.0 - ax*(T*60.0);
  float n = (u.n3(f1*0.35)*0.6 + u.n3(f1*0.9 + 2.1)*0.4)*0.55 + (u.n3(f2*0.12)*0.6 + u.n3(f2*0.31 + 4.7)*0.4)*0.45;
  float a = eng * saturate(0.35 + 0.9*n + 0.6*(eng - 0.5));
  float3 c = lerp(float3(0.060, 0.068, 0.080), float3(0.170, 0.180, 0.188), saturate(n*1.4 - 0.2));
  C = C*(1.0 - a) + c*a; A = A + a*(1.0 - A);
}
Alpha = A;
return C * Br;
"""
    o = g.custom(code, [('Cam', cam), ('V', v), ('Depth', dep), ('Side', side), ('UV', scr, 'ViewportUV'), ('En', en), ('Front', ce), ('T', tm), ('Br', br)],
                 'f3', outs=[('Alpha', 'f1')])
    g.out(o, MP.MP_EMISSIVE_COLOR); g.out(o, MP.MP_OPACITY, 'Alpha')
    m.set_editor_property('disable_depth_test', True)
    g.done()
    spray_actor(m)
    return m


def spray_actor(m=None):
    """the box of the spray in the level (the material is taken as it is saved, when not given)"""
    if m is None: m = unreal.load_asset('/Game/Scene1/Materials/M_SprayVol.M_SprayVol')
    a = s1u.find('SprayVol')
    if a is None:
        a = s1u.spawn(unreal.StaticMeshActor, 'SprayVol', loc=(0, 0, 0), folder='Props')
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(EAL.load_asset('/Engine/BasicShapes/Cube')); c.set_material(0, m)
    a.set_actor_location(unreal.Vector(SPRAY_C[0] * 100.0, SPRAY_C[1] * 100.0, SPRAY_C[2] * 100.0), False, False)
    a.set_actor_scale3d(unreal.Vector(SPRAY_E[0] * 2.0, SPRAY_E[1] * 2.0, SPRAY_E[2] * 2.0))
    # drawn AFTER the overcast, the veil and the mist of the wave (they are translucent, priority 0: at -7 they were painted
    # over the spray and hid it), but BEFORE what is on the canopy glass (foam, plasma: priority 10)
    c.set_editor_property('cast_shadow', False); c.set_editor_property('translucency_sort_priority', 2)
    gl = s1u.find('ck_glass')
    if gl is not None: gl.static_mesh_component.set_editor_property('translucency_sort_priority', 10)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property('affect_distance_field_lighting', False)
    return a


UW_EDITS = [
    # murk: darker, uneven, rushing past; the light from above goes out with the depth (Flood.b)
    ("fogc *= 0.82 + 0.32*turb;",
     "fogc *= (0.60 + 0.66*turb) * lerp(1.0, 0.50, Fd.b);" + chr(10) +
     "float murk = u.n3(dir*4.5 + float3(T*0.9, T*0.2, -T*1.4)); fogc *= 0.78 + 0.44*murk;"),
    # no neat fan of rays from one point: a patchy glow of the surface, dimmer and dimmer
    ("fogc += Lc.rgb * (glow*Lg.r + rays*Lg.g);",
     "float patchy = 0.40 + 1.0*u.n3(dir*2.3 + float3(T*0.21, -T*0.13, T*0.09));" + chr(10) +
     "fogc += Lc.rgb * (exp(-rr*rr*2.4)*Lg.r*patchy*0.8 + rays*Lg.g*0.10) * lerp(1.0, 0.22, Fd.b);"),
    # the bubbles go where the water goes in the world, not on the screen: when the ship is rolled over, their stream turns
    ("float2 mdir = normalize(Bm.xy);",
     "float3 Wf = normalize(float3(-0.35, 0.10, 1.0));" + chr(10) +
     "float2 mdir = normalize(float2(dot(Wf, ResolvedView.ViewRight), -dot(Wf, ResolvedView.ViewUp)) + float2(1.0e-4, 0.0));"),
    # many small fast bubbles instead of a few big round ones
    ("float bs = 13.0 * pow(1.55, fk);", "float bs = 24.0 * pow(1.45, fk);"),
    ("float spdk = (1.5 + 0.9*u.h1(fk*3.7 + 1.0)) * (1.0 - 0.10*fk);", "float spdk = (4.4 + 2.2*u.h1(fk*3.7 + 1.0)) * (1.0 - 0.10*fk);"),
    ("float rad = 0.06 + 0.17*r*r*r;", "float rad = 0.05 + 0.10*r*r*r;"),
    ("float ring = (r > 0.8 ? 1.0 : 0.0) * smoothstep(rad, rad*0.8, dd) * smoothstep(rad*0.3, rad*0.9, dd);",
     "float ring = (r > 0.93 ? 1.0 : 0.0) * smoothstep(rad, rad*0.8, dd) * smoothstep(rad*0.3, rad*0.9, dd);"),
    # the white water that came over the glass at the blow: a short white-out that opens in patches (Flood.a: 1 -> 0).
    # It has to be painted here: anything drawn on the glass itself is swallowed by the fog of the water
    ("return lerp(outside, SC.rgb, inside) * (1.0 - Fd.g);",
     "float vn1 = u.n3(dir*3.0 + float3(T*1.3, 0.0, -T*2.2)); float vn2 = u.n3(dir*9.0 + float3(-T*2.0, T*1.1, -T*4.0));" + chr(10) +
     "float veil = smoothstep(0.0, 0.35, Fd.a*1.6 - (0.30 + 0.70*vn1) + (vn2 - 0.5)*0.4);" + chr(10) +
     "outside = lerp(outside, float3(0.78, 0.90, 0.92) * (0.75 + 0.5*vn2) * Vb, veil);" + chr(10) +
     "return  lerp(outside, SC.rgb, inside) * (1.0 - Fd.g);"),
]
VEIL_BRIGHT = 0.70          # brightness of that white-out, in the units of the underwater picture


def patch_underwater():
    """the picture under water (M_PP_Underwater): murk, a fast stream of small bubbles that follows the world, a patchy
    light from above that goes out; the builder script n_underwater.py gets the same edits"""
    MEL_ = unreal.MaterialEditingLibrary
    m = unreal.load_asset('/Game/Scene1/Materials/M_PP_Underwater.M_PP_Underwater'); n = 0
    for e in MEL_.get_material_expressions(m):
        if not isinstance(e, unreal.MaterialExpressionCustom): continue
        code = e.get_editor_property('code'); c2 = code
        for old, new in UW_EDITS:
            if old in c2: c2 = c2.replace(old, new)
        c2 = __import__('re').sub(r'\* Vb|\* [0-9.]+ /\*Vb\*/', '* %.3f /*Vb*/' % VEIL_BRIGHT, c2)
        if c2 != code:
            e.set_editor_property('code', c2); n += 1
    if n:
        MEL_.recompile_material(m); EAL.save_loaded_asset(m, False)
    import os
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'n_underwater.py')
    txt = open(src, encoding='utf-8').read(); k = 0
    for old, new in UW_EDITS:
        if old in txt: txt = txt.replace(old, new); k += 1
    txt = __import__('re').sub(r'\* Vb|\* [0-9.]+ /\*Vb\*/', '* %.3f /*Vb*/' % VEIL_BRIGHT, txt)
    if k: open(src, 'w', encoding='utf-8', newline=chr(10)).write(txt)
    return n, k


_pose0 = [None]
def ship_pose2(t):
    """the ride up the slope and the tumble after the blow (director, 2026-11-28): the nose rears up and the ship heels,
    so the horizon sinks and stands on end; under water the ship is rolled about before it settles"""
    x, y, z, pt, yaw, r = _pose0[0](t)
    if T.T_LIFT < t < T.T_HIT:
        k = sstep((t - 453.0) / 6.5)
        pt += 10.0 * k
        r += -16.0 * k + 3.0 * n1(t * 1.7, 71) * k
    elif T.T_HIT <= t < T.T_HIT + 16.0:
        tau = t - T.T_HIT; e = math.exp(-tau / 4.0)
        pt += 10.0 * (1.0 - sstep(tau / 1.5)) + 24.0 * e * math.sin(1.25 * tau)
        r += -16.0 * (1.0 - sstep(tau / 1.2)) - 46.0 * e * math.sin(0.95 * tau)
        yaw += 30.0 * e * math.sin(0.6 * tau)
    return (x, y, z, pt, yaw, r)


def fx(t):
    """values of the new effects at story time t"""
    return {'Plasma': round(ease(PLASMA, t)[0], 4), 'PlasmaTear': round(ease(TEAR, t)[0], 4), 'FxTime': round(t, 4), 'Steam': round(ease(STEAM, t)[0], 4), 'SteamAge': round(max(0.0, t - T_TOUCH), 3), 'Cloud': round(ease(CLOUD, t)[0], 4),
            'Spray': round(ease(SPRAY, t)[0], 4), 'SprayCeil': round(front_z(t), 2),
            'Foam': round(ease(FOAM, t)[0] if t < T.T_UP else 0.0, 4), 'FoamOut': round(ease(FOAM_OUT, t)[0], 4)}


def apply(t):
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); c2 = EAL.load_asset(MPC2)
    for k, v in fx(t).items(): unreal.MaterialLibrary.set_scalar_parameter_value(w, c2, k, float(v))
    # the old flat plasma over the screen is switched off (a post-process material is all-or-nothing: any weight above
    # zero showed it in full, so in the game it used to pop in at 0:52 and out at 1:08)
    T.A('PPV_Plasma').set_editor_property('blend_weight', 0.0)
    T.A('PPV_Spray').set_editor_property('blend_weight', 0.0)
    T.A('PPV_Cloud').set_editor_property('blend_weight', 0.0)          # and the flat veil of the cloud layer - to the cloud volume          # the flat white veil at touchdown gives way to the steam volume
    # the fire lights the cockpit: a warm flickering light in front of the panel
    under(t)
    fa = s1u.find('PPV_Flash')
    if fa is not None: fa.set_editor_property('blend_weight', round(ease(FLASH, t)[0], 3))
    la = T.A('PlasmaGlow'); lc = la.point_light_component; v = light(t)
    lc.set_intensity(v[0] if v else 0.0); lc.set_visibility(bool(v and v[0] > 0.0))
    if v:
        lc.set_light_color(unreal.LinearColor(*v[1])); la.set_actor_location(v[2], False, False)


FLASH = [(458.9, 0.0), (459.6, 1.0), (459.95, 1.0), (460.05, 0.0)]       # weight of PPV_Flash: its exposure bias replaces the storm's
FLASH_EV = 0.6


def build_flash():
    a = s1u.find('PPV_Flash')
    if a is None:
        a = s1u.spawn(unreal.PostProcessVolume, 'PPV_Flash', folder='Sky')
    a.set_editor_property('unbound', True); a.set_editor_property('blend_weight', 0.0); a.set_editor_property('priority', 50.0)
    st = a.get_editor_property('settings')
    st.set_editor_property('override_auto_exposure_bias', True); st.set_editor_property('auto_exposure_bias', FLASH_EV)
    a.set_editor_property('settings', st)
    return a


def flood(t):
    """(how far the water has taken the glass, blackout, depth) for the underwater picture, or None when it is not shown.
    New: the water is simply there once the foam has covered the glass; no waterline creeping up, no blackout."""
    if T.T_HIT - 0.05 <= t < T.T_UP - 0.4: return (1.0, 0.0, round(ease(DEEP, t)[0], 3), round(1.0 - ease(FOAM_OUT, t)[0], 3))
    return None


def under(t):
    fl = flood(t)
    if T.T_HIT - 1.3 <= t < T.T_UP - 0.4:
        w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        T.A('PPV_Underwater').set_editor_property('blend_weight', 1.0 if fl else 0.0)
        unreal.MaterialLibrary.set_vector_parameter_value(w, EAL.load_asset('/Game/Scene1/MPC_OtlivFX'), 'Flood', unreal.LinearColor(*(fl or (1.0, 0.0, 0.0, 1.0))))
        # (while the underwater picture is still off, its values already stand at "all water, full white veil": the game
        # blends between recorded frames, and with zeros here it showed for a frame or two a half-flooded glass with dark water)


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
    # the timeline's own pose is kept on the timeline module: this module may be reloaded many times
    if not hasattr(T, '_ship_pose_orig'): T._ship_pose_orig = T.ship_pose
    _pose0[0] = T._ship_pose_orig
    T.ship_pose = ship_pose2
    if _prev[0] is None: _prev[0] = T.apply_time
    base = _prev[0]
    def both(t):
        base(t); apply(t)
    T.apply_time = both
    return 'hooked'


def light(t):
    """the warm light of the plasma in the cockpit at time t: (candela, colour, place in the world) or None"""
    am = ease(PLASMA, t)[0]
    if am <= 0.0: return None
    fl = flick(t)
    return (round(60.0 * am * fl, 2), (1.0, 0.46 + 0.10 * min(fl, 1.2), 0.20),
            _ship_point(t, (5.9 + 0.10 * n1(t * 7.0, 51), 0.12 * n1(t * 5.3, 52), 3.25 + 0.08 * n1(t * 6.1, 53))))


def inject(rewrite=True):
    """Puts the new effects into the game without recording the scene again: the values by time are written into the
    frames rt_bake has already recorded (the collection MPC_Fx2, zero weight of the old flat overlays, the plasma light),
    then the sequence is written again from them. The level must already hold the overlay on the glass and the two
    volumes (build_plasma, build_steam, build_cloud) and be saved by rt_bake.prepare_game()."""
    import rt_bake as B
    from array import array
    B.load_data()
    j = B._J; d = j['data']; n = j['f1'] - j['f0'] + 1
    ts = [(j['f0'] + i) / float(B.FPS) for i in range(n)]
    vals = [fx(t) for t in ts]
    for name in vals[0].keys():
        d['S|MPC_Fx2|%s' % name] = [array('d', [v[name] for v in vals])]
    done = []
    for lb in ('PPV_Plasma', 'PPV_Spray', 'PPV_Cloud'):
        k = 'P|%s.BlendWeight' % lb
        if k in d: d[k] = [array('d', [0.0] * n)]; done.append(lb)
    ki, kc, kt = 'P|PlasmaGlow.Intensity', 'P|PlasmaGlow.LightColor', 'T|PlasmaGlow'
    lit = 0
    for i, t in enumerate(ts):
        v = light(t)
        if v is None:
            if ki in d: d[ki][0][i] = 0.0
            continue
        lit += 1
        if ki in d: d[ki][0][i] = v[0]
        if kc in d:
            for c in range(3): d[kc][c][i] = v[1][c]
        if kt in d:
            d[kt][0][i] = v[2].x; d[kt][1][i] = v[2].y; d[kt][2][i] = v[2].z
    B.save_data()
    return {'frames': n, 'collection': sorted(vals[0].keys()), 'old overlays zeroed': done, 'light frames': lit, 'has light keys': [k in d for k in (ki, kc, kt)],
            'rewrite': B.rewrite() if rewrite else None}


# ---------------------------------------------------------------- the blow of the wave into the game
# The pose of the ship has changed between the lift-off and 16 s after the blow, so these frames are recorded AGAIN, in
# place, by the same reading code as rt_bake uses (everything: transforms, lights, post-process, both collections).
# The rest of the 9 minutes stays as recorded. Order: M.install(); T.apply_time = M.apply_time3; spray_actor();
# build_flash(); install(); B.load_data(); impact_check() -> must be clean; impact_record(); impact_finish().
IMPACT_F0, IMPACT_F1 = 448 * 24, 502 * 24        # the pose changes till 476, the light under water till the surfacing at 500
SKIP_KEYS = ('T|PlasmaGlow',)            # an unlit lamp: where it lies does not matter, leave it as recorded
# the bubbles are set only under water; before that the value is whatever was set last (it differs from session to
# session and nothing shows it): keep the recorded one
KEEP_BEFORE = {'C|MPC_OtlivFX|Amounts': 459.7}


def _frame_vals(B, j, f):
    w = s1u.world(); out = {}
    T.apply_time(f / float(B.FPS))
    for lb, a in j['tr']: out['T|' + lb] = B._rel(a)
    for lb, a in j['vi']: out['V|' + lb] = (1.0 if B._hidden(a) else 0.0,)
    for pr in j['props']: out['P|' + pr[0]] = pr[7]()
    for lb, a, c, slot, mi, sc, ve in j['mats']:
        for nm in sc: out['M|%s|%s' % (lb, nm)] = (B.MEL.get_material_instance_scalar_parameter_value(mi, nm),)
        for nm in ve: out['M|%s|%s' % (lb, nm)] = B.MEL.get_material_instance_vector_parameter_value(mi, nm).to_tuple()
    for m, nm in j['sc']: out['S|%s|%s' % (m.get_name(), nm)] = (B.ML.get_scalar_parameter_value(w, m, nm),)
    for m, nm in j['ve']: out['C|%s|%s' % (m.get_name(), nm)] = B.ML.get_vector_parameter_value(w, m, nm).to_tuple()
    return out


def impact_check(times=(300.0, 440.0, 446.0, 480.0, 500.0, 530.0), tol=0.02):
    """does this editor session give the same frames as the ones recorded? (outside the part that is recorded again)
    -> {time: [(key, biggest difference), ...]}; keys that are new are listed as 'new'"""
    import rt_bake as B
    j = B._J; d = j['data']; res = {}
    for t in times:
        f = int(round(t * B.FPS)); i = f - j['f0']; bad = []
        for k, v in _frame_vals(B, j, f).items():
            if k in SKIP_KEYS: continue
            if k not in d: bad.append((k, 'new')); continue
            df = max(abs(float(x) - c[i]) for x, c in zip(v, d[k]))
            if k.startswith('T|') and df > 1.0:                       # an angle may be the same one, a turn apart
                df = max(min(abs(float(x) - c[i]), abs(abs(float(x) - c[i]) - 360.0)) for x, c in zip(v, d[k]))
            if df > tol: bad.append((k, round(df, 4)))
        res[t] = bad
    return res


def impact_record(f0=IMPACT_F0, f1=IMPACT_F1):
    """frames f0..f1 are read from the timeline again and written over the recorded ones (call in pieces: ~0.15 s a frame)"""
    import rt_bake as B
    from array import array
    j = B._J; d = j['data']; n = j['f1'] - j['f0'] + 1; new = []
    for f in range(f0, f1 + 1):
        i = f - j['f0']; vals = _frame_vals(B, j, f)
        # where a hidden actor or an unlit lamp lies is whatever the timeline did last (it is moved only while shown):
        # such a place differs from session to session and nothing shows it - the recorded one stays
        idle = set()
        for lb, a in j['tr']:
            lc = a.get_components_by_class(unreal.LightComponent)
            if B._hidden(a) or (lc and all((not c.is_visible()) or c.intensity <= 0.0 for c in lc)): idle.add('T|' + lb)
        for k, v in vals.items():
            if k in SKIP_KEYS or k in idle or f / float(B.FPS) < KEEP_BEFORE.get(k, 0.0): continue
            if k not in d:
                d[k] = [array('d', [float(x)] * n) for x in v]; new.append(k)      # a new channel: at rest everywhere else
            for x, c in zip(v, d[k]): c[i] = float(x)
    return {'frames': f1 - f0 + 1, 'new channels': new}


def impact_finish(rewrite=True):
    """the collection of the effects by time for ALL frames (the new parameters exist outside the recorded part too),
    the frames on disk, the sequence written again"""
    import rt_bake as B
    from array import array
    j = B._J; d = j['data']; n = j['f1'] - j['f0'] + 1
    vals = [fx((j['f0'] + i) / float(B.FPS)) for i in range(n)]
    for name in vals[0].keys():
        d['S|MPC_Fx2|%s' % name] = [array('d', [v[name] for v in vals])]
    size = B.save_data()
    return {'collection': sorted(vals[0].keys()), 'saved bytes': size, 'rewrite': B.rewrite() if rewrite else None}
