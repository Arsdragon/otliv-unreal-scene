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
    ('T_EarthClouds', 'Downloads/nasa_prepared/T_EarthClouds.png', False, unreal.TextureCompressionSettings.TC_GRAYSCALE),
    ('T_MoonColor', 'Downloads/nasa_prepared/T_MoonColor.jpg', True, unreal.TextureCompressionSettings.TC_DEFAULT),
    ('T_MoonNormal', 'Downloads/nasa_prepared/T_MoonNormal.png', False, unreal.TextureCompressionSettings.TC_NORMALMAP),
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
    north up, the east is to the right. u = lon/2pi + 0.5, v = 0.5 - lat/pi (north at the top of the map)."""
    V, N, UV, T = [], [], [], []
    for j in range(nv + 1):
        lat = (0.5 - j / nv) * math.pi
        for i in range(nu + 1):
            lon = (i / nu - 0.5) * 2 * math.pi
            x, y, z = math.cos(lat) * math.cos(lon), -math.cos(lat) * math.sin(lon), math.sin(lat)
            r = 100.0 * (disp(x, y, z) if disp else 1.0)
            V.append(unreal.Vector(x * r, y * r, z * r)); N.append(unreal.Vector(x, y, z))
            UV.append(unreal.Vector2D(i / nu, j / nv))
    for j in range(nv):
        for i in range(nu):
            a, b = j * (nu + 1) + i, j * (nu + 1) + i + 1
            c, d = a + nu + 1, b + nu + 1
            if j > 0: T.append(unreal.IntVector(a, b, c))
            if j < nv - 1: T.append(unreal.IntVector(b, d, c))
    return V, N, UV, T


def _mesh(asset, V, N, UV, T, own_normals=True, flip=False):
    if flip: T = [unreal.IntVector(t.x, t.z, t.y) for t in T]
    buf = unreal.GeometryScriptSimpleMeshBuffers()
    buf.vertices = V; buf.uv0 = UV; buf.triangles = T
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
    for i in range(3):
        _mesh(D + '/Mesh/SM_Body%d' % i, *_sphere_buffers(160, 80, _lumps(70 + i, 0.07)), own_normals=False, flip=flip)


# ---------------------------------------------------------------- parameters

SCAL = [('Stars', 1.0), ('CityLights', 0.35), ('CrackWidth', 0.0), ('CrackGlow', 0.0), ('Dust', 0.0), ('GlobalDust', 0.0),
        ('Eclipse', 1.0), ('StoryTime', 0.0), ('Corona', 1.0)]
VECT = [('SunDir', (-0.6556, -0.6556, 0.3746, 0)), ('SunColor', (1.0, 0.97, 0.92, 1.6)),
        ('EarthRel', (12370.0, 0.0, 0.0, R_EARTH)), ('MoonRel', (-14000.0, -7000.0, 2500.0, R_MOON)),
        ('EarthShine', (0.10, 0.16, 0.30, 0.05)),
        ('ImpactDir', (-1.0, 0.0, 0.0, -1.0)),          # xyz: the point of the main impact in the Earth's own axes; w: age, s
        ('ImpactA', (0.0, 0.0, 0.0, 0.0))]             # front radius (rad), flash, scorch, glow of the crust
VECT += [('Imp%d' % i, (1.0, 0.0, 0.0, -1.0)) for i in range(8)]   # small impacts: xyz point (Earth's axes), w age, s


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

// ---- small impacts
float3 addE = 0; float clear = 0; float dome = 0;
float4 imps[8] = { I0, I1, I2, I3, I4, I5, I6, I7 };
for (int i = 0; i < 8; i++)
{
    float age = imps[i].w;
    if (age < 0.0) continue;
    float a = acos(clamp(dot(N, normalize(imps[i].xyz)), -1.0, 1.0)) + (n2 - 0.5) * 0.003;
    float sz = 0.6 + 0.8 * frac(i * 0.618 + 0.3);
    float rr = 0.030 * sz * (1.0 - exp(-age / 14.0));           // white ring in the clouds
    float rd = 0.013 * sz * (1.0 - exp(-age / 25.0));           // brown dome of ejecta
    clear = max(clear, (1.0 - smoothstep(rr * 0.82, rr, a)) * 0.85);
    addE += float3(1.0, 0.97, 0.9) * exp(-pow((a - rr) / (0.0022 + rr * 0.05), 2.0)) * 0.9 * exp(-age / 50.0);
    dome = max(dome, (1.0 - smoothstep(rd * 0.55, rd, a)) * 0.9);
    addE += float3(1.0, 0.95, 0.85) * 40.0 * exp(-age * 5.0) * exp(-pow(a / (0.004 * sz), 2.0));          // the flash
    addE += float3(1.0, 0.20, 0.03) * 0.8 * exp(-age / 35.0) * exp(-pow(a / (0.005 * sz), 2.0));          // cooling spot
}

// ---- clouds and their shadow
float3 Lt = L - N * mu;
float2 duv = float2(dot(Lt, E) / cl / 6.2832, -dot(Lt, Nn) / 3.1416) * (0.0035 / max(mu, 0.15));
float c0 = Texture2DSample(Cloud, CloudSampler, UV).r;
float cs = Texture2DSample(Cloud, CloudSampler, UV + duv).r;
c0 = smoothstep(0.05, 0.62, c0); cs = smoothstep(0.05, 0.62, cs);
float c = saturate(c0 + (n2 - 0.5) * 0.9 * c0 * (1.0 - c0) * 2.0);
float keep = (1.0 - inside) * (1.0 - clear);
c *= keep; cs *= keep;

// ---- surface
float3 ocean = float3(0.006, 0.026, 0.070) + (1.0 - mk.b) * float3(0.004, 0.030, 0.034);
float3 alb = lerp(dayc * 1.15, max(ocean, dayc), water);
float3 scorch = float3(0.035, 0.016, 0.010) * (0.6 + 0.8 * n1);
alb = lerp(alb, scorch, inside * ImpactA.z);
alb = lerp(alb, float3(0.10, 0.060, 0.035) * (0.7 + 0.6 * n2), dome);

// the shadow of the Moon on the Earth
float3 PM = Ml.xyz - N; float tm = dot(PM, L);
float dm = length(PM - L * tm);
float ms = tm > 0.0 ? smoothstep(Ml.w - tm * 0.0047, Ml.w + tm * 0.0047, dm) : 1.0;

float3 ext = exp(-float3(0.04, 0.10, 0.24) * (1.0 / max(mu, 0.03) - 1.0) * 0.30);
float3 sun = SunCol.rgb * SunCol.a * ext * saturate(mu) * ms;
float3 col = alb * sun * (1.0 - 0.55 * cs * (1.0 - c));
float3 H = normalize(L + V); float nh = saturate(dot(N, H));
col += sun * water * (1.0 - c) * (1.0 - inside) * (pow(nh, 1600.0) * 3.2 + pow(nh, 140.0) * 0.16);
float3 cloudc = lerp(float3(0.82, 0.84, 0.86), float3(0.30, 0.20, 0.15), GlobalDust * 0.7);
col = lerp(col, cloudc * sun * (0.75 + 0.25 * c), c);

// ---- air over the surface
float nv = saturate(dot(N, V));
float path = 1.0 / (nv + 0.12);
float hz = saturate(0.045 * path);
float3 air = lerp(float3(0.20, 0.38, 0.80), float3(0.55, 0.30, 0.16), GlobalDust);
col = col * (1.0 - hz * 0.6) + air * hz * SunCol.a * 0.55 * saturate(mu + 0.12) * ms;
col = lerp(col, col * float3(0.62, 0.36, 0.24) + float3(0.012, 0.004, 0.001), GlobalDust);

// ---- night side: city lights
float night = 1.0 - smoothstep(-0.10, 0.06, mu) + (1.0 - ms) * 0.8;
col += float3(1.0, 0.70, 0.40) * pow(mk.r, 2.0) * CityLights * saturate(night) * (1.0 - 0.85 * c) * (1.0 - inside) * (1.0 - GlobalDust * 0.6);

// ---- after the main impact: the front, the glowing crust, the molten centre
float3 ck = Texture2DSample(Crack, CrackSampler, UV).rgb;
float cw = 0.05 + 0.12 * saturate(1.0 - iang / max(rf, 0.01));
float lines = (1.0 - smoothstep(0.0, cw, ck.r)) + 0.45 * (1.0 - smoothstep(0.0, 0.35, ck.g)) * (1.0 - smoothstep(0.3, 0.9, iang / max(rf, 0.01)));
float behind = ion * (1.0 - smoothstep(rf * 0.78, rf * 0.92, edge));
col += float3(0.85, 0.12, 0.018) * ImpactA.w * behind * pow(saturate(lines), 1.6) * (0.45 + 1.1 * n1);
col += float3(0.30, 0.050, 0.008) * ImpactA.z * inside * n1 * n2 * 0.45;                                   // fires under the dust
col += ion * float3(1.0, 0.78, 0.50) * 1.5 * exp(-pow((edge - rf) / 0.006, 2.0)) * saturate(ImpactA.z * 4.0); // the front
col += ion * float3(1.0, 0.42, 0.10) * 3.0 * exp(-pow(iang / 0.085, 2.0)) * ImpactA.z;                    // molten centre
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
           ('CityLights', g.mpc(c, 'CityLights')), ('GlobalDust', g.mpc(c, 'GlobalDust'))]
    ins += [('I%d' % i, g.mpc(c, 'Imp%d' % i)) for i in range(8)]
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
float3 blue = lerp(float3(0.22, 0.46, 1.0), float3(0.75, 0.42, 0.22), GlobalDust);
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
float3 N = normalize(Nb), G = normalize(Ng), Ls = normalize(L), Vn = normalize(V);
float mu0 = dot(N, Ls), mug = dot(G, Ls), mv = saturate(dot(G, Vn));
float lt = saturate(mu0) * smoothstep(-0.02, 0.07, mug) * Eclipse;
float ls = lerp(1.0, 1.6 / (saturate(mug) + mv + 0.6), 0.6);
float3 a = Alb * 0.62;
float3 col = a * SunCol.rgb * SunCol.a * lt * ls;
float3 TE = normalize(EarthRel.xyz - MoonRel.xyz);
col += a * EarthShine.rgb * EarthShine.a * (0.85 * saturate(dot(N, TE)) + 0.15 * saturate(dot(G, TE) + 0.2));
// fractures: a dark gap with a dull red glow deep inside; the blocks break one after another (Ck.b = order)
float w = CrackWidth * saturate(CrackWidth * 3.0 + 1.0 - Ck.b * 1.2);
float gap = w > 0.001 ? 1.0 - smoothstep(w * 0.35, w, Ck.r) : 0.0;
float fine = w > 0.001 ? (1.0 - smoothstep(0.0, w * 0.9, Ck.g)) * (1.0 - smoothstep(w, w * 4.0, Ck.r)) : 0.0;
float dark = saturate(gap + 0.6 * fine);
col *= 1.0 - 0.93 * dark;
float core = w > 0.001 ? 1.0 - smoothstep(0.0, w * 0.5, Ck.r) : 0.0;
col += float3(0.80, 0.085, 0.012) * CrackGlow * (pow(core, 2.0) * (0.35 + 1.1 * Nz.g) + 0.25 * fine * Nz.b);
return col;
'''


def mat_moon():
    c = mpc()
    m = mu.new_mat('M_Moon', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, True, D + '/Mat')
    g = mu.G(m)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    alb = g.tex(D + '/Tex/T_MoonColor', ST.SAMPLERTYPE_COLOR, uv)
    nrm = g.tex(D + '/Tex/T_MoonNormal', ST.SAMPLERTYPE_NORMAL, uv)
    ck = g.tex(D + '/Tex/T_CrackMoon', ST.SAMPLERTYPE_MASKS, uv)
    uvn = g.node(unreal.MaterialExpressionTextureCoordinate, u_tiling=14.0, v_tiling=7.0)
    nz = g.tex(D + '/Tex/T_Noise', ST.SAMPLERTYPE_MASKS, uvn)
    st = g.scalar('Relief', 1.0)
    nflat = g.custom('return normalize(float3(Nm.xy * K, max(Nm.z, 0.05)));', [('Nm', nrm), ('K', st)])
    tw = g.node(unreal.MaterialExpressionTransform)
    tw.set_editor_property('transform_source_type', unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
    tw.set_editor_property('transform_type', unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.link(nflat, '', tw, '')
    out = g.custom(MOON, [('Nb', tw), ('Ng', g.node(unreal.MaterialExpressionVertexNormalWS)), ('L', g.mpc(c, 'SunDir')),
                          ('V', g.node(unreal.MaterialExpressionCameraVectorWS)), ('SunCol', g.mpc(c, 'SunColor')), ('Alb', alb),
                          ('EarthRel', g.mpc(c, 'EarthRel')), ('MoonRel', g.mpc(c, 'MoonRel')), ('EarthShine', g.mpc(c, 'EarthShine')),
                          ('Ck', ck), ('Nz', nz), ('CrackWidth', g.mpc(c, 'CrackWidth')), ('CrackGlow', g.mpc(c, 'CrackGlow')),
                          ('Eclipse', g.mpc(c, 'Eclipse'))])
    g.out(out, MP.MP_EMISSIVE_COLOR)
    g.done()
    print('M_Moon')


STARS = r'''
float3 d = -normalize(Vw);
const float K = 90.0;
float3 p = d * K; float3 ip = floor(p);
float3 acc = 0;
for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) for (int k = -1; k <= 1; k++)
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
return acc * Stars;
'''


def mat_sky():
    c = mpc()
    m = mu.new_mat('M_Stars', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, True, D + '/Mat')
    g = mu.G(m)
    out = g.custom(STARS, [('Vw', g.node(unreal.MaterialExpressionCameraVectorWS)), ('Stars', g.mpc(c, 'Stars'))])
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
    uvn = g.node(unreal.MaterialExpressionTextureCoordinate, u_tiling=3.0, v_tiling=1.5)
    nz = g.tex(D + '/Tex/T_Noise', ST.SAMPLERTYPE_MASKS, uvn)
    dens = g.scalar('Density', 0.22)
    tint = g.vec('Tint', (0.20, 0.17, 0.14))
    a = g.custom('float nv = saturate(dot(normalize(N), normalize(V)));\n'
                 'return saturate(pow(nv, 3.6) * Dens * (0.15 + 3.4 * Nz.r * Nz.g));',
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
