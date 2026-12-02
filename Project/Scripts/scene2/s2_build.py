# Scene 2 "Priliv": builds the level /Game/Scene2/L_Priliv (run inside the Unreal Editor, step by step):
#   import sys; sys.path.insert(0, r'C:\UnrealScenes\Project\Scripts\scene2'); import s2_build as B
#   B.level(); B.textures(); B.meshes(); B.collection(); B.mat_earth(); B.mat_atmo(); B.mat_moon(); B.mat_sky(); B.actors()
# Two layers. Near (station, suit): real size, cm. Celestial (Earth, Moon, fragments, Sun, stars): 1 km = 1 m (100 uu),
# all children of the actor "Celestial", which the game keeps at the camera (no parallax, honest angles).
# The planets are unlit: their light is computed in the materials from MPC_Priliv (the Sun's direction and colour).
import math, os, sys
import unreal
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scene1'))
import mu, s1u
from s1u import EAS, LES, find, spawn

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
D = '/Game/Scene2'
KM = 100.0                       # uu per km in the celestial layer
R_EARTH, R_MOON = 6371.0, 1737.4
EARTH_POS = (12370.0, 0.0, 0.0)  # km, from the viewer
ST = unreal.MaterialSamplerType


# ---------------------------------------------------------------- level, textures, meshes

def level():
    if not EAL.does_asset_exist(D + '/L_Priliv'):
        LES.new_level(D + '/L_Priliv')
    else:
        LES.load_level(D + '/L_Priliv')
    print('level', s1u.world().get_name())


TEX = [  # name, file, sRGB, compression
    ('T_EarthDay', 'Downloads/nasa_prepared/T_EarthDay.jpg', True, unreal.TextureCompressionSettings.TC_DEFAULT),
    ('T_EarthMasks', 'Downloads/nasa_prepared/T_EarthMasks.png', False, unreal.TextureCompressionSettings.TC_MASKS),
    ('T_EarthClouds', 'Downloads/nasa_prepared/T_EarthClouds.jpg', False, unreal.TextureCompressionSettings.TC_GRAYSCALE),
    ('T_MilkyWay', 'Downloads/nasa_prepared/T_MilkyWay.jpg', True, unreal.TextureCompressionSettings.TC_DEFAULT),
    ('T_MoonColor', 'Downloads/nasa_prepared/T_MoonColor.jpg', True, unreal.TextureCompressionSettings.TC_DEFAULT),
    ('T_MoonNormal', 'Downloads/nasa_prepared/T_MoonNormal.png', False, unreal.TextureCompressionSettings.TC_NORMALMAP),
    ('T_MoonHeight', 'Downloads/nasa_prepared/T_MoonHeight.png', False, unreal.TextureCompressionSettings.TC_GRAYSCALE),
    ('T_Noise', 'Project/Saved/scene2_gen/T_Noise.png', False, unreal.TextureCompressionSettings.TC_MASKS),
    ('T_CrackMoon', 'Project/Saved/scene2_gen/T_CrackMoon.png', False, unreal.TextureCompressionSettings.TC_MASKS),
    ('T_CrackEarth', 'Project/Saved/scene2_gen/T_CrackEarth.png', False, unreal.TextureCompressionSettings.TC_MASKS),
]


def textures(only=None):
    for name, f, srgb, comp in TEX:
        if only and name not in only: continue
        t = unreal.AssetImportTask()
        t.filename = os.path.join(ROOT, f); t.destination_path = D + '/Tex'; t.destination_name = name
        t.automated = True; t.replace_existing = True; t.save = False
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        tex = EAL.load_asset(D + '/Tex/' + name)
        tex.set_editor_property('srgb', srgb)
        tex.set_editor_property('compression_settings', comp)
        tex.set_editor_property('never_stream', True)
        if name == 'T_MoonNormal': tex.set_editor_property('flip_green_channel', False)
        EAL.save_loaded_asset(tex)
        print(name, tex.blueprint_get_size_x(), tex.blueprint_get_size_y())


def _sphere_buffers(nu, nv, disp=None):
    """lat-long sphere, radius 1 m. x = cos(lat)cos(lon), y = -cos(lat)sin(lon), z = sin(lat): seen from outside with the
    north up, the east is to the right. u = lon/2pi + 0.5, v = 0.5 - lat/pi (north at the top of the map).
    disp(x, y, z) -> radius, or (radius, cut): cut = 1 on a fresh fracture (goes to the red vertex colour)."""
    V, N, UV, T, C = [], [], [], [], []
    for j in range(nv + 1):
        lat = (0.5 - j / nv) * math.pi
        for i in range(nu + 1):
            lon = (i / nu - 0.5) * 2 * math.pi
            x, y, z = math.cos(lat) * math.cos(lon), -math.cos(lat) * math.sin(lon), math.sin(lat)
            r = disp(x, y, z) if disp else 1.0
            ct = 0.0
            if isinstance(r, tuple): r, ct = r
            r *= 100.0
            V.append(unreal.Vector(x * r, y * r, z * r)); N.append(unreal.Vector(x, y, z))
            UV.append(unreal.Vector2D(i / nu, j / nv)); C.append(unreal.LinearColor(ct, 0.0, 0.0, 1.0))
    for j in range(nv):
        for i in range(nu):
            a, b = j * (nu + 1) + i, j * (nu + 1) + i + 1
            c, d = a + nu + 1, b + nu + 1
            if j > 0: T.append(unreal.IntVector(a, b, c))
            if j < nv - 1: T.append(unreal.IntVector(b, d, c))
    return V, N, UV, T, C


def _lathe_buffers(nu, nv, prof):
    """a body of revolution around +Z, 1 m tall, base at the origin; prof(v) = radius in metres; v = 0 at the base"""
    V, N, UV, T, C = [], [], [], [], []
    for j in range(nv + 1):
        v = 1.0 - j / nv
        r = prof(v) * 100.0
        for i in range(nu + 1):
            a = i / nu * 2 * math.pi
            V.append(unreal.Vector(r * math.cos(a), -r * math.sin(a), v * 100.0)); N.append(unreal.Vector(math.cos(a), -math.sin(a), 0.0))
            UV.append(unreal.Vector2D(i / nu, v)); C.append(unreal.LinearColor(0.0, 0.0, 0.0, 1.0))
    for j in range(nv):
        for i in range(nu):
            a, b = j * (nu + 1) + i, j * (nu + 1) + i + 1
            c, d = a + nu + 1, b + nu + 1
            T.append(unreal.IntVector(a, b, c)); T.append(unreal.IntVector(b, d, c))
    return V, N, UV, T, C


def _mesh(asset, V, N, UV, T, C=None, own_normals=True, flip=False):
    if flip: T = [unreal.IntVector(t.x, t.z, t.y) for t in T]
    buf = unreal.GeometryScriptSimpleMeshBuffers()
    buf.vertices = V; buf.uv0 = UV; buf.triangles = T
    if C: buf.vertex_colors = C
    if own_normals: buf.normals = N
    mesh = unreal.DynamicMesh()
    unreal.GeometryScript_MeshEdits.append_buffers_to_mesh(mesh, buf, 0)
    if not own_normals:
        unreal.GeometryScript_Normals.recompute_normals(mesh, unreal.GeometryScriptCalculateNormalsOptions())
    unreal.GeometryScript_Normals.compute_tangents(mesh, unreal.GeometryScriptTangentsOptions())
    if EAL.does_asset_exist(asset):
        sm = EAL.load_asset(asset)
        unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh, sm, unreal.GeometryScriptCopyMeshToAssetOptions(), unreal.GeometryScriptMeshWriteLOD())
    else:
        o = unreal.GeometryScriptCreateNewStaticMeshAssetOptions()
        o.enable_collision = False; o.enable_nanite = False
        sm, out = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh, asset, o)
    EAL.save_loaded_asset(sm)
    print(asset, len(V), 'verts', len(T), 'tris')
    return sm


