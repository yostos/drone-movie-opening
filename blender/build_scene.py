"""Avata 2 が森から急降下し、滝をかすめて川沿いに飛び去るシーン（Blender 5.x / Cycles）

使い方:
  静止画:  blender -b -P blender/build_scene.py -- --frames 30,150 --out build/blender/preview --width 960
  連番:    blender -b -P blender/build_scene.py -- --anim --out build/blender/frames/f --width 3840
  .blend:  blender -b -P blender/build_scene.py -- --save build/blender/scene.blend

座標: X が飛行方向、Z が上、単位はメートル。機体は実寸（約0.2m）。
"""
import argparse
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STL = os.path.join(ROOT, "public", "avata2.stl")
# Poly Haven（CC0）の素材の置き場所。リポジトリには入れない
ASSET_DIR = os.environ.get("POLYHAVEN_DIR", "/Users/yostos/Movies/Drone/Asset/Poly Haven")

# 森に並べる木（.blend 内のオブジェクト名, 高さの倍率の範囲, 出現の重み）
TREE_ASSETS = [
    ("fir_tree_01", "fir_tree_01_a_LOD1", (0.85, 1.30), 0.30),
    ("fir_tree_01", "fir_tree_01_b_LOD1", (1.00, 1.55), 0.25),
    ("fir_tree_01", "fir_tree_01_c_LOD1", (1.00, 1.50), 0.25),
    ("island_tree_01", "island_tree_01_LOD1", (2.4, 3.2), 0.12),
    ("island_tree_02", "island_tree_02_LOD1", (2.8, 3.6), 0.08),
]

FPS = 30
DURATION = 12.0
N_FRAMES = int(FPS * DURATION)

PLATEAU = 62.0       # 森の台地の高さ
WATER_TOP = 58.5     # 台地の川の水面
POOL_WATER = -0.8    # 滝壺と谷の川の水面
SUN_ELEV = 11.0      # 朝の斜光（度）
SUN_ROT = 70.0       # 太陽の方位（度）。0=+Y 側、90=+X 側。滝の正面（+X）やや横から朝日が当たる


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--frames", default="")
    p.add_argument("--anim", action="store_true")
    p.add_argument("--out", default=os.path.join(ROOT, "build", "blender", "preview"))
    p.add_argument("--width", type=int, default=960)
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--save", default="")
    p.add_argument("--trees", type=int, default=60000, help="木の候補点の数")
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int, default=N_FRAMES - 1)
    p.add_argument("--hide", default="", help="レンダリングから外すオブジェクト名（カンマ区切り、確認用）")
    p.add_argument("--simple-trees", action="store_true", help="Poly Haven の木を使わず簡易な木にする")
    return p.parse_args(argv)


# --------------------------------------------------------------------------
# ノイズ
# --------------------------------------------------------------------------
_rng = np.random.default_rng(11)
_G = _rng.random((256, 256))


