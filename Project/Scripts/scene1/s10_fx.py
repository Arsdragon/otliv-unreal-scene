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
PLASMA = [(51.5, 0.0), (54.0, 0.35), (57.5, 1.0), (63.5, 1.0), (66.0, 0.45), (68.5, 0.0)]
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
    if EAL.does_asset_exist(MPC2): return EAL.load_asset(MPC2)
    return mu.mpc_asset(MPC2, scalars=[('Plasma', 0.0), ('Steam', 0.0), ('SteamAge', 0.0), ('FxTime', 0.0)], vectors=[])


def build_plasma():
    c2 = collection()
    m = new_mat('M_PlasmaGlass', shading=unreal.MaterialShadingModel.MSM_UNLIT, blend=unreal.BlendMode.BLEND_ADDITIVE, two_sided=True)
    g = G(m)
    wp = g.wpos()
    lp = g.node(unreal.MaterialExpressionTransformPosition, transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    g.link(wp, '', lp, '')
    nrm = g.node(unreal.MaterialExpressionVertexNormalWS); cam = g.node(unreal.MaterialExpressionCameraVectorWS)
    am = g.mpc(c2, 'Plasma'); tm = g.mpc(c2, 'FxTime'); br = g.scalar('Brightness', 6.0)
    code = NOISE3 + r'''
float3 p = P * 0.01;                         // metres in the space of the ship; +Y is the nose, Z is up
float s = p.y;
float2 c = float2(p.x, p.z - 2.55);           // across the axis of the ship, from the line through the nose
float r = length(c); float th = atan2(c.y, c.x);
float rho = r - s*0.55;                       // grows along the flow: outward from the nose and back over the canopy
// the flow wavers: the lines are not straight rays
float w1 = u.n3(float3(th*1.2, rho*0.7 - T*1.0, 3.0)) - 0.5;
float w2 = u.n3(float3(th*3.1, rho*1.6 - T*2.2, 8.0)) - 0.5;
float tw = th + w1*0.9 + w2*0.35;
// the glowing gas: soft tongues sliding along the flow; between them the sky shows through
float body = u.n3(float3(tw*2.2, rho*1.0 - T*2.6, 1.0))*0.55 + u.n3(float3(tw*5.0, rho*2.1 - T*4.4, 7.0))*0.30 + u.n3(float3(tw*11.0, rho*4.0 - T*7.0, 2.0))*0.15;
float tongues = smoothstep(0.30, 0.70, body);
// a light streaming texture: thin across the flow, long along it
float streak = smoothstep(0.25, 0.85, u.n3(float3(tw*26.0, rho*0.8 - T*7.0, 5.0)));
float hub = smoothstep(0.25, 0.9, r);        // no converging lines at the nose itself: there is only the glow of the shock
float glow = exp(-r*r*1.6) * 0.55;
float fres = pow(1.0 - saturate(abs(dot(normalize(N), normalize(V)))), 1.5);
float front = smoothstep(3.6, 6.4, s);       // thicker toward the nose
float low = smoothstep(3.9, 2.9, p.z);       // and along the lower edge of the canopy
float flick = (0.70 + 0.30*u.n3(float3(T*11.0, 1.7, 4.2))) * (0.90 + 0.10*sin(T*37.0));
float k = ((0.04 + 0.80*tongues*tongues) * (0.65 + 0.35*streak) * hub + glow) * (0.35 + 0.5*front + 0.5*low + 0.7*fres) * flick * Am;
// the camera adapts to the light, so the fire must be told by its colour: deep orange where thin, yellow where dense
float3 col = lerp(float3(1.0, 0.11, 0.015), float3(1.0, 0.40, 0.08), saturate(k*1.1)) + float3(0.6, 0.48, 0.32) * saturate(k - 0.70);
return col * k * Br;
'''
    o = g.custom(code, [('P', lp), ('N', nrm), ('V', cam), ('T', tm), ('Am', am), ('Br', br)], 'f3')
    g.out(o, MP.MP_EMISSIVE_COLOR); g.done()
    a = s1u.find('ck_glass'); a.static_mesh_component.set_overlay_material(m)
    return m


STEAM = [(100.2, 0.0), (100.9, 1.0), (116.0, 1.0), (128.0, 0.0)]
T_TOUCH = 100.4
BOX_C, BOX_E = (0.0, 0.0, 6.0), (34.0, 34.0, 7.0)          # metres: the box the steam lives in (the mesh and the shader)


def build_steam():
    """the cloud thrown up by the engines at touchdown: noise marched along the ray inside a box around the ship"""
    c2 = collection()
    m = new_mat('M_SteamVol', shading=unreal.MaterialShadingModel.MSM_UNLIT, blend=unreal.BlendMode.BLEND_ALPHA_COMPOSITE, two_sided=True)
    g = G(m)
    cam = g.node(unreal.MaterialExpressionCameraPositionWS); v = g.node(unreal.MaterialExpressionCameraVectorWS)
    dep = g.node(unreal.MaterialExpressionSceneDepth); side = g.node(unreal.MaterialExpressionTwoSidedSign)
    scr = g.node(unreal.MaterialExpressionScreenPosition)
    am = g.mpc(c2, 'Steam'); age = g.mpc(c2, 'SteamAge')
    col = g.vec('Color', (0.86, 0.89, 0.93)); br = g.scalar('Brightness', 1.0)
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
const int N = 22; float ds = (t1 - t0) / N;
float jit = frac(sin(dot(UV, float2(12.9898, 78.233)) + Age * 3.7) * 43758.5453);
float3 L = normalize(float3(-0.9848, 0.0, 0.1736));
float a = Age;
float R = 4.0 + 9.0*(1.0 - exp(-a/3.5)) + 0.5*a;      // the ring of the blast runs outward over the water
float sr = 3.0 + 0.45*a; float H = 3.0 + 0.9*a;        // ...gets wider and taller
float thr = 0.05 + 0.030*a;                             // ...and is eaten away as it ages
float amp = Am * 2.2 / pow(1.0 + a/3.0, 1.2);
float3 drift = float3(-0.25*a, 0.0, 0.0);
float Tr = 1.0; float lum = 0.0;
for (int i = 0; i < N; i++) {
  float3 p = ro + rd * (t0 + (i + jit) * ds);
  float r = length(p.xy - drift.xy); float z = p.z;
  float ring = exp(-pow((r - R)/sr, 2.0)) + 0.8*exp(-r*r/20.0)*saturate(1.0 - a/4.0);
  float hgt = saturate(1.0 - z/H) * smoothstep(-0.3, 0.6, z);
  float3 e = (p - float3(1.0, 0.0, 2.6)) / float3(7.6, 2.6, 2.0);
  float keep = smoothstep(0.9, 1.25, length(e));                       // none of it inside the ship
  float3 q = p*0.24 + float3(a*0.05, 0.0, -a*0.30);
  float d = saturate(ring*hgt*(0.35 + 1.5*u.fbm3(q)) - thr) * keep * amp;
  if (d > 0.001) {
    float d2 = saturate(ring*hgt*(0.35 + 1.5*u.n3(q + L*0.38)) - thr) * amp;
    float lit = 0.52 + 0.48*exp(-2.4*d2);                              // the side away from the sun is greyer
    float al = 1.0 - exp(-d * ds * 0.9);
    lum += Tr * al * lit; Tr *= 1.0 - al;
    if (Tr < 0.02) break;
  }
}
Alpha = 1.0 - Tr;
return Col * (lum * Br);
'''
    code = code.replace('BCX', '%.1f' % BOX_C[0]).replace('BCY', '%.1f' % BOX_C[1]).replace('BCZ', '%.1f' % BOX_C[2])
    code = code.replace('BEX', '%.1f' % BOX_E[0]).replace('BEY', '%.1f' % BOX_E[1]).replace('BEZ', '%.1f' % BOX_E[2])
    o = g.custom(code, [('Cam', cam), ('V', v), ('Depth', dep), ('Side', side), ('UV', scr, 'ViewportUV'), ('Am', am), ('Age', age), ('Col', col), ('Br', br)],
                 'f3', outs=[('Alpha', 'f1')])
    g.out(o, MP.MP_EMISSIVE_COLOR); g.out(o, MP.MP_OPACITY, 'Alpha'); g.done()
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


def fx(t):
    """values of the new effects at story time t"""
    return {'Plasma': round(ease(PLASMA, t)[0], 4), 'FxTime': round(t, 4), 'Steam': round(ease(STEAM, t)[0], 4), 'SteamAge': round(max(0.0, t - T_TOUCH), 3)}


def apply(t):
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); c2 = EAL.load_asset(MPC2)
    for k, v in fx(t).items(): unreal.MaterialLibrary.set_scalar_parameter_value(w, c2, k, float(v))
    # the old flat plasma over the screen is switched off (a post-process material is all-or-nothing: any weight above
    # zero showed it in full, so in the game it used to pop in at 0:52 and out at 1:08)
    T.A('PPV_Plasma').set_editor_property('blend_weight', 0.0)
    T.A('PPV_Spray').set_editor_property('blend_weight', 0.0)          # the flat white veil at touchdown gives way to the steam volume
    # the fire lights the cockpit: a warm flickering light in front of the panel
    am = ease(PLASMA, t)[0]; lc = T.A('PlasmaGlow').point_light_component
    gi = round(40.0 * am * (0.70 + 0.30 * n1(t * 11.0, 41)) * (0.92 + 0.08 * math.sin(t * 37.0)), 2)
    lc.set_intensity(gi); lc.set_visibility(gi > 0.0)
    lc.set_light_color(unreal.LinearColor(1.0, 0.42, 0.14))


_prev = [None]
def install():
    if _prev[0] is None: _prev[0] = T.apply_time
    base = _prev[0]
    def both(t):
        base(t); apply(t)
    T.apply_time = both
    return 'hooked'