def _broken(seed, ncuts):
    """a piece of the Moon: part of the old round surface, the rest cut off by flat fractures (rough, marked as fresh)"""
    import random
    rnd = random.Random(seed)
    cuts = []
    for k in range(ncuts):
        v = [rnd.gauss(0, 1) for _ in range(3)]
        ln = math.sqrt(sum(c * c for c in v))
        cuts.append(([c / ln for c in v], rnd.uniform(0.28, 0.62)))
    W = [([rnd.gauss(0, 1) * f for _ in range(3)], rnd.uniform(0, 6.28), a) for f, a in ((3.0, 1.0), (5.5, 0.6), (9.0, 0.35), (15.0, 0.2))]
    def f(x, y, z):
        r, ct = 1.0, 0.0
        for n, c in cuts:
            d = x * n[0] + y * n[1] + z * n[2]
            if d > c and c / d < r: r, ct = c / d, 1.0
        if ct > 0.0:
            r *= 1.0 + 0.045 * sum(a * math.sin(k[0] * x + k[1] * y + k[2] * z + ph) for k, ph, a in W)
        return (r, ct)
    return f


def _plume(v):
    """a fountain: a narrow foot, then it opens wide; the top is not closed - it fades out in the material"""
    return 0.05 + 0.10 * v + 0.42 * v ** 2.2


def _plume_buffers(nu=48, nv=40, shells=(0.30, 0.52, 0.76, 1.0)):
    """the shells from the inner to the outer (drawn in this order); vertex colour R = 0 for the inner .. 1 for the outer"""
    V, N, UV, T, C = [], [], [], [], []
    for k, sc in enumerate(shells):
        v, n, uv, t, c = _lathe_buffers(nu, nv, lambda x, sc=sc: _plume(x) * sc * (0.75 + 0.25 * sc + 0.25 * (1.0 - sc) * x))
        o = len(V); layer = k / (len(shells) - 1.0)
        V += v; N += n; UV += [unreal.Vector2D(q.x + 0.23 * k, q.y) for q in uv]
        T += [unreal.IntVector(q.x + o, q.y + o, q.z + o) for q in t]
        C += [unreal.LinearColor(layer, 0.0, 0.0, 1.0)] * len(v)
    return V, N, UV, T, C


def _lumps(seed, amp):
    import random
    rnd = random.Random(seed)
    W = [([rnd.gauss(0, 1) * f for _ in range(3)], rnd.uniform(0, 6.28), a) for f, a in ((1.3, 1.0), (1.9, 0.8), (2.7, 0.55), (4.5, 0.3), (7.0, 0.18), (11.0, 0.1))]
    sq = (rnd.uniform(0.7, 1.0), rnd.uniform(0.75, 1.0), rnd.uniform(0.55, 0.9))
    def f(x, y, z):
        s = sum(a * math.sin(k[0] * x + k[1] * y + k[2] * z + p) for k, p, a in W)
        return max(0.35, 1.0 + amp * s) * math.sqrt((x * sq[0]) ** 2 + (y * sq[1]) ** 2 + (z * sq[2]) ** 2)
    return f


def meshes(flip=True):      # the buffers come out wound inside out for Unreal: flipped, so one-sided materials show the outside
    _mesh(D + '/Mesh/SM_Planet', *_sphere_buffers(320, 160), flip=flip)
    _mesh(D + '/Mesh/SM_Ball', *_sphere_buffers(48, 24), flip=flip)
    for i in range(3):       # placeholders for the fragments of the Moon until the models chat delivers moon_frag_*
        _mesh(D + '/Mesh/SM_Lump%d' % i, *_sphere_buffers(40, 20, _lumps(40 + i, 0.16)), own_normals=False, flip=flip)
    for i, nc in enumerate((2, 3, 4)):
        _mesh(D + '/Mesh/SM_Body%d' % i, *_sphere_buffers(200, 100, _broken(70 + i, nc)), own_normals=False, flip=flip)
    _mesh(D + '/Mesh/SM_Plume', *_plume_buffers(), own_normals=False, flip=flip)


# ---------------------------------------------------------------- parameters

SCAL = [('Stars', 1.0), ('CityLights', 0.35), ('CrackWidth', 0.0), ('CrackGlow', 0.0), ('Dust', 0.0), ('GlobalDust', 0.0),
        ('Eclipse', 1.0), ('StoryTime', 0.0), ('Tide', 0.0), ('Corona', 1.0), ('RimGlow', 0.0), ('SwarmT', -1000.0)]
VECT = [('SunDir', (-0.6556, -0.6556, 0.3746, 0)), ('SunColor', (1.0, 0.97, 0.92, 1.6)),
        ('EarthRel', (12370.0, 0.0, 0.0, R_EARTH)), ('MoonRel', (-14000.0, -7000.0, 2500.0, R_MOON)),
        ('EarthShine', (0.10, 0.16, 0.30, 0.05)),
        ('ImpactDir', (-1.0, 0.0, 0.0, -1.0)),          # xyz: the point of the main impact in the Earth's own axes; w: age, s
        ('ImpactA', (0.0, 0.0, 0.0, 0.0))]             # front radius (rad), flash, scorch, glow of the crust
VECT += [('Imp%d' % i, (1.0, 0.0, 0.0, -1.0)) for i in range(8)]   # small impacts: xyz point (Earth's axes), w age, s
VECT += [('Met%d' % i, (1.0, 0.0, 0.0, -100.0)) for i in range(8)]  # fire trails of the fragments: xyz the end point, w age (from -3)