def vn(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    xi = np.floor(x).astype(int)
    yi = np.floor(y).astype(int)
    xf = x - np.floor(x)
    yf = y - np.floor(y)
    u = xf * xf * (3 - 2 * xf)
    v = yf * yf * (3 - 2 * yf)
    a = _G[xi & 255, yi & 255]
    b = _G[(xi + 1) & 255, yi & 255]
    c = _G[xi & 255, (yi + 1) & 255]
    d = _G[(xi + 1) & 255, (yi + 1) & 255]
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


def fbm(x, y, octaves=4):
    total = 0.0
    amp = 1.0
    norm = 0.0
    for i in range(octaves):
        total = total + amp * (vn(x * 2**i + 17.3 * i, y * 2**i + 5.1 * i) - 0.5) * 2
        norm += amp
        amp *= 0.5
    return total / norm


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------
# 地形
# --------------------------------------------------------------------------
def lip_x(y):
    """崖の縁の位置"""
    return 2.0 + 3.0 * (vn(np.asarray(y) * 0.1, 3.3) - 0.5) * 2 + 1.0 * (vn(np.asarray(y) * 0.4, 7.7) - 0.5) * 2


def river_y(x):
    """谷の川の中心線。滝壺の出口は y=12 付近から蛇行する"""
    x = np.asarray(x, dtype=float)
    return 12.0 * np.cos(np.clip(x - 22.0, 0, None) / 65.0)


def terrain_height(X, Y):
    X = np.asarray(X, dtype=float)
    Y = np.asarray(Y, dtype=float)
    xe = lip_x(Y)

    plateau = PLATEAU + 3.5 * fbm(X * 0.01, Y * 0.01) + 1.2 * fbm(X * 0.05, Y * 0.05)
    # 台地を流れる川（平らな底、切り立った岸）
    carve = 8.5 * np.exp(-((Y / 12.0) ** 4)) * np.clip((xe + 4 - X) / 4.0, 0, 1)
    plateau_c = plateau - carve

    # 谷の底
    floor = 0.0 + 1.2 * fbm(X * 0.03, Y * 0.03)
    yc = river_y(X)
    floor -= 3.2 * np.exp(-(((Y - yc) / 8.0) ** 2))
    pool_r = np.hypot(X - (xe + 11.0), (Y - 5.0) * 0.9)
    floor -= 3.5 * np.exp(-((pool_r / 20.0) ** 2))
    # 谷の壁
    wall = smooth((np.abs(Y) - 42.0) / 48.0)
    rough = 1.0 + 0.25 * fbm(X * 0.05, Y * 0.05)
    valley = floor + (plateau - floor) * wall * rough
    valley = np.minimum(valley, plateau + 4)

    # 崖の面。滝の裏はほぼ垂直（水が岩の外を落ちる）、離れるほど緩やかに
    run = 2.5 + 6.5 * smooth((np.abs(Y) - 14.0) / 20.0)
    t = (X - xe) / run + 0.12 * fbm(Y * 0.2, X * 0.2)
    s = smooth(t)
    h = np.where(X <= xe, plateau_c, plateau_c * (1 - s) + valley * s)
    # 細かい岩の凹凸
    h = h + 0.5 * fbm(X * 0.4, Y * 0.4, 3) * np.where(X > xe - 2, 1.0, 0.3)
    # 遠景の山
    r = np.hypot(X, Y)
    mount = 380.0 * smooth((r - 1300.0) / 1800.0) * (0.6 + 0.8 * (vn(X * 0.0012, Y * 0.0012)))
    return h + mount


# --------------------------------------------------------------------------
# メッシュ作成の補助
# --------------------------------------------------------------------------
def make_mesh_object(name, V, F, collection=None):
    mesh = bpy.data.meshes.new(name)
    V = np.asarray(V, dtype=np.float32)
    F = np.asarray(F, dtype=np.int32)
    mesh.vertices.add(len(V))
    mesh.vertices.foreach_set("co", V.ravel())
    if F.shape[1] == 3:
        nloop = 3
    else:
        nloop = 4
    mesh.loops.add(len(F) * nloop)
    mesh.polygons.add(len(F))
    mesh.loops.foreach_set("vertex_index", F.ravel())
    mesh.polygons.foreach_set("loop_start", np.arange(len(F), dtype=np.int32) * nloop)
    mesh.update()
    mesh.validate()
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def grid_faces(nx, ny):
    i = np.arange(nx - 1)[:, None]
    j = np.arange(ny - 1)[None, :]
    a = (i * ny + j).ravel()
    b = ((i + 1) * ny + j).ravel()
    c = ((i + 1) * ny + j + 1).ravel()
    d = (i * ny + j + 1).ravel()
    return np.stack([a, b, c, d], axis=1)


def smooth_shade(obj):
    for p in obj.data.polygons:
        p.use_smooth = True


def set_attr(obj, name, values):
    attr = obj.data.attributes.new(name, "FLOAT", "POINT")
    attr.data.foreach_set("value", np.asarray(values, dtype=np.float32))


# --------------------------------------------------------------------------
# マテリアルの補助
# --------------------------------------------------------------------------
def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt


def principled(nt, **kw):
    n = nt.nodes.new("ShaderNodeBsdfPrincipled")
    for k, v in kw.items():
        if k in n.inputs:
            n.inputs[k].default_value = v
    return n


def frame_value_node(nt, expr="frame/30"):
    """時間（秒）を返す Value ノード（ドライバで frame に連動）"""
    n = nt.nodes.new("ShaderNodeValue")
    d = n.outputs[0].driver_add("default_value").driver
    d.type = "SCRIPTED"
    d.expression = expr
    return n


def link(nt, a, b):
    nt.links.new(a, b)


# --------------------------------------------------------------------------
# 世界（空と大気）
# --------------------------------------------------------------------------
def setup_world():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    sky = nt.nodes.new("ShaderNodeTexSky")
    # Blender 5 では NISHITA が MULTIPLE_SCATTERING に改名された
    for name in ("MULTIPLE_SCATTERING", "NISHITA"):
        try:
            sky.sky_type = name
            break
        except TypeError:
            continue
    sky.sun_elevation = math.radians(SUN_ELEV)
    sky.sun_rotation = math.radians(SUN_ROT)
    sky.sun_size = math.radians(0.6)
    sky.sun_intensity = 1.0
    sky.air_density = 1.2
    sky.aerosol_density = 1.6   # 旧 dust_density
    sky.ozone_density = 1.0
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    link(nt, sky.outputs["Color"], bg.inputs["Color"])
    link(nt, bg.outputs["Background"], out.inputs["Surface"])
    # ワールドに Volume を付けると、無限遠の空と太陽光がすべて吸収されて真っ暗になる。
    # 霞みは build_haze() の箱で付ける


def build_haze():
    """空気の霞み（奥行きと光の筋）。高さとともに薄くなる"""
    m, nt = new_material("Haze")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(nt, geo.outputs["Position"], sep.inputs["Vector"])
    k = nt.nodes.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    k.inputs[1].default_value = -1.0 / 150.0
    link(nt, sep.outputs["Z"], k.inputs[0])
    ex = nt.nodes.new("ShaderNodeMath")
    ex.operation = "EXPONENT"
    link(nt, k.outputs["Value"], ex.inputs[0])
    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    dens.inputs[1].default_value = 0.00028
    link(nt, ex.outputs["Value"], dens.inputs[0])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.80, 0.88, 1.0, 1)
    vol.inputs["Anisotropy"].default_value = 0.2   # 強すぎると太陽側が白くまぶしくなる
    link(nt, dens.outputs["Value"], vol.inputs["Density"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    link(nt, vol.outputs["Volume"], out.inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 295.0))
    obj = bpy.context.active_object
    obj.name = "Haze"
    obj.scale = (5000.0, 5000.0, 610.0)
    obj.data.materials.append(m)
    obj.visible_shadow = False


# --------------------------------------------------------------------------
# 地形メッシュ
# --------------------------------------------------------------------------
def terrain_material():
    m, nt = new_material("Terrain")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(nt, geo.outputs["Normal"], sep.inputs["Vector"])
    # 緩やかな面は苔と草、急な面は岩
    slope = nt.nodes.new("ShaderNodeMapRange")
    slope.inputs["From Min"].default_value = 0.62
    slope.inputs["From Max"].default_value = 0.86
    link(nt, sep.outputs["Z"], slope.inputs["Value"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.35
    noise.inputs["Detail"].default_value = 8
    link(nt, tex.outputs["Object"], noise.inputs["Vector"])

    def image_box(asset, kind, tile_m, colorspace="sRGB"):
        """Poly Haven のテクスチャを箱投影（崖でも伸びない）で貼る"""
        path = os.path.join(ASSET_DIR, asset, "textures", f"{asset}_{kind}_2k.jpg")
        if not os.path.exists(path):
            path = path.replace(".jpg", ".png")
        if not os.path.exists(path):
            return None
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / tile_m,) * 3
        link(nt, tex.outputs["Object"], mp.inputs["Vector"])
        it = nt.nodes.new("ShaderNodeTexImage")
        it.image = img
        it.projection = "BOX"
        it.projection_blend = 0.3
        link(nt, mp.outputs["Vector"], it.inputs["Vector"])
        return it

    rock = image_box("cliff_side", "diff", 9.0)
    rock_h = image_box("cliff_side", "disp", 9.0, "Non-Color")
    ground = image_box("forest_ground_04", "diff", 3.0)

    # 草地と林床: 林床の写真に、緑の苔の色むらを重ねる
    ramp_g = nt.nodes.new("ShaderNodeValToRGB")
    ramp_g.color_ramp.elements[0].color = (0.020, 0.040, 0.012, 1)
    ramp_g.color_ramp.elements[1].color = (0.055, 0.090, 0.025, 1)
    link(nt, noise.outputs["Fac"], ramp_g.inputs["Fac"])
    green = nt.nodes.new("ShaderNodeMix")
    green.data_type = "RGBA"
    green.blend_type = "MULTIPLY"
    green.inputs["Factor"].default_value = 0.0 if ground is None else 0.35
    link(nt, ramp_g.outputs["Color"], green.inputs[6])
    if ground is not None:
        link(nt, ground.outputs["Color"], green.inputs[7])
        green.blend_type = "MIX"

    # 岩: 写真の岩肌を暗くして、濡れた感じにする
    rock_col = nt.nodes.new("ShaderNodeMix")
    rock_col.data_type = "RGBA"
    rock_col.blend_type = "MULTIPLY"
    rock_col.inputs["Factor"].default_value = 1.0
    rock_col.inputs[7].default_value = (0.17, 0.18, 0.15, 1)   # 濡れて苔むした暗い岩
    if rock is not None:
        link(nt, rock.outputs["Color"], rock_col.inputs[6])
    else:
        rock_col.inputs[6].default_value = (0.1, 0.09, 0.08, 1)

    # 林床の写真は明るすぎるので暗くする
    dark = nt.nodes.new("ShaderNodeMix")
    dark.data_type = "RGBA"
    dark.blend_type = "MULTIPLY"
    dark.inputs["Factor"].default_value = 1.0
    dark.inputs[7].default_value = (0.28, 0.32, 0.24, 1)
    link(nt, green.outputs[2], dark.inputs[6])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    link(nt, slope.outputs["Result"], mix.inputs["Factor"])
    link(nt, rock_col.outputs[2], mix.inputs[6])   # A: 急な面（岩）
    link(nt, dark.outputs[2], mix.inputs[7])       # B: 緩やかな面（草・林床）

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    if rock_h is not None:
        link(nt, rock_h.outputs["Color"], bump.inputs["Height"])
    else:
        link(nt, noise.outputs["Fac"], bump.inputs["Height"])
    bsdf = principled(nt, Roughness=0.8)
    link(nt, mix.outputs[2], bsdf.inputs["Base Color"])
    link(nt, bump.outputs["Normal"], bsdf.inputs["Normal"])
    # 粗さを下げると、急な面に明るい空が浅い角度で映り込んで白く光る。艶はほぼ付けない
    bsdf.inputs["Specular IOR Level"].default_value = 0.3
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.85
    rough.inputs["To Max"].default_value = 0.95
    link(nt, slope.outputs["Result"], rough.inputs["Value"])
    link(nt, rough.outputs["Result"], bsdf.inputs["Roughness"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    link(nt, bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def build_terrain():
    mat = terrain_material()
    # 近景（細かい）
    xs = np.arange(-460, 520.1, 1.6)
    ys = np.arange(-300, 300.1, 1.6)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    H = terrain_height(X, Y)
    V = np.stack([X, Y, H], axis=-1).reshape(-1, 3)
    obj = make_mesh_object("Terrain", V, grid_faces(len(xs), len(ys)))
    smooth_shade(obj)
    obj.data.materials.append(mat)

    # 遠景（粗い）。近景より少し下げて重なりを避ける
    xs = np.arange(-4500, 4500.1, 28.0)
    ys = np.arange(-4500, 4500.1, 28.0)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    H = terrain_height(X, Y) - 2.0
    inside = (X > -470) & (X < 530) & (np.abs(Y) < 310)
    H = np.where(inside, H - 30.0, H)
    V = np.stack([X, Y, H], axis=-1).reshape(-1, 3)
    far = make_mesh_object("TerrainFar", V, grid_faces(len(xs), len(ys)))
    smooth_shade(far)
    far.data.materials.append(mat)
    return obj


# --------------------------------------------------------------------------
# 森
# --------------------------------------------------------------------------
def conifer_template(rng):
    """単位の高さ(1)の針葉樹: 幹 + 円錐5段"""
    V, F, hg, kind = [], [], [], []

    def add_cone(base_z, top_z, r, seg=7):
        base = len(V)
        for k in range(seg):
            a = 2 * math.pi * k / seg + rng.random() * 0.4
            rr = r * (0.85 + 0.3 * rng.random())
            V.append((rr * math.cos(a), rr * math.sin(a), base_z))
            hg.append(base_z)
            kind.append(0)
        V.append((0, 0, top_z))
        hg.append(top_z)
        kind.append(0)
        apex = len(V) - 1
        for k in range(seg):
            F.append((base + k, base + (k + 1) % seg, apex))

    # 幹
    base = len(V)
    for k in range(5):
        a = 2 * math.pi * k / 5
        V.append((0.025 * math.cos(a), 0.025 * math.sin(a), 0.0))
        hg.append(0.0)
        kind.append(1)
        V.append((0.012 * math.cos(a), 0.012 * math.sin(a), 0.55))
        hg.append(0.5)
        kind.append(1)
    for k in range(5):
        a0 = base + 2 * k
        b0 = base + 2 * ((k + 1) % 5)
        F.append((a0, b0, b0 + 1))
        F.append((a0, b0 + 1, a0 + 1))
    for i in range(5):
        bz = 0.10 + 0.155 * i
        add_cone(bz, bz + 0.34, 0.30 * (1 - 0.15 * i))
    return np.array(V), np.array(F), np.array(hg), np.array(kind)


def broadleaf_template(rng):
    V, F, hg, kind = [], [], [], []
    base = len(V)
    for k in range(5):
        a = 2 * math.pi * k / 5
        V.append((0.03 * math.cos(a), 0.03 * math.sin(a), 0.0))
        hg.append(0.0)
        kind.append(1)
        V.append((0.018 * math.cos(a), 0.018 * math.sin(a), 0.5))
        hg.append(0.5)
        kind.append(1)
    for k in range(5):
        a0 = base + 2 * k
        b0 = base + 2 * ((k + 1) % 5)
        F.append((a0, b0, b0 + 1))
        F.append((a0, b0 + 1, a0 + 1))

    def blob(cx, cy, cz, rx, rz, rings=4, seg=8):
        b = len(V)
        V.append((cx, cy, cz + rz))
        hg.append(cz + rz)
        kind.append(0)
        for i in range(1, rings):
            phi = math.pi * i / rings
            for k in range(seg):
                th = 2 * math.pi * k / seg
                n = 0.82 + 0.36 * rng.random()
                V.append((cx + rx * n * math.sin(phi) * math.cos(th),
                          cy + rx * n * math.sin(phi) * math.sin(th),
                          cz + rz * math.cos(phi)))
                hg.append(cz + rz * math.cos(phi))
                kind.append(0)
        V.append((cx, cy, cz - rz))
        hg.append(cz - rz)
        kind.append(0)
        bot = len(V) - 1
        for k in range(seg):
            F.append((b, b + 1 + k, b + 1 + (k + 1) % seg))
        for i in range(rings - 2):
            r0 = b + 1 + i * seg
            r1 = r0 + seg
            for k in range(seg):
                k2 = (k + 1) % seg
                F.append((r0 + k, r1 + k, r1 + k2))
                F.append((r0 + k, r1 + k2, r0 + k2))
        last = b + 1 + (rings - 2) * seg
        for k in range(seg):
            F.append((last + k, bot, last + (k + 1) % seg))

    blob(0.0, 0.0, 0.62, 0.40, 0.30)
    blob(0.22, 0.12, 0.78, 0.30, 0.24)
    blob(-0.20, -0.10, 0.74, 0.28, 0.22)
    return np.array(V), np.array(F), np.array(hg), np.array(kind)


def forest_material():
    m, nt = new_material("Foliage")
    tint = nt.nodes.new("ShaderNodeAttribute")
    tint.attribute_name = "tint"
    hg = nt.nodes.new("ShaderNodeAttribute")
    hg.attribute_name = "hgt"
    kd = nt.nodes.new("ShaderNodeAttribute")
    kd.attribute_name = "kind"

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.008, 0.035, 0.012, 1)
    e = cr.elements.new(0.6)
    e.color = (0.028, 0.085, 0.018, 1)
    cr.elements[2].position = 1.0
    cr.elements[2].color = (0.11, 0.16, 0.02, 1)
    link(nt, tint.outputs["Fac"], ramp.inputs["Fac"])

    shade = nt.nodes.new("ShaderNodeMath")
    shade.operation = "MULTIPLY_ADD"
    shade.inputs[1].default_value = 0.7
    shade.inputs[2].default_value = 0.45
    link(nt, hg.outputs["Fac"], shade.inputs[0])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    link(nt, ramp.outputs["Color"], mul.inputs[6])
    link(nt, shade.outputs["Value"], mul.inputs[7])

    mixk = nt.nodes.new("ShaderNodeMix")
    mixk.data_type = "RGBA"
    link(nt, kd.outputs["Fac"], mixk.inputs["Factor"])
    link(nt, mul.outputs[2], mixk.inputs[6])
    mixk.inputs[7].default_value = (0.03, 0.02, 0.014, 1)

    bsdf = principled(nt, Roughness=0.65)
    bsdf.inputs["Sheen Weight"].default_value = 0.25
    link(nt, mixk.outputs[2], bsdf.inputs["Base Color"])
    # 透過光（逆光で葉が光る）
    trans = nt.nodes.new("ShaderNodeBsdfTranslucent")
    link(nt, mixk.outputs[2], trans.inputs["Color"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.30
    link(nt, bsdf.outputs["BSDF"], mix.inputs[1])
    link(nt, trans.outputs["BSDF"], mix.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    link(nt, mix.outputs["Shader"], out.inputs["Surface"])
    return m


def tree_points(n_candidates, rng):
    """木を置く位置（川、滝壺、崖の面、急斜面を避ける）"""
    px = rng.uniform(-440, 400, n_candidates)
    py = rng.uniform(-260, 260, n_candidates)
    ph = terrain_height(px, py)
    d = 1.0
    hx = terrain_height(px + d, py) - terrain_height(px - d, py)
    hy = terrain_height(px, py + d) - terrain_height(px, py - d)
    slope = np.hypot(hx, hy) / (2 * d)
    xe = lip_x(py)
    on_plateau = px < xe - 4.0
    in_plateau_river = on_plateau & (np.abs(py) < 16.0)   # 枝の張り出しも考えて広めに空ける
    yc = river_y(px)
    in_valley_river = (px > xe) & (np.abs(py - yc) < 11.0)
    in_pool = np.hypot(px - (xe + 11.0), py - 5.0) < 28.0
    near_face = (px >= xe - 4.0) & (px < xe + 14.0) & (ph > 5.0)  # 崖の面
    density = 0.55 + 0.45 * fbm(px * 0.012, py * 0.012, 3)
    ok = (slope < 0.95) & ~in_plateau_river & ~in_valley_river & ~in_pool & ~near_face
    ok &= rng.random(n_candidates) < np.clip(density + 0.2, 0, 1)
    ok &= ph < 120
    idx = np.nonzero(ok)[0]
    return px[idx], py[idx], ph[idx]


def build_forest(n_candidates):
    """簡易な木（素材がないときの代わり）"""
    rng = np.random.default_rng(5)
    tpl = [conifer_template(rng), broadleaf_template(rng)]
    px, py, ph = tree_points(n_candidates, rng)
    idx = np.arange(len(px))
    n = len(idx)
    print(f"[forest] simple trees: {n}")
    kinds = (rng.random(n) < 0.35).astype(int)  # 1: 広葉樹
    height = 9.0 + 8.0 * rng.random(n) ** 1.3
    radius = height * (0.9 + 0.5 * rng.random(n))
    yaw = rng.uniform(0, 2 * math.pi, n)
    tint = rng.random(n)

    Vs, Fs, Hs, Ks, Ts = [], [], [], [], []
    base = 0
    for k, (tv, tf, th, tk) in enumerate(tpl):
        sel = np.nonzero(kinds == k)[0]
        m = len(sel)
        if m == 0:
            continue
        s_xy = (radius[sel] * (1.0 if k == 0 else 0.5))[:, None]
        s_z = height[sel][:, None]
        c, s = np.cos(yaw[sel])[:, None], np.sin(yaw[sel])[:, None]
        x = tv[None, :, 0] * s_xy
        y = tv[None, :, 1] * s_xy
        z = tv[None, :, 2] * s_z
        X = px[idx[sel]][:, None] + x * c - y * s
        Y = py[idx[sel]][:, None] + x * s + y * c
        Z = ph[idx[sel]][:, None] + z - 0.4
        V = np.stack([X, Y, Z], axis=-1).reshape(-1, 3)
        F = (tf[None, :, :] + (np.arange(m) * len(tv) + base)[:, None, None]).reshape(-1, 3)
        Vs.append(V)
        Fs.append(F)
        Hs.append(np.tile(np.clip(th, 0, 1), m))
        Ks.append(np.tile(tk, m))
        Ts.append(np.repeat(tint[sel], len(tv)))
        base += m * len(tv)
    V = np.concatenate(Vs)
    F = np.concatenate(Fs)
    obj = make_mesh_object("Forest", V, F)
    set_attr(obj, "hgt", np.concatenate(Hs))
    set_attr(obj, "kind", np.concatenate(Ks))
    set_attr(obj, "tint", np.concatenate(Ts))
    obj.data.materials.append(forest_material())
    return obj


def load_tree_assets():
    """Poly Haven の木を読み込み、インスタンス元のコレクションに入れる"""
    lib = bpy.data.collections.new("TreeLib")
    bpy.context.scene.collection.children.link(lib)
    loaded = []
    for asset, name, scale_range, weight in TREE_ASSETS:
        path = os.path.join(ASSET_DIR, asset, f"{asset}_2k.blend")
        if not os.path.exists(path):
            continue
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = [name] if name in src.objects else []
        if not dst.objects:
            continue
        o = dst.objects[0]
        o.location = (0, 0, 0)
        lib.objects.link(o)
        loaded.append((o, scale_range, weight))
    # 読み込んだテクスチャのパスを、素材フォルダの絶対パスに直す
    for img in bpy.data.images:
        if img.filepath and not os.path.exists(bpy.path.abspath(img.filepath)):
            base = os.path.basename(img.filepath)
            for asset in {a for a, *_ in TREE_ASSETS}:
                cand = os.path.join(ASSET_DIR, asset, "textures", base)
                if os.path.exists(cand):
                    img.filepath = cand
                    break
    # インスタンス元は表示しない（インスタンスは描画される）
    bpy.context.view_layer.layer_collection.children["TreeLib"].exclude = True
    return lib, loaded


def build_forest_assets(n_candidates):
    lib, loaded = load_tree_assets()
    if not loaded:
        print("[forest] Poly Haven の木が見つからないため、簡易な木を使います")
        bpy.data.collections.remove(lib)
        return build_forest(n_candidates)
    rng = np.random.default_rng(5)
    px, py, ph = tree_points(n_candidates, rng)
    n = len(px)
    w = np.array([l[2] for l in loaded])
    tid = rng.choice(len(loaded), size=n, p=w / w.sum())
    lo = np.array([loaded[i][1][0] for i in tid])
    hi = np.array([loaded[i][1][1] for i in tid])
    scl = lo + (hi - lo) * rng.random(n) ** 1.4
    yaw = rng.uniform(0, 2 * math.pi, n)
    tilt = rng.normal(0, 0.03, (n, 2))
    print(f"[forest] Poly Haven trees: {n} ({', '.join(l[0].name for l in loaded)})")

    # 点群メッシュ（木1本 = 1頂点）に、種類・向き・大きさを属性で持たせる
    V = np.stack([px, py, ph - 0.3], axis=1)
    mesh = bpy.data.meshes.new("ForestPoints")
    mesh.vertices.add(n)
    mesh.vertices.foreach_set("co", V.astype(np.float32).ravel())
    a = mesh.attributes.new("tid", "INT", "POINT")
    a.data.foreach_set("value", tid.astype(np.int32))
    a = mesh.attributes.new("scl", "FLOAT", "POINT")
    a.data.foreach_set("value", scl.astype(np.float32))
    a = mesh.attributes.new("rot", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", np.stack([tilt[:, 0], tilt[:, 1], yaw], 1).astype(np.float32).ravel())
    obj = bpy.data.objects.new("Forest", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Geometry Nodes: Instance on Points（コレクションから種類を選ぶ）
    ng = bpy.data.node_groups.new("ForestInstances", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = ng.nodes, ng.links
    gin = nodes.new("NodeGroupInput")
    gout = nodes.new("NodeGroupOutput")
    col = nodes.new("GeometryNodeCollectionInfo")
    col.inputs["Collection"].default_value = lib
    col.inputs["Separate Children"].default_value = True
    col.inputs["Reset Children"].default_value = True
    col.transform_space = "ORIGINAL"
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True

    def named(name, dtype):
        nd = nodes.new("GeometryNodeInputNamedAttribute")
        nd.data_type = dtype
        nd.inputs["Name"].default_value = name
        return nd.outputs["Attribute"]

    links.new(gin.outputs[0], inst.inputs["Points"])
    links.new(col.outputs[0], inst.inputs["Instance"])
    links.new(named("tid", "INT"), inst.inputs["Instance Index"])
    links.new(named("rot", "FLOAT_VECTOR"), inst.inputs["Rotation"])
    links.new(named("scl", "FLOAT"), inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], gout.inputs[0])
    mod = obj.modifiers.new("Forest", "NODES")
    mod.node_group = ng
    return obj


# --------------------------------------------------------------------------
# 水
# --------------------------------------------------------------------------
def water_material(name, foam_center=None):
    m, nt = new_material(name)
    tex = nt.nodes.new("ShaderNodeTexCoord")
    t = frame_value_node(nt)
    # 流れる細かい波
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(nt, tex.outputs["Object"], sep.inputs["Vector"])
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "MULTIPLY_ADD"
    sub.inputs[1].default_value = -3.0       # 流速（m/s、+X へ流れる）
    link(nt, t.outputs[0], sub.inputs[0])
    link(nt, sep.outputs["X"], sub.inputs[2])
    link(nt, sub.outputs["Value"], comb.inputs["X"])
    link(nt, sep.outputs["Y"], comb.inputs["Y"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.55
    noise.inputs["Detail"].default_value = 6
    link(nt, comb.outputs["Vector"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.3
    link(nt, noise.outputs["Fac"], bump.inputs["Height"])

    bsdf = principled(nt, Roughness=0.06)
    bsdf.inputs["Base Color"].default_value = (0.012, 0.055, 0.050, 1)
    bsdf.inputs["IOR"].default_value = 1.33
    bsdf.inputs["Specular IOR Level"].default_value = 0.6
    link(nt, bump.outputs["Normal"], bsdf.inputs["Normal"])

    shader = bsdf.outputs["BSDF"]
    if foam_center is not None:
        cx, cy, cz = foam_center
        pos = nt.nodes.new("ShaderNodeNewGeometry")
        dist = nt.nodes.new("ShaderNodeVectorMath")
        dist.operation = "DISTANCE"
        dist.inputs[1].default_value = (cx, cy, cz)
        link(nt, pos.outputs["Position"], dist.inputs[0])
        fall = nt.nodes.new("ShaderNodeMapRange")
        fall.inputs["From Min"].default_value = 24.0
        fall.inputs["From Max"].default_value = 4.0
        link(nt, dist.outputs["Value"], fall.inputs["Value"])
        fn = nt.nodes.new("ShaderNodeTexNoise")
        fn.inputs["Scale"].default_value = 1.2
        fn.inputs["Detail"].default_value = 8
        link(nt, tex.outputs["Object"], fn.inputs["Vector"])
        mulf = nt.nodes.new("ShaderNodeMath")
        mulf.operation = "MULTIPLY"
        link(nt, fall.outputs["Result"], mulf.inputs[0])
        link(nt, fn.outputs["Fac"], mulf.inputs[1])
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.18
        ramp.inputs["From Max"].default_value = 0.40
        link(nt, mulf.outputs["Value"], ramp.inputs["Value"])
        foam = principled(nt, Roughness=0.5)
        foam.inputs["Base Color"].default_value = (0.9, 0.95, 0.97, 1)
        mix = nt.nodes.new("ShaderNodeMixShader")
        link(nt, ramp.outputs["Result"], mix.inputs["Fac"])
        link(nt, bsdf.outputs["BSDF"], mix.inputs[1])
        link(nt, foam.outputs["BSDF"], mix.inputs[2])
        shader = mix.outputs["Shader"]
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    link(nt, shader, out.inputs["Surface"])
    return m


def build_water():
    # 谷の川と滝壺（低い水面）
    xs = np.linspace(-5, 520, 120)
    ys = np.linspace(-80, 80, 40)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    V = np.stack([X, Y, np.full_like(X, POOL_WATER)], axis=-1).reshape(-1, 3)
    low = make_mesh_object("RiverWater", V, grid_faces(len(xs), len(ys)))
    low.data.materials.append(water_material("RiverWater", foam_center=(lip_x(0) + 7.0, 3.0, POOL_WATER)))

    # 台地の川（滝の上流）
    xs = np.linspace(-440, 6, 120)
    ys = np.linspace(-16, 16, 12)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    X = np.minimum(X, lip_x(Y) + 0.3)   # 崖の縁で水面を切る（空中に浮かないように）
    Z = np.full_like(X, WATER_TOP)
    V = np.stack([X, Y, Z], axis=-1).reshape(-1, 3)
    up = make_mesh_object("PlateauWater", V, grid_faces(len(xs), len(ys)))
    up.data.materials.append(water_material("PlateauWater"))


def waterfall_material(name, seed, alpha_min, alpha_max, speed_scale):
    """滝の水。alpha_min/max で筋のすき間の抜け具合を決める"""
    m, nt = new_material(name)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(nt, geo.outputs["Position"], sep.inputs["Vector"])
    t = frame_value_node(nt)

    # 縦に流れる筋（z を引き伸ばし、時間で下へ流す）
    def streak(scale_y, scale_z, speed, offset):
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        my = nt.nodes.new("ShaderNodeMath")
        my.operation = "MULTIPLY"
        my.inputs[1].default_value = scale_y
        link(nt, sep.outputs["Y"], my.inputs[0])
        mz = nt.nodes.new("ShaderNodeMath")
        mz.operation = "MULTIPLY_ADD"
        mz.inputs[1].default_value = scale_z
        link(nt, sep.outputs["Z"], mz.inputs[0])
        ts = nt.nodes.new("ShaderNodeMath")
        ts.operation = "MULTIPLY"
        ts.inputs[1].default_value = speed * speed_scale
        link(nt, t.outputs[0], ts.inputs[0])
        link(nt, ts.outputs["Value"], mz.inputs[2])
        link(nt, my.outputs["Value"], comb.inputs["X"])
        link(nt, mz.outputs["Value"], comb.inputs["Z"])
        comb.inputs["Y"].default_value = float(offset)   # 層ごとに模様をずらす（固定値）
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = 5
        n.inputs["Roughness"].default_value = 0.6
        link(nt, comb.outputs["Vector"], n.inputs["Vector"])
        return n

    s1 = streak(1.2, 0.16, 1.4, seed)          # 太い水の束（長さ数m）
    s2 = streak(3.5, 0.45, 2.2, seed + 3.7)    # 細かい筋
    mixs = nt.nodes.new("ShaderNodeMath")
    mixs.operation = "MULTIPLY"
    link(nt, s1.outputs["Fac"], mixs.inputs[0])
    link(nt, s2.outputs["Fac"], mixs.inputs[1])
    # 下ほど白く泡立つ
    foam = nt.nodes.new("ShaderNodeMapRange")
    foam.inputs["From Min"].default_value = 10.0
    foam.inputs["From Max"].default_value = 0.0
    foam.inputs["To Max"].default_value = 0.35
    link(nt, sep.outputs["Z"], foam.inputs["Value"])
    addf = nt.nodes.new("ShaderNodeMath")
    addf.operation = "ADD"
    link(nt, mixs.outputs["Value"], addf.inputs[0])
    link(nt, foam.outputs["Result"], addf.inputs[1])
    addf.inputs[1].default_value = 0.0
    alpha = nt.nodes.new("ShaderNodeMapRange")
    alpha.inputs["From Min"].default_value = 0.16
    alpha.inputs["From Max"].default_value = 0.30
    alpha.inputs["To Min"].default_value = alpha_min
    alpha.inputs["To Max"].default_value = alpha_max
    link(nt, addf.outputs["Value"], alpha.inputs["Value"])

    # 筋の濃いところは白い泡、薄いところは青灰色の透けた水
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.20
    cr.elements[0].color = (0.10, 0.14, 0.15, 1)
    cr.elements[1].position = 0.36
    cr.elements[1].color = (0.62, 0.66, 0.68, 1)
    link(nt, addf.outputs["Value"], ramp.inputs["Fac"])
    white = principled(nt, Roughness=0.3)
    link(nt, ramp.outputs["Color"], white.inputs["Base Color"])
    white.inputs["Specular IOR Level"].default_value = 0.7
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.2
    link(nt, s2.outputs["Fac"], bump.inputs["Height"])
    link(nt, bump.outputs["Normal"], white.inputs["Normal"])
    trans = nt.nodes.new("ShaderNodeBsdfTranslucent")
    link(nt, ramp.outputs["Color"], trans.inputs["Color"])
    mix_t = nt.nodes.new("ShaderNodeMixShader")
    mix_t.inputs["Fac"].default_value = 0.45
    link(nt, white.outputs["BSDF"], mix_t.inputs[1])
    link(nt, trans.outputs["BSDF"], mix_t.inputs[2])
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_a = nt.nodes.new("ShaderNodeMixShader")
    link(nt, alpha.outputs["Result"], mix_a.inputs["Fac"])
    link(nt, clear.outputs["BSDF"], mix_a.inputs[1])
    link(nt, mix_t.outputs["Shader"], mix_a.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    link(nt, mix_a.outputs["Shader"], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    return m


def curtain_x(y, z):
    """滝の水の x 位置。縁から放物線状に張り出し、崖の面に沿って落ちる"""
    u = np.clip((WATER_TOP - z) / (WATER_TOP + 1.0), 0, 1)
    off = 0.3 + 3.8 * np.sqrt(u) * (1 - u) ** 1.2 + 3.5 * u   # 上端は台地の水面の端につなげる
    return lip_x(y) + off


def build_waterfall():
    """奥の層（ほぼ不透明）と手前の層（筋のすき間が抜ける）の2枚で厚みを出す"""
    layers = [
        # 名前, 崖からの追加の距離, 模様のずれ, 不透明度の範囲, 流速の倍率
        ("Waterfall", 0.0, 0.0, 0.55, 1.0, 1.0),
        ("WaterfallFront", 0.9, 11.0, 0.0, 0.95, 1.25),
    ]
    ys = np.linspace(-12.2, 12.2, 90)
    zs = np.linspace(WATER_TOP, -0.8, 150)
    Y, Z = np.meshgrid(ys, zs, indexing="ij")
    fall = np.clip((WATER_TOP - Z) / 20, 0, 1)
    for name, extra, seed, a0, a1, sp in layers:
        X = curtain_x(Y, Z) + extra * fall
        # 水の厚みのうねり
        X = X + 0.45 * fbm(Y * 0.5 + seed, Z * 0.15, 3) * fall
        # 下へ行くほど横に広がる
        Yf = Y * (1 + 0.06 * np.clip((WATER_TOP - Z) / WATER_TOP, 0, 1))
        V = np.stack([X, Yf, Z], axis=-1).reshape(-1, 3)
        obj = make_mesh_object(name, V, grid_faces(len(ys), len(zs)))
        smooth_shade(obj)
        obj.data.materials.append(waterfall_material(name, seed, a0, a1, sp))
        obj.visible_shadow = name == "Waterfall"


def mist_material():
    m, nt = new_material("Mist")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(nt, geo.outputs["Position"], sep.inputs["Vector"])
    t = frame_value_node(nt)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "MULTIPLY_ADD"
    sub.inputs[1].default_value = -2.0  # 霧は上へ立ち上る
    link(nt, t.outputs[0], sub.inputs[0])
    link(nt, sep.outputs["Z"], sub.inputs[2])
    link(nt, sep.outputs["X"], comb.inputs["X"])
    link(nt, sep.outputs["Y"], comb.inputs["Y"])
    link(nt, sub.outputs["Value"], comb.inputs["Z"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.15
    noise.inputs["Detail"].default_value = 6
    link(nt, comb.outputs["Vector"], noise.inputs["Vector"])
    rng_ = nt.nodes.new("ShaderNodeMapRange")   # まだらにする（薄いところは抜ける）
    rng_.inputs["From Min"].default_value = 0.48
    rng_.inputs["From Max"].default_value = 0.72
    link(nt, noise.outputs["Fac"], rng_.inputs["Value"])
    # 高さと滝壺からの距離で薄くなる
    hgt = nt.nodes.new("ShaderNodeMapRange")
    hgt.inputs["From Min"].default_value = 32.0
    hgt.inputs["From Max"].default_value = 0.0
    link(nt, sep.outputs["Z"], hgt.inputs["Value"])
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (lip_x(0) + 8.0, 3.0, 4.0)
    link(nt, geo.outputs["Position"], dist.inputs[0])
    fall = nt.nodes.new("ShaderNodeMapRange")
    fall.inputs["From Min"].default_value = 55.0
    fall.inputs["From Max"].default_value = 8.0
    link(nt, dist.outputs["Value"], fall.inputs["Value"])
    m1 = nt.nodes.new("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    link(nt, rng_.outputs["Result"], m1.inputs[0])
    link(nt, hgt.outputs["Result"], m1.inputs[1])
    m2 = nt.nodes.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    m2.inputs[1].default_value = 0.010
    link(nt, m1.outputs["Value"], m2.inputs[0])
    m3 = nt.nodes.new("ShaderNodeMath")
    m3.operation = "MULTIPLY"
    link(nt, m2.outputs["Value"], m3.inputs[0])
    link(nt, fall.outputs["Result"], m3.inputs[1])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.95, 0.98, 1.0, 1)
    vol.inputs["Anisotropy"].default_value = 0.6
    link(nt, m3.outputs["Value"], vol.inputs["Density"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    link(nt, vol.outputs["Volume"], out.inputs["Volume"])
    return m


def build_mist():
    xe = float(lip_x(0))
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(xe + 22.0, 0.0, 14.0))
    obj = bpy.context.active_object
    obj.name = "Mist"
    obj.scale = (90.0, 70.0, 34.0)
    obj.data.materials.append(mist_material())
    obj.visible_shadow = False


# --------------------------------------------------------------------------
# 機体
# --------------------------------------------------------------------------
def build_drone():
    bpy.ops.wm.stl_import(filepath=STL)
    src = bpy.context.selected_objects[0]
    src.name = "avata2_src"
    bpy.context.view_layer.objects.active = src
    src.scale = (0.001, 0.001, 0.001)
    bpy.ops.object.transform_apply(scale=True)
    # 独立パーツに分ける
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")
    parts = [o for o in bpy.context.scene.objects if o.name.startswith("avata2_src")]
    props, body_parts = [], []
    for o in parts:
        n = len(o.data.vertices)
        co = np.array([v.co for v in o.data.vertices])
        c = co.mean(axis=0)
        if n == 3568 and abs(c[2] - (-0.0125)) < 0.004:
            props.append(o)
        else:
            body_parts.append(o)
    print(f"[drone] parts={len(parts)} props={len(props)}")

    # 機体を1つに結合
    bpy.ops.object.select_all(action="DESELECT")
    for o in body_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_parts[0]
    bpy.ops.object.join()
    body = bpy.context.active_object
    body.name = "Avata2_Body"

    # 全体の中心を求め、原点に合わせる（機首は -Y、上は +Z）
    allv = np.concatenate([np.array([v.co for v in o.data.vertices]) for o in [body] + props])
    center = (allv.min(axis=0) + allv.max(axis=0)) / 2
    model = bpy.data.objects.new("DroneModel", None)
    bpy.context.scene.collection.objects.link(model)
    model.rotation_euler = (0, 0, math.radians(90))   # 機首を +X に向ける
    rig = bpy.data.objects.new("DroneRig", None)
    bpy.context.scene.collection.objects.link(rig)
    model.parent = rig

    body_mat, nt = new_material("DroneBody")
    bsdf = principled(nt, Roughness=0.34)
    bsdf.inputs["Base Color"].default_value = (0.045, 0.048, 0.052, 1)
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.15
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    link(nt, bsdf.outputs["BSDF"], out.inputs["Surface"])
    body.data.materials.append(body_mat)
    smooth_shade(body)
    body.location = -Vector(center)
    body.parent = model
    bpy.context.view_layer.update()

    # プロペラ：実物は高速回転で円盤状にぼやけるため、羽は隠して半透明の円盤にする
    disc_mat, nt = new_material("PropDisc")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    dk = principled(nt, Roughness=0.5)
    dk.inputs["Base Color"].default_value = (0.02, 0.022, 0.025, 1)
    mx = nt.nodes.new("ShaderNodeMixShader")
    mx.inputs["Fac"].default_value = 0.30
    link(nt, tr.outputs["BSDF"], mx.inputs[1])
    link(nt, dk.outputs["BSDF"], mx.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    link(nt, mx.outputs["Shader"], out.inputs["Surface"])
    disc_mat.surface_render_method = "BLENDED"
    for i, p in enumerate(props):
        co = np.array([v.co for v in p.data.vertices])
        top = co[:, 2] > co[:, 2].max() - 0.002
        hub = co[top][:, :2].mean(axis=0)
        radius = float(np.hypot(co[:, 0] - hub[0], co[:, 1] - hub[1]).max())
        z = float(co[:, 2].mean())
        p.hide_render = True
        p.hide_viewport = True
        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=radius, fill_type="NGON",
                                           location=(hub[0] - center[0], hub[1] - center[1], z - center[2]))
        d = bpy.context.active_object
        d.name = f"PropDisc{i}"
        d.data.materials.append(disc_mat)
        d.parent = model
        d.visible_shadow = False
        p.parent = model
        p.location = -Vector(center)
    return rig


# --------------------------------------------------------------------------
# 飛行経路
# --------------------------------------------------------------------------
def gaussian_smooth(a, sigma):
    if sigma <= 0:
        return a
    r = int(sigma * 3) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    pad = np.pad(a, ((r, r), (0, 0)), mode="edge")
    return np.stack([np.convolve(pad[:, i], k, mode="valid") for i in range(a.shape[1])], axis=1)


def hermite_path(times, pts, t_eval):
    times = np.asarray(times, float)
    pts = np.asarray(pts, float)
    m = np.zeros_like(pts)
    for i in range(len(pts)):
        a = max(i - 1, 0)
        b = min(i + 1, len(pts) - 1)
        m[i] = (pts[b] - pts[a]) / (times[b] - times[a])
    out = np.zeros((len(t_eval), 3))
    for n, t in enumerate(t_eval):
        i = int(np.clip(np.searchsorted(times, t) - 1, 0, len(times) - 2))
        h = times[i + 1] - times[i]
        s = (t - times[i]) / h
        h00 = 2 * s**3 - 3 * s**2 + 1
        h10 = s**3 - 2 * s**2 + s
        h01 = -2 * s**3 + 3 * s**2
        h11 = s**3 - s**2
        out[n] = h00 * pts[i] + h10 * h * m[i] + h01 * pts[i + 1] + h11 * h * m[i + 1]
    return out


def waypoints():
    """4幕構成: 溜め(0-2.6s 高空から降下) / 行動(2.6-5.1s 森の川を抜けて崖へ) /
    反応(5.1-8.3s 滝の前を斜めに降下) / 解決(8.3-12s 水面すれすれで川沿いに去る)"""
    xe = float(lip_x(-5))
    return [
        (0.0, (-175.0, -2.0, 128.0)),
        (2.6, (-80.0, -3.0, 66.0)),
        (4.2, (xe - 14.0, -5.0, 61.4)),
        # 予備動作: 縁の手前で少し減速し、わずかに浮く
        (4.75, (xe + 0.5, -5.0, 62.4)),
        (5.1, (xe + 6.0, -4.5, 60.2)),
        (5.8, (xe + 9.5, -1.5, 44.0)),
        (6.8, (xe + 10.5, 3.5, 23.0)),
        (7.7, (xe + 10.0, 8.5, 7.5)),
        (8.3, (xe + 20.0, 12.0, 1.4)),
        (9.2, (50.0, float(river_y(50.0)) - 1.0, 0.6)),
        (10.6, (96.0, float(river_y(96.0)), 0.6)),
        (12.0, (150.0, float(river_y(150.0)), 0.8)),
    ]


def eased_interp(t, keys):
    """キー間を smoothstep でつなぐ（直線補間を避ける）"""
    ts = np.array([k[0] for k in keys])
    vals = np.array([k[1] for k in keys], dtype=float)
    t = np.asarray(t, float)
    i = np.clip(np.searchsorted(ts, t, side="right") - 1, 0, len(ts) - 2)
    u = smooth((t - ts[i]) / (ts[i + 1] - ts[i]))
    if vals.ndim == 1:
        return vals[i] + (vals[i + 1] - vals[i]) * u
    return vals[i] + (vals[i + 1] - vals[i]) * u[:, None]


def camera_offsets(t):
    """追従カメラの位置（機体から見て 後方, 上, 右）"""
    return eased_interp(t, [
        (0.0, (1.6, 0.55, 0.0)),
        (4.0, (1.4, 0.45, 0.0)),
        (4.75, (2.0, 0.8, 0.0)),
        # 見せ場: 崖の縁を越えた瞬間に後ろ上方へ引き、滝と谷を見せる
        (5.3, (5.5, 3.5, 0.0)),
        (8.4, (2.0, 0.6, 0.0)),
        (9.6, (1.35, 0.35, 0.0)),
        (10.3, (1.4, 0.35, 0.0)),
        # 退場: 機体が加速してカメラから離れ、川の先へ小さくなる（後半ほど速く離れる）
        (11.1, (2.6, 0.45, 0.0)),
        (12.0, (9.0, 0.9, 0.0)),
    ])


def camera_world_weight(t):
    """滝の場面だけ、カメラを崖から離れた空中（滝の正面側）へ回り込ませる"""
    return eased_interp(t, [(0.0, 0.0), (5.3, 0.0), (6.2, 1.0), (7.5, 1.0), (8.9, 0.0), (12.0, 0.0)])


def dive_attitude(t):
    """滝の前の降下中の姿勢。機首は谷の下流側を向き、縁を越えたら大きく下げ、
    谷底へ向けて徐々に持ち上げる（下げは素早く、持ち上げは長く）"""
    weight = eased_interp(t, [(0.0, 0.0), (4.85, 0.0), (5.2, 1.0), (7.9, 1.0), (8.6, 0.0), (12.0, 0.0)])
    pitch = eased_interp(t, [(0.0, 0.35), (5.0, 0.35), (5.45, 1.22), (6.3, 1.12),
                             (7.4, 0.80), (8.3, 0.38), (12.0, 0.38)])
    yaw = 0.3   # 下流（+X）から、横に流れる側へ少しだけ向ける
    return weight, pitch, yaw


WORLD_CAM_OFFSET = np.array([2.6, -1.3, 0.8])   # 機体からの相対位置（+X が崖から離れる側）


def build_animation(rig):
    scene = bpy.context.scene
    n = N_FRAMES + 1
    tt = np.arange(n) / FPS
    wp = waypoints()
    P = hermite_path([w[0] for w in wp], [w[1] for w in wp], tt)
    P_s = gaussian_smooth(P, 1.5)
    V = np.gradient(P_s, 1.0 / FPS, axis=0)
    V_s = gaussian_smooth(V, 3.0)
    speed = np.linalg.norm(V_s, axis=1)
    vh = np.hypot(V_s[:, 0], V_s[:, 1])
    yaw = np.unwrap(np.arctan2(V_s[:, 1], V_s[:, 0]))
    pitch = np.arctan2(-V_s[:, 2], np.maximum(vh, 1e-3))
    pitch = pitch + 0.33 * np.clip(vh / 24.0, 0, 1)    # 巡航時の前傾
    yawrate = np.gradient(yaw, 1.0 / FPS)
    roll = -np.arctan(vh * yawrate / 9.81) * 0.9
    roll = np.clip(roll, -1.0, 1.0)
    roll = gaussian_smooth(roll[:, None], 2.0)[:, 0]
    pitch = gaussian_smooth(pitch[:, None], 2.0)[:, 0]
    # 降下中は速度の向きから姿勢を決めない（真下に近い速度で向きがふらつくため）
    dw, dpitch, dyaw = dive_attitude(tt)
    yaw = yaw * (1 - dw) + dyaw * dw
    pitch = pitch * (1 - dw) + dpitch * dw
    roll = roll * (1 - dw)

    rig.rotation_mode = "ZYX"
    for f in range(n):
        frame = f + 1
        rig.location = P_s[f]
        rig.rotation_euler = (roll[f], pitch[f], yaw[f])
        rig.keyframe_insert("location", frame=frame)
        rig.keyframe_insert("rotation_euler", frame=frame)

    # ---- カメラ ----
    fwd = V_s / np.maximum(speed, 1e-3)[:, None]
    fwd = gaussian_smooth(fwd, 5.0)
    fwd /= np.linalg.norm(fwd, axis=1)[:, None]
    up_w = np.array([0, 0, 1.0])
    right = np.cross(fwd, up_w)
    right /= np.maximum(np.linalg.norm(right, axis=1), 1e-3)[:, None]
    upv = np.cross(right, fwd)
    off = camera_offsets(tt)
    chase = P_s - fwd * off[:, 0:1] + upv * off[:, 1:2] + right * off[:, 2:3]
    w = camera_world_weight(tt)[:, None]
    C = chase * (1 - w) + (P_s + WORLD_CAM_OFFSET) * w
    C = gaussian_smooth(C, 3.0)
    # 注視点: 追従中は少し先、滝の場面では機体そのもの
    L = P_s + fwd * (1.0 * (1 - w))

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 24.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 20000.0
    cam = bpy.data.objects.new("Camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    target = bpy.data.objects.new("CamTarget", None)
    scene.collection.objects.link(target)
    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    rng = np.random.default_rng(2)
    shake = gaussian_smooth(rng.standard_normal((n, 3)), 1.2) * 0.012
    for f in range(n):
        frame = f + 1
        cam.location = C[f] + shake[f]
        cam.keyframe_insert("location", frame=frame)
        target.location = L[f]
        target.keyframe_insert("location", frame=frame)

    # 動きの確認用ログ
    for sec in (0, 3, 4.5, 6, 8, 9.5, 11.5):
        f = min(int(sec * FPS), n - 1)
        gz = float(terrain_height(P_s[f, 0], P_s[f, 1]))
        print(f"[path] t={sec:4.1f}s pos=({P_s[f,0]:7.1f},{P_s[f,1]:6.1f},{P_s[f,2]:6.1f}) "
              f"ground={gz:6.1f} speed={speed[f]:5.1f}m/s")
    return cam


# --------------------------------------------------------------------------
# レンダー設定
# --------------------------------------------------------------------------
def setup_render(args):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 6
    scene.cycles.volume_bounces = 1
    scene.cycles.volume_step_rate = 2.0
    scene.cycles.use_adaptive_sampling = True
    scene.render.resolution_x = args.width
    scene.render.resolution_y = int(round(args.width * 9 / 16))
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = N_FRAMES + 1
    scene.render.use_motion_blur = True
    for holder in (scene.render, scene.cycles):
        if hasattr(holder, "motion_blur_position"):
            holder.motion_blur_position = "CENTER"
    scene.render.motion_blur_shutter = 0.5
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.6   # 太陽に向かう逆光で白飛びしないように
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "8"


def main():
    args = parse_args()
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_world()
    build_terrain()
    if args.simple_trees:
        build_forest(args.trees)
    else:
        build_forest_assets(args.trees)
    build_water()
    build_waterfall()
    build_mist()
    build_haze()
    rig = build_drone()
    build_animation(rig)
    setup_render(args)
    for name in filter(None, args.hide.split(",")):
        bpy.data.objects[name].hide_render = True
    print(f"[build] {time.time() - t0:.1f}s")

    if args.save:
        os.makedirs(os.path.dirname(os.path.abspath(args.save)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))
    scene = bpy.context.scene
    if args.anim:
        scene.frame_start = args.start + 1
        scene.frame_end = args.end + 1
        scene.render.filepath = args.out
        bpy.ops.render.render(animation=True)
    elif args.frames:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        for f in [int(x) for x in args.frames.split(",")]:
            scene.frame_set(f + 1)
            scene.render.filepath = f"{args.out}_{f:03d}.png"
            t1 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"[render] frame {f}: {time.time() - t1:.1f}s")
    print(f"[done] {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