def collection():
    """MPC_Priliv. Created once; later only missing parameters are ADDED (re-creating changes ids and breaks the materials)."""
    path = D + '/MPC_Priliv'
    if EAL.does_asset_exist(path):
        c = EAL.load_asset(path)
    else:
        c = unreal.AssetToolsHelpers.get_asset_tools().create_asset('MPC_Priliv', D, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    sp, vp = list(c.get_editor_property('scalar_parameters')), list(c.get_editor_property('vector_parameters'))
    have = {str(p.get_editor_property('parameter_name')) for p in sp + vp}
    for k, v in SCAL:
        if k not in have:
            x = unreal.CollectionScalarParameter(); x.set_editor_property('parameter_name', k); x.set_editor_property('default_value', v); sp.append(x)
    for k, v in VECT:
        if k not in have:
            x = unreal.CollectionVectorParameter(); x.set_editor_property('parameter_name', k); x.set_editor_property('default_value', unreal.LinearColor(*v)); vp.append(x)
    c.set_editor_property('scalar_parameters', sp); c.set_editor_property('vector_parameters', vp)
    EAL.save_loaded_asset(c)
    print('MPC', len(sp), len(vp))
    return c


def mpc():
    return unreal.load_asset(D + '/MPC_Priliv.MPC_Priliv')


def setp(**kw):
    """set parameters of the collection in the editor world: scalars as numbers, vectors as tuples"""
    w, c = s1u.world(), mpc()
    for k, v in kw.items():
        if isinstance(v, (int, float)):
            unreal.MaterialLibrary.set_scalar_parameter_value(w, c, k, float(v))
        else:
            v = list(v) + [0.0] * (4 - len(v))
            unreal.MaterialLibrary.set_vector_parameter_value(w, c, k, unreal.LinearColor(*v))


# ---------------------------------------------------------------- materials

def _texobj(g, name, sampler):
    n = g.node(unreal.MaterialExpressionTextureObject)
    n.set_editor_property('texture', EAL.load_asset(D + '/Tex/' + name))
    n.set_editor_property('sampler_type', sampler)
    return n


def _to_local(g, src, pin=''):
    n = g.node(unreal.MaterialExpressionTransform)
    n.set_editor_property('transform_source_type', unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    n.set_editor_property('transform_type', unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    g.link(src, pin, n, '')
    return n


def _xyz(g, n):
    return g.custom('return X.xyz;', [('X', n)])


EARTH = r'''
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
float edge = iang + (n1 - 0.5) * 0.05 + (n2 - 0.5) * 0.015;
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
float4 imps[8] = { I0, I1, I2, I3, I4, I5, I6, I7 };
for (int i = 0; i < 8; i++)
{
    float age = imps[i].w;
    if (age < -4.0) continue;
    // the fire trail: a thin glowing line coming in from the Moon's side, its head reaches the point at age 0; a smoky tail stays
    float3 Ni = normalize(imps[i].xyz);
    float3 tg = normalize(normalize(Ml.xyz) - Ni * dot(normalize(Ml.xyz), Ni) + 1e-5);
    float ts = atan2(dot(N, tg), dot(N, Ni)); float tw = dot(N, normalize(cross(Ni, tg)));
    float sh = max(-age, 0.0) * 0.015;
    if (dot(N, Ni) > 0.9)
    {
        float along = ts - sh;
        float trl = exp(-pow(tw / 0.0016, 2.0)) * step(-0.002, along) * (1.0 - smoothstep(0.03, 0.06, along));
        addE += float3(1.0, 0.62, 0.30) * 2.4 * trl * exp(-max(along, 0.0) / 0.010) * step(age, 0.05);
        trail = max(trail, exp(-pow(tw / (0.003 + 0.4 * max(along, 0.0) * 0.05), 2.0)) * smoothstep(0.004, 0.012, along) * (1.0 - smoothstep(0.05, 0.09, along))
                           * exp(-max(age, 0.0) / 9.0) * saturate(age + 4.0) * 0.55);
    }
    if (age < 0.0) continue;
    float a = acos(clamp(dot(N, Ni), -1.0, 1.0)) + (n2 - 0.5) * 0.003;
    float sz = 0.6 + 0.8 * frac(i * 0.618 + 0.3);
    float rr = sz * (0.006 + 0.050 * (1.0 - exp(-age / 9.0)));      // the ring in the clouds runs out...
    float rw = 0.0018 + rr * 0.12;                                    // ...gets wider...
    float ringI = 0.9 * exp(-age / 6.0);                              // ...and dies in some fifteen seconds
    float rd = 0.016 * sz * (1.0 - exp(-age / 20.0));                 // the brown dome of ejecta grows slowly
    clear = max(clear, (1.0 - smoothstep(rr * 0.80, rr, a)) * 0.85 * (0.3 + 0.7 * exp(-age / 30.0)));
    addE += float3(1.0, 0.97, 0.9) * exp(-pow((a - rr) / rw, 2.0)) * ringI;
    dome = max(dome, (1.0 - smoothstep(rd * 0.45, rd, a)) * 0.9 * saturate(age / 3.0));
    addE += float3(1.0, 0.95, 0.85) * 40.0 * exp(-age * 5.0) * exp(-pow(a / (0.004 * sz), 2.0));          // the flash
    // the spot: bright orange at first, then it smoulders for a long time (it shows more in the dark behind the main front)
    addE += float3(1.0, 0.24, 0.04) * (1.4 * exp(-age / 12.0) + 0.30 + 0.30 * inside) * (0.6 + 0.8 * n2) * exp(-pow(a / (0.0055 * sz), 2.0));
}

// ---- fire trails of the fragments coming in (5:20-6:50): thin bright strokes, a short flash at the end
float4 mets[8] = { J0, J1, J2, J3, J4, J5, J6, J7 };
for (int j = 0; j < 8; j++)
{
    float ma = mets[j].w;
    if (ma < -3.0) continue;
    float3 Mi = normalize(mets[j].xyz);
    if (dot(N, Mi) < 0.95) continue;
    float3 mt = normalize(normalize(Ml.xyz) - Mi * dot(normalize(Ml.xyz), Mi) + 1e-5);
    float ms_ = atan2(dot(N, mt), dot(N, Mi)) - max(-ma, 0.0) * 0.022;
    float mw = dot(N, normalize(cross(Mi, mt)));
    float st = exp(-pow(mw / 0.0035, 2.0)) * step(-0.003, ms_) * (1.0 - smoothstep(0.03, 0.075, ms_)) * step(ma, 0.0);
    addE += float3(1.0, 0.60, 0.28) * 4.5 * st * exp(-max(ms_, 0.0) / 0.022);
    float fl = acos(clamp(dot(N, Mi), -1.0, 1.0));
    addE += float3(1.0, 0.85, 0.60) * 9.0 * exp(-max(ma, 0.0) * 6.0) * step(0.0, ma) * exp(-pow(fl / 0.007, 2.0));
}

// ---- clouds and their shadow
float3 Lt = L - N * mu;
float2 duv = float2(dot(Lt, E) / cl / 6.2832, -dot(Lt, Nn) / 3.1416) * (0.0035 / max(mu, 0.15));
// the tides (3:40-4:30): two cloud spirals turn at the edges of the bulge under the Moon
float2 cuv = UV;
float3 Md = normalize(Ml.xyz);
float tideN = Tide * pow(abs(dot(N, Md)), 3.0);                    // the bulge under the Moon and on the far side
if (Tide > 0.001)
{
    float3 Ns = N;
    float3 side = normalize(cross(Md, float3(0.0, 0.0, 1.0)) + 1e-5);
    for (int k = 0; k < 3; k++)
    {
        float sg = k == 1 ? -1.0 : 1.0;
        float3 Cc = normalize(Md + (k == 2 ? float3(0.0, 0.0, -0.55) : sg * 0.45 * side + float3(0.0, 0.0, 0.25 * sg)));
        float rot = sg * Tide * 4.5 * exp(-acos(clamp(dot(Ns, Cc), -1.0, 1.0)) / 0.20);
        Ns = Ns * cos(rot) + cross(Cc, Ns) * sin(rot) + Cc * dot(Cc, Ns) * (1.0 - cos(rot));
    }
    cuv = float2(atan2(-Ns.y, Ns.x) / 6.2832 + 0.5, 0.5 - asin(clamp(Ns.z, -1.0, 1.0)) / 3.1416);
}
float2 gx = ddx(UV), gy = ddy(UV);                                      // the mips of the plain map also for the turned one
float c0 = Texture2DSampleGrad(Cloud, CloudSampler, cuv, gx, gy).r;
float cs = Texture2DSampleGrad(Cloud, CloudSampler, cuv + duv, gx, gy).r;
c0 = smoothstep(0.05, 0.62, c0); cs = smoothstep(0.05, 0.62, cs);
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
float ms = tm > 0.0 ? lerp(0.08, 1.0, smoothstep(Ml.w - tm * 0.03, Ml.w + tm * 0.03, dm)) : 1.0;      // softer than the real one, the air fills it a little

float3 ext = exp(-float3(0.04, 0.10, 0.24) * (1.0 / max(mu, 0.03) - 1.0) * 0.30);
float3 sun = SunCol.rgb * SunCol.a * ext * saturate(mu) * ms;
float3 col = alb * sun * (1.0 - 0.55 * cs * (1.0 - c));
float3 H = normalize(L + V); float nh = saturate(dot(N, H));
col += sun * water * (1.0 - c) * (1.0 - burn) * ((pow(nh, 1600.0) * 3.2 + pow(nh, 140.0) * 0.16) * (1.0 + 4.0 * tideN) + tideN * pow(nh, 30.0) * 0.30);   // the bulge catches the glint
float3 cloudc = lerp(float3(0.82, 0.84, 0.86), float3(0.30, 0.20, 0.15), GlobalDust * 0.7);
float tone = saturate(0.25 + 0.8 * vort * (0.6 + 0.8 * rB) - 0.9 * soot);                                     // the old clouds stay lighter, the soot is dark
float3 smokec = lerp(float3(0.035, 0.032, 0.030), float3(0.26, 0.24, 0.22), tone) * lerp(1.0, 0.6, burn) * (0.70 + 0.6 * rB);   // brown smoke, darker deeper in
cloudc = lerp(cloudc, smokec, torn);
col = lerp(col, cloudc * sun * (0.75 + 0.25 * c), c);
col += float3(0.50, 0.10, 0.02) * 0.15 * exp(-iang / 0.12) * c * torn * ImpactA.z;                 // the smoke near the impact is lit from below
col = lerp(col, float3(0.17, 0.105, 0.065) * (0.7 + 0.6 * n2) * (sun + 0.02), dome);               // the domes of the small impacts stand above the clouds
col = lerp(col, float3(0.20, 0.15, 0.12) * (sun + 0.02), trail);                                      // the smoky tails of the fire trails

// ---- air over the surface
float nv = saturate(dot(N, V));
float path = 1.0 / (nv + 0.12);
float hz = saturate(0.045 * path);
float3 air = lerp(float3(0.20, 0.38, 0.80), float3(0.40, 0.30, 0.22), GlobalDust);
col = col * (1.0 - hz * 0.6) + air * hz * SunCol.a * 0.55 * saturate(mu + 0.12) * ms;
col = lerp(col, col * float3(0.86, 0.76, 0.66) + float3(0.006, 0.004, 0.003), GlobalDust);      // dust in the air: browner and dimmer, not a red wash

// ---- night side: city lights
float night = 1.0 - smoothstep(-0.10, 0.06, mu) + (1.0 - ms) * 0.8;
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
        float ring = exp(-pow((ca - 0.32 - 0.03 * (cur - 0.5)) / 0.035, 2.0)) * (0.35 + 0.9 * cur);
        col += float3(0.16, 0.62, 0.34) * 0.40 * Tide * ring * saturate(night + 0.15);
        // and along the night limb at high latitudes, where it is seen from the side
        col += float3(0.16, 0.62, 0.34) * 0.30 * Tide * pow(1.0 - nv, 2.5) * saturate(night) * smoothstep(0.30, 0.65, abs(N.z)) * (0.4 + 0.8 * cur);
    }
}
col += float3(1.0, 0.70, 0.40) * pow(mk.r, 2.0) * CityLights * saturate(night) * (1.0 - 0.85 * c) * (1.0 - torn) * (1.0 - GlobalDust * 0.6);

// ---- after the main impact: the front, the glowing crust, the molten centre
float3 ck = Texture2DSample(Crack, CrackSampler, UV).rgb;
float cw = 0.03 + 0.07 * saturate(1.0 - iang / max(rf, 0.01));
float lines = (1.0 - smoothstep(0.0, cw, ck.r)) + 0.20 * (1.0 - smoothstep(0.0, 0.35, ck.g)) * (1.0 - smoothstep(0.3, 0.9, iang / max(rf, 0.01)));
float behind = ion * (1.0 - smoothstep(rf * 0.78, rf * 0.92, edge)) * exp(-iang / 0.6);
col += float3(0.60, 0.075, 0.012) * 0.45 * ImpactA.w * behind * pow(saturate(lines), 1.6) * (0.45 + 1.1 * n1);
// inside the circle: yellow-white at the impact, orange further out, dull dark red towards the front
float tI = saturate(iang / max(rf, 0.01));
float inner = ion * (1.0 - smoothstep(rf - 0.13, rf - 0.080, edge));
float cooled = 1.0 / (1.0 + max(ImpactDir.w, 0.0) / 50.0);
float3 hot = float3(1.0, 0.85, 0.55) * 2.2 * exp(-pow(iang / 0.07, 2.0)) * (0.35 + 0.65 * cooled)
           + float3(0.80, 0.20, 0.04) * 0.38 * exp(-pow(iang / 0.12, 2.0)) * (0.30 + 0.70 * cooled)
           + float3(0.36, 0.060, 0.014) * 0.03 * (1.0 - smoothstep(0.55, 0.95, tI));
col += inner * ImpactA.z * hot * (0.55 + 0.9 * n1) * (1.0 - 0.6 * c);
col += inner * ImpactA.z * float3(1.0, 0.45, 0.12) * 0.9 * pow(ray2, 2.5) * exp(-iang / 0.09) * (0.3 + 0.7 * cooled);      // hot rays out of the crater
col += burn * (1.0 - water) * (1.0 - c) * pow(saturate(rA * 1.8 - 1.25), 2.0) * saturate(n2 * 2.0 - 0.8) * float3(1.0, 0.30, 0.05) * 1.5;   // sparse, along the streaks             // the land smoulders
// right behind the front: a bright band - what was thrown up falls back and burns in the air
// uneven along the front (wider and narrower, brighter and dimmer), sparks from the surface noise: no regular radial stripes
float wob = (ray1 - 0.5) * 0.06 + (n3 - 0.5) * 0.035;
float bw = 0.030 + 0.055 * saturate(0.5 + 2.0 * (ray1 - 0.5) + (n1 - 0.5));
float band = ion * smoothstep(0.006, 0.020, back) * (1.0 - smoothstep(bw, bw + 0.05, back + wob * 0.5)) * saturate(ImpactA.z * 4.0);
float sp = pow(n2, 6.0) * 2.5 + pow(n3, 5.0) * 1.5;
col += band * (float3(1.0, 0.36, 0.08) * 0.42 + float3(1.0, 0.55, 0.22) * sp) * (0.35 + 2.0 * n1 * n3);
// the bank of rolling smoke behind the band, then the thin glowing line of the front itself
float wall = ion * smoothstep(0.05, 0.10, back + wob) * (1.0 - smoothstep(0.14, 0.30, back + wob * 1.6)) * saturate(ImpactA.z * 4.0);   // a rolling bank of uneven height
float bil = saturate(n3 * 1.5 - 0.2) * (0.5 + n2);
float3 wallc = float3(0.40, 0.31, 0.23) * SunCol.rgb * SunCol.a * (0.25 + 0.75 * saturate(mu + 0.15)) * (0.30 + 0.90 * bil)
             + float3(0.50, 0.12, 0.02) * (1.0 - bil) * 0.25;
col = lerp(col, wallc, wall * saturate(0.15 + 0.60 * bil));
col += ion * float3(1.0, 0.60, 0.26) * 3.0 * exp(-pow((edge - rf) / 0.0028, 2.0)) * saturate(ImpactA.z * 4.0);
col += ion * float3(1.0, 0.96, 0.90) * ImpactA.y * 60.0 * exp(-pow(iang / (0.05 + 0.25 * ImpactA.y), 2.0)); // the flash
col += addE;
return col;
'''


def mat_earth():
    c = mpc()
    m = mu.new_mat('M_Earth', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, True, D + '/Mat')
    g = mu.G(m)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    nw = g.node(unreal.MaterialExpressionVertexNormalWS)
    cv = g.node(unreal.MaterialExpressionCameraVectorWS)
    sun = g.mpc(c, 'SunDir')
    er, mr = g.mpc(c, 'EarthRel'), g.mpc(c, 'MoonRel')
    # the Moon relative to the Earth's centre, in Earth radii, in the Earth's own axes
    rel = g.custom('return (M.xyz - E.xyz) / E.w;', [('M', mr), ('E', er)])
    rell = _to_local(g, rel)
    ml = g.custom('float3 d = normalize(R) * length(W); return float4(d, Mw.w / Ew.w);', [('R', rell), ('W', rel), ('Mw', mr), ('Ew', er)], out='f4')
    ins = [('UV', uv), ('Nl', _to_local(g, nw)), ('Ll', _to_local(g, _xyz(g, sun))), ('Vl', _to_local(g, cv)), ('SunCol', g.mpc(c, 'SunColor')),
           ('Ml', ml), ('Day', _texobj(g, 'T_EarthDay', ST.SAMPLERTYPE_COLOR)), ('Masks', _texobj(g, 'T_EarthMasks', ST.SAMPLERTYPE_MASKS)),
           ('Cloud', _texobj(g, 'T_EarthClouds', ST.SAMPLERTYPE_LINEAR_GRAYSCALE)), ('Noise', _texobj(g, 'T_Noise', ST.SAMPLERTYPE_MASKS)),
           ('Crack', _texobj(g, 'T_CrackEarth', ST.SAMPLERTYPE_MASKS)),
           ('ImpactDir', g.mpc(c, 'ImpactDir')), ('ImpactA', g.mpc(c, 'ImpactA')),
           ('CityLights', g.mpc(c, 'CityLights')), ('GlobalDust', g.mpc(c, 'GlobalDust')), ('Tide', g.mpc(c, 'Tide')), ('T', g.mpc(c, 'StoryTime'))]
    ins += [('I%d' % i, g.mpc(c, 'Imp%d' % i)) for i in range(8)] + [('J%d' % i, g.mpc(c, 'Met%d' % i)) for i in range(8)]
    out = g.custom(EARTH, ins)
    g.out(out, MP.MP_EMISSIVE_COLOR)
    g.done()
    print('M_Earth')


ATMO = r'''
float3 d = -normalize(Vw);
float tca = dot(E.xyz, d);
float b = sqrt(max(dot(E.xyz, E.xyz) - tca * tca, 0.0));
float h = (b - E.w) / E.w;
float g = h > 0.0 ? exp(-h / 0.0032) : exp(h / 0.016);
float3 nt = normalize(tca * d - E.xyz);
float sl = dot(nt, normalize(L));
float3 blue = lerp(float3(0.22, 0.46, 1.0), float3(0.62, 0.45, 0.32), GlobalDust);
float3 col = lerp(float3(1.0, 0.30, 0.08), blue, smoothstep(-0.04, 0.22, sl));
return col * smoothstep(-0.14, 0.10, sl) * g * SunCol.a * 0.50 * step(0.0, tca);
'''


def mat_atmo():
    c = mpc()
    m = mu.new_mat('M_Atmo', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_ADDITIVE, False, D + '/Mat')
    g = mu.G(m)
    out = g.custom(ATMO, [('Vw', g.node(unreal.MaterialExpressionCameraVectorWS)), ('E', g.mpc(c, 'EarthRel')), ('L', g.mpc(c, 'SunDir')),
                          ('SunCol', g.mpc(c, 'SunColor')), ('GlobalDust', g.mpc(c, 'GlobalDust'))])
    g.out(out, MP.MP_EMISSIVE_COLOR)
    g.done()
    print('M_Atmo')


MOON = r'''
float cut = saturate(VC.r);
float3 G = normalize(Ng), Ls = normalize(L), Vn = normalize(V);
float3 N = normalize(lerp(normalize(Nb), G, cut));
float3 Nq = normalize(Nl), Lq = normalize(Ll);
float mu0 = dot(N, Ls), mug = dot(G, Ls), mv = saturate(dot(G, Vn));
// shadows of the relief: a march over the height map towards the Sun (long shadows of the crater rims at the terminator)
float muq = dot(Nq, Lq);
float shadow = 0.0;
if (muq > -0.02 && muq < 0.75)
{
    float cl = max(sqrt(saturate(1.0 - Nq.z * Nq.z)), 0.05);
    float3 E = normalize(float3(Nq.y, -Nq.x, 1e-5));
    float3 Nn = normalize(float3(-Nq.x * Nq.z, -Nq.y * Nq.z, 1.0 - Nq.z * Nq.z) + 1e-5);
    float3 Lt = Lq - Nq * muq; float ll = max(length(Lt), 1e-4);
    float2 duv = float2(dot(Lt, E) / cl / 6.2832, -dot(Lt, Nn) / 3.1416) / ll;
    float rise = max(muq, 0.0) / ll;
    const float HR = 0.011326;                      // the height map: 0..1 = 19.7 km, in radii of the Moon
    float h0 = Texture2DSampleLevel(Hm, HmSampler, UV, 0).r * HR;
    for (int i = 1; i <= 14; i++)
    {
        float d = 0.00045 * pow((float)i, 1.75);
        float hi = Texture2DSampleLevel(Hm, HmSampler, UV + duv * d, min(i * 0.22, 3.0)).r * HR;
        shadow = max(shadow, saturate((hi - h0 - rise * d) / 0.00010));
    }
}
float lt = saturate(mu0) * (1.0 - shadow * (1.0 - cut)) * smoothstep(-0.02, 0.05, mug) * Eclipse;
float ls = lerp(1.0, 1.6 / (saturate(mug) + mv + 0.6), 0.6);
float3 a = Alb * float3(1.06, 1.0, 0.92) * 1.25;                     // light neutral grey, a little warm
a = lerp(a, float3(0.045, 0.040, 0.036) * (0.55 + 0.9 * Ck.g), cut);  // fresh fracture: dark rock
float3 col = a * SunCol.rgb * SunCol.a * lt * ls;
float3 TE = normalize(EarthRel.xyz - MoonRel.xyz);
col += a * EarthShine.rgb * EarthShine.a * (0.85 * saturate(dot(N, TE)) + 0.15 * saturate(dot(G, TE) + 0.2));
// fractures: a dark gap with a dull red glow deep inside; the blocks break one after another (Ck.b = order)
float w = CrackWidth * saturate(CrackWidth * 3.0 + 1.0 - Ck.b * 1.2) * (1.0 - cut);
float gap = w > 0.001 ? 1.0 - smoothstep(w * 0.35, w, Ck.r) : 0.0;
float fine = w > 0.001 ? (1.0 - smoothstep(0.0, w * 0.9, Ck.g)) * (1.0 - smoothstep(w, w * 4.0, Ck.r)) : 0.0;
col *= 1.0 - 0.93 * saturate(gap + 0.6 * fine);
float core = w > 0.001 ? 1.0 - smoothstep(0.0, w * 0.5, Ck.r) : 0.0;
// dark fractures; a dull dark-orange glow deep inside, only in the wide ones that opened first (the director: no neon net)
float wide = saturate((w - 0.20) / 0.25) * (1.0 - Ck.b);
col += float3(0.42, 0.11, 0.02) * CrackGlow * 0.10 * pow(core, 3.0) * wide * (0.4 + 0.9 * Nz.g);
col += float3(0.42, 0.11, 0.02) * CrackGlow * cut * (1.0 - smoothstep(0.0, 0.12, Ck.g)) * 0.06;
return col;
'''

RIM = r'''
float3 d = -normalize(Vw);
float tca = dot(M.xyz, d);
float b = sqrt(max(dot(M.xyz, M.xyz) - tca * tca, 0.0));
float h = (b - M.w) / M.w;
float g = h > 0.0 ? exp(-h / 0.004) + 0.035 * exp(-h / 0.03) : 0.0;
float s = saturate(dot(d, normalize(L)));
return float3(1.0, 0.93, 0.82) * RimGlow * g * pow(s, 60.0) * step(0.0, tca);      // brighter where the Sun is nearer to the limb
'''


def _moon_surface(name, with_cut):
    c = mpc()
    m = mu.new_mat(name, unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, True, D + '/Mat')
    g = mu.G(m)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    alb = g.tex(D + '/Tex/T_MoonColor', ST.SAMPLERTYPE_COLOR, uv)
    nrm = g.tex(D + '/Tex/T_MoonNormal', ST.SAMPLERTYPE_NORMAL, uv)
    ck = g.tex(D + '/Tex/T_CrackMoon', ST.SAMPLERTYPE_MASKS, uv)
    uvn = g.node(unreal.MaterialExpressionTextureCoordinate, u_tiling=14.0, v_tiling=7.0)
    nz = g.tex(D + '/Tex/T_Noise', ST.SAMPLERTYPE_MASKS, uvn)
    st = g.scalar('Relief', 1.5)
    nflat = g.custom('return normalize(float3(Nm.xy * K, max(Nm.z, 0.05)));', [('Nm', nrm), ('K', st)])
    tw = g.node(unreal.MaterialExpressionTransform)
    tw.set_editor_property('transform_source_type', unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
    tw.set_editor_property('transform_type', unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.link(nflat, '', tw, '')
    ng = g.node(unreal.MaterialExpressionVertexNormalWS)
    sun = g.mpc(c, 'SunDir')
    out = g.custom(MOON, [('Nb', tw), ('Ng', ng), ('L', sun),
                          ('V', g.node(unreal.MaterialExpressionCameraVectorWS)), ('SunCol', g.mpc(c, 'SunColor')), ('Alb', alb),
                          ('EarthRel', g.mpc(c, 'EarthRel')), ('MoonRel', g.mpc(c, 'MoonRel')), ('EarthShine', g.mpc(c, 'EarthShine')),
                          ('Ck', ck), ('Nz', nz), ('CrackWidth', g.mpc(c, 'CrackWidth')), ('CrackGlow', g.mpc(c, 'CrackGlow')),
                          ('Eclipse', g.mpc(c, 'Eclipse')), ('UV', uv), ('Nl', _to_local(g, ng)), ('Ll', _to_local(g, _xyz(g, sun))),
                          ('Hm', _texobj(g, 'T_MoonHeight', ST.SAMPLERTYPE_LINEAR_GRAYSCALE)),
                          ('VC', g.node(unreal.MaterialExpressionVertexColor) if with_cut else g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0, 0, 0, 1)))])
    g.out(out, MP.MP_EMISSIVE_COLOR)
    g.done()


INNER = r"""
float3 n = normalize(N); float3 TE = normalize(EarthRel.xyz - MoonRel.xyz);
float3 a = float3(0.050, 0.044, 0.040) * (0.6 + 0.8 * Nz.g);
float3 col = a * (SunCol.rgb * SunCol.a * saturate(dot(n, normalize(L))) + EarthShine.rgb * EarthShine.a * saturate(dot(n, TE)));
float deep = 1.0 - smoothstep(0.25, 0.88, Rr);         // dull and only deep inside: none near the surface, full towards the core
return col + float3(0.42, 0.11, 0.02) * CrackGlow * 0.35 * deep * pow(saturate(1.0 - abs(Nz.r - 0.5) * 9.0), 2.0) * (0.3 + Nz.b);
"""


def mat_moon():
    c = mpc()
    _moon_surface('M_Moon', True)
    _moon_surface('M_MoonOuter', False)          # for the models: their meshes have no vertex colours
    # inner faces of the broken Moon: dark fresh rock with sparse dull red veins
    m = mu.new_mat('M_MoonInner', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, True, D + '/Mat')
    g = mu.G(m)
    nwi = g.node(unreal.MaterialExpressionVertexNormalWS)
    uvi = g.custom('float3 q = normalize(Nq); return q.xy * 2.3 + q.z * float2(0.37, 0.61);', [('Nq', _to_local(g, nwi))], out='f2')
    nzi = g.tex(D + '/Tex/T_Noise', ST.SAMPLERTYPE_MASKS, uvi)
    out = g.custom(INNER, [('N', nwi), ('L', g.mpc(c, 'SunDir')), ('SunCol', g.mpc(c, 'SunColor')), ('EarthRel', g.mpc(c, 'EarthRel')), ('MoonRel', g.mpc(c, 'MoonRel')),
                           ('EarthShine', g.mpc(c, 'EarthShine')), ('CrackGlow', g.mpc(c, 'CrackGlow')), ('Nz', nzi),
                           ('Rr', g.custom('return length(P) / 5000.0;', [('P', g.node(unreal.MaterialExpressionLocalPosition))], out='f1'))])   # pieces: pivot in the Moon's centre, radius 50 m
    g.out(out, MP.MP_EMISSIVE_COLOR)
    g.done()
    # the thin glow along the whole limb while the Moon covers the Sun
    m = mu.new_mat('M_MoonRim', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_ADDITIVE, False, D + '/Mat')
    g = mu.G(m)
    out = g.custom(RIM, [('Vw', g.node(unreal.MaterialExpressionCameraVectorWS)), ('M', g.mpc(c, 'MoonRel')), ('L', g.mpc(c, 'SunDir')),
                         ('RimGlow', g.mpc(c, 'RimGlow'))])
    g.out(out, MP.MP_EMISSIVE_COLOR)
    g.done()
    # the column of ejecta over the main impact
    m = mu.new_mat('M_Plume', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_TRANSLUCENT, False, D + '/Mat')
    g = mu.G(m)
    uvp = g.node(unreal.MaterialExpressionTextureCoordinate)
    nzo = g.node(unreal.MaterialExpressionTextureObject)
    nzo.set_editor_property('texture', EAL.load_asset(D + '/Tex/T_Noise')); nzo.set_editor_property('sampler_type', ST.SAMPLERTYPE_MASKS)
    nw, cv, vc = g.node(unreal.MaterialExpressionVertexNormalWS), g.node(unreal.MaterialExpressionCameraVectorWS), g.node(unreal.MaterialExpressionVertexColor)
    PL = ('float hv = UVp.y; float layer = VC.r;\n'
          'float2 q = float2(UVp.x * 3.0, hv * 1.6 - T * (0.010 + 0.006 * layer));            // the smoke climbs slowly, every shell at its own pace\n'
          'float a1 = Texture2DSample(Nz, NzSampler, q).r; float a2 = Texture2DSample(Nz, NzSampler, q * 3.1 + 0.4).g;\n'
          'float puff = saturate(a1 * 1.5 - 0.25) * (0.55 + 0.9 * a2);\n'
          'float nv = saturate(abs(dot(normalize(N), normalize(V))));\n')
    ins = [('N', nw), ('V', cv), ('UVp', uvp), ('Nz', nzo), ('VC', vc), ('T', g.mpc(c, 'StoryTime'))]
    # soft everywhere: thin at the silhouette, torn by the noise, fading out at the open top; the inner shells are denser
    al = g.custom(PL + 'float edge = pow(nv, lerp(1.1, 2.2, layer));\n'
                  'float top = 1.0 - smoothstep(lerp(0.80, 0.50, layer), 1.0, hv);\n'
                  'return saturate(edge * puff * lerp(1.5, 0.75, layer)) * smoothstep(0.0, 0.03, hv) * top;', ins, out='f1')
    col = g.custom(PL + 'float3 Ln = normalize(L);\n'
                   'float lit = 0.22 + 0.78 * saturate(dot(normalize(N), Ln) * 0.6 + 0.4);                     // the Sun wraps round the soft cloud\n'
                   'float3 dust = lerp(float3(0.10, 0.075, 0.06), float3(0.46, 0.37, 0.29), layer * (0.55 + 0.6 * a2));   // dark core, lighter dusty outside\n'
                   'float3 cool = dust * SunCol.rgb * SunCol.a * lit;\n'
                   'float3 hotc = float3(1.0, 0.55, 0.20) * 1.8 * (0.4 + a1);\n'
                   'return lerp(hotc, cool, smoothstep(0.01, 0.16 + 0.10 * (1.0 - layer), hv)) + float3(0.5, 0.12, 0.03) * 0.10 * (1.0 - layer) * (1.0 - hv);',
                   ins + [('L', g.mpc(c, 'SunDir')), ('SunCol', g.mpc(c, 'SunColor'))])
    g.out(col, MP.MP_EMISSIVE_COLOR); g.out(al, MP.MP_OPACITY); g.done()
    print('M_Moon, M_MoonRim, M_Plume')


STARS = r'''
float3 d = -normalize(Vw);
const float K = 90.0;
float3 p = d * K; float3 ip = floor(p - 0.5);      // the 8 cells around the point are enough: a star is seen only very near
float3 acc = 0;
for (int i = 0; i <= 1; i++) for (int j = 0; j <= 1; j++) for (int k = 0; k <= 1; k++)
{
    float3 c = ip + float3(i, j, k);
    float3 h = frac(sin(float3(dot(c, float3(127.1, 311.7, 74.7)), dot(c, float3(269.5, 183.3, 246.1)), dot(c, float3(113.5, 271.9, 124.6)))) * 43758.5453);
    float3 sp = c + h;
    float ln = length(sp);
    if (abs(ln - K) > 0.5) continue;
    float m = frac(h.x * 7.13 + h.y * 3.71 + h.z * 5.37);
    if (m < 0.88) continue;
    float br = pow((m - 0.88) / 0.12, 5.0);
    float3 sd = sp / ln;
    float a2 = dot(d - sd, d - sd);
    float r = 0.00045 + 0.00035 * br;
    float3 tint = lerp(float3(0.75, 0.85, 1.0), float3(1.0, 0.88, 0.72), frac(h.z * 9.7));
    acc += tint * (0.03 + 1.4 * br) * exp(-a2 / (r * r));
}
return (acc + max(MW - 0.035, 0.0) * 0.028) * Stars;      // the Milky Way is dim: next to the bright Earth the stars are hardly seen
'''


def mat_sky():
    c = mpc()
    m = mu.new_mat('M_Stars', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, True, D + '/Mat')
    g = mu.G(m)
    mw = g.tex(D + '/Tex/T_MilkyWay', ST.SAMPLERTYPE_COLOR, g.node(unreal.MaterialExpressionTextureCoordinate))
    out = g.custom(STARS, [('Vw', g.node(unreal.MaterialExpressionCameraVectorWS)), ('Stars', g.mpc(c, 'Stars')), ('MW', mw)])
    g.out(out, MP.MP_EMISSIVE_COLOR); g.done()
    # the Sun's disc and its glow (a ball whose brightness falls from the centre to the edge)
    m = mu.new_mat('M_SunDisc', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, False, D + '/Mat')
    g = mu.G(m)
    out = g.custom('return SunCol.rgb * 400.0;', [('SunCol', g.mpc(c, 'SunColor'))])
    g.out(out, MP.MP_EMISSIVE_COLOR); g.done()
    m = mu.new_mat('M_SunGlow', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_ADDITIVE, False, D + '/Mat')
    g = mu.G(m)
    out = g.custom('float nv = saturate(dot(normalize(N), normalize(V))); float e = 1.0 - nv * nv;\n'
                   'return SunCol.rgb * Corona * (6.0 * exp(-e / 0.004) + 0.45 * exp(-e / 0.02) + 0.03 * exp(-e / 0.12)) * (1.0 - smoothstep(0.75, 1.0, e));',
                   [('N', g.node(unreal.MaterialExpressionVertexNormalWS)), ('V', g.node(unreal.MaterialExpressionCameraVectorWS)),
                    ('SunCol', g.mpc(c, 'SunColor')), ('Corona', g.mpc(c, 'Corona'))])
    g.out(out, MP.MP_EMISSIVE_COLOR); g.done()
    # fragments of the Moon (placeholders): grey rock lit by the Sun and by the Earth
    m = mu.new_mat('M_Frag', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, False, D + '/Mat')
    g = mu.G(m)
    out = g.custom('float3 n = normalize(N); float3 TE = normalize(EarthRel.xyz - MoonRel.xyz);\n'
                   'return 0.15 * (SunCol.rgb * SunCol.a * saturate(dot(n, normalize(L))) + EarthShine.rgb * EarthShine.a * saturate(dot(n, TE)));',
                   [('N', g.node(unreal.MaterialExpressionVertexNormalWS)), ('L', g.mpc(c, 'SunDir')), ('SunCol', g.mpc(c, 'SunColor')),
                    ('EarthRel', g.mpc(c, 'EarthRel')), ('MoonRel', g.mpc(c, 'MoonRel')), ('EarthShine', g.mpc(c, 'EarthShine'))])
    g.out(out, MP.MP_EMISSIVE_COLOR); g.done()
    # dust: a soft cloud on an ellipsoid, thicker to the centre, broken by noise
    m = mu.new_mat('M_DustCloud', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_TRANSLUCENT, False, D + '/Mat')
    g = mu.G(m)
    # noise by the direction of the surface in the puff's own axes: no pinching at the poles, every puff is different
    uvn = g.custom('float3 q = normalize(Nq); return q.xy * 0.9 + q.z * float2(0.37, 0.61);', [('Nq', _to_local(g, g.node(unreal.MaterialExpressionVertexNormalWS)))], out='f2')
    nz = g.tex(D + '/Tex/T_Noise', ST.SAMPLERTYPE_MASKS, uvn)
    dens = g.scalar('Density', 0.065)
    tint = g.vec('Tint', (0.62, 0.50, 0.33))
    a = g.custom('float nv = saturate(dot(normalize(N), normalize(V)));\n'
                 'return saturate(pow(nv, 3.4) * Dens * (0.30 + 1.3 * Nz.r + 1.4 * Nz.g * Nz.b));',
                 [('N', g.node(unreal.MaterialExpressionVertexNormalWS)), ('V', g.node(unreal.MaterialExpressionCameraVectorWS)), ('Dens', dens), ('Nz', nz)], out='f1')
    col = g.custom('float f = 0.55 + 0.45 * saturate(dot(-normalize(V), normalize(L)) * 0.5 + 0.5);\n'
                   'return Tint.rgb * SunCol.rgb * SunCol.a * f * (0.6 + 0.6 * Nz.g);',
                   [('V', g.node(unreal.MaterialExpressionCameraVectorWS)), ('L', g.mpc(c, 'SunDir')), ('SunCol', g.mpc(c, 'SunColor')), ('Tint', tint), ('Nz', nz)])
    g.out(col, MP.MP_EMISSIVE_COLOR); g.out(a, MP.MP_OPACITY); g.done()
    # near placeholders: lit plain materials
    for name, colr, metal, rough in (('M_PhGrey', (0.42, 0.42, 0.42), 0.0, 0.7), ('M_PhWhite', (0.80, 0.80, 0.78), 0.0, 0.6),
                                     ('M_PhDark', (0.06, 0.06, 0.07), 0.0, 0.5), ('M_PhGold', (0.95, 0.62, 0.22), 1.0, 0.32)):
        m = mu.new_mat(name, unreal.MaterialShadingModel.MSM_DEFAULT_LIT, unreal.BlendMode.BLEND_OPAQUE, False, D + '/Mat')
        g = mu.G(m)
        g.out(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*colr, 1)), MP.MP_BASE_COLOR)
        g.out(g.const(metal), MP.MP_METALLIC); g.out(g.const(rough), MP.MP_ROUGHNESS); g.done()
    print('sky, sun, fragments, dust, placeholders')


# ---------------------------------------------------------------- actors

def _sm(label, mesh, mat, loc_km, scale_km, folder, parent=None, rot=(0, 0, 0), shadow=False):
    a = spawn(unreal.StaticMeshActor, label, tuple(v * KM for v in loc_km), rot, folder)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(EAL.load_asset(D + '/Mesh/' + mesh) if '/' not in mesh else EAL.load_asset(mesh))
    c.set_material(0, EAL.load_asset(D + '/Mat/' + mat))
    s = scale_km if isinstance(scale_km, (tuple, list)) else (scale_km,) * 3
    a.set_actor_scale3d(unreal.Vector(*s))
    c.set_cast_shadow(shadow)
    c.set_editor_property('bounds_scale', 1.2)
    if parent: a.attach_to_actor(parent, '', unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, False)
    return a


def sun_dir():
    """towards the Sun: behind the viewer, over the left shoulder (the Moon comes from there and covers it)"""
    az, el = math.radians(-128.0), math.radians(24.0)      # 56 degrees off the axis: a narrow night crescent on the right
    return (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))


def actors():
    root = spawn(unreal.StaticMeshActor, 'Celestial', folder='Celestial')
    root.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    s = sun_dir()
    # the Earth: Pacific side to the viewer (the yaw turns the map), the axis tilted a little to the viewer
    _sm('Earth', 'SM_Planet', 'M_Earth', EARTH_POS, R_EARTH, 'Celestial', root, rot=(-12.0, 15.0, 8.0))
    _sm('Atmosphere', 'SM_Planet', 'M_Atmo', EARTH_POS, R_EARTH * 1.02, 'Celestial', root)
    _sm('Moon', 'SM_Planet', 'M_Moon', (-14000.0, -7000.0, 2500.0), R_MOON, 'Celestial', root)
    _sm('MoonRim', 'SM_Planet', 'M_MoonRim', (-14000.0, -7000.0, 2500.0), R_MOON * 1.12, 'Celestial', root)
    _sm('Sky', 'SM_Ball', 'M_Stars', (0, 0, 0), 90000.0, 'Celestial', root)
    _sm('SunDisc', 'SM_Ball', 'M_SunDisc', tuple(v * 60000.0 for v in s), 60000.0 * math.tan(math.radians(0.267)), 'Celestial', root)
    _sm('SunGlow', 'SM_Ball', 'M_SunGlow', tuple(v * 61000.0 for v in s), 61000.0 * math.tan(math.radians(9.0)), 'Celestial', root)
    # near light: the Sun with shadows and the light of the Earth without them
    yaw, pitch = math.degrees(math.atan2(-s[1], -s[0])), math.degrees(math.asin(-s[2]))
    L = spawn(unreal.DirectionalLight, 'SunLight', rot=(pitch, yaw, 0), folder='Light')
    lc = L.light_component
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_intensity(5.0); lc.set_light_color(unreal.LinearColor(1.0, 0.97, 0.92))
    lc.set_editor_property('dynamic_shadow_distance_movable_light', 6000.0)
    lc.set_editor_property('atmosphere_sun_light', False)
    E = spawn(unreal.DirectionalLight, 'EarthLight', rot=(0, 180.0, 0), folder='Light')
    ec = E.light_component
    ec.set_mobility(unreal.ComponentMobility.MOVABLE)
    ec.set_intensity(0.45); ec.set_light_color(unreal.LinearColor(0.45, 0.62, 1.0)); ec.set_cast_shadows(False)
    ec.set_editor_property('atmosphere_sun_light', False)
    # exposure by hand, no Lumen on this level
    P = spawn(unreal.PostProcessVolume, 'PPV_Main', folder='Light')
    P.set_editor_property('unbound', True)
    st = P.get_editor_property('settings')
    for k, v in (('override_auto_exposure_method', True), ('auto_exposure_method', unreal.AutoExposureMethod.AEM_MANUAL),
                 ('override_auto_exposure_bias', True), ('auto_exposure_bias', 0.0),
                 ('override_auto_exposure_apply_physical_camera_exposure', True), ('auto_exposure_apply_physical_camera_exposure', False),
                 ('override_dynamic_global_illumination_method', True), ('dynamic_global_illumination_method', unreal.DynamicGlobalIlluminationMethod.NONE),
                 ('override_reflection_method', True), ('reflection_method', unreal.ReflectionMethod.SCREEN_SPACE),
                 ('override_bloom_intensity', True), ('bloom_intensity', 0.55),
                 ('override_vignette_intensity', True), ('vignette_intensity', 0.0),
                 ('override_lens_flare_intensity', True), ('lens_flare_intensity', 0.0),
                 ('override_motion_blur_amount', True), ('motion_blur_amount', 0.0)):
        try: st.set_editor_property(k, v)
        except Exception as e: print('ppv', k, e)
    P.set_editor_property('settings', st)
    cam = spawn(unreal.CineCameraActor, 'CAM_KF', folder='Cameras')
    cc = cam.get_cine_camera_component()
    fb = cc.get_editor_property('filmback'); fb.set_editor_property('sensor_width', 36.0); fb.set_editor_property('sensor_height', 20.25)
    cc.set_editor_property('filmback', fb)
    cc.set_editor_property('current_focal_length', 18.0)
    fs = cc.get_editor_property('focus_settings'); fs.set_editor_property('focus_method', unreal.CameraFocusMethod.DISABLE)
    cc.set_editor_property('focus_settings', fs)
    setp(SunDir=s)
    s1u.save()
    print('actors')
