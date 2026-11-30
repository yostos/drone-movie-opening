"""シーン2（森→滝→川）の効果音を作る。BGM なし。

環境音とヒュー音は FPV Core SFX の素材を使い、ドローンのモーター音は合成する。
素材はリポジトリに含めない（再配布できないため）。

使い方:
  .venv/bin/python blender/make_audio.py build/blender/scene2-audio.wav
  素材の場所を変える場合: SFX_DIR=/path/to/FPV\\ Core\\ SFX .venv/bin/python blender/make_audio.py out.wav

映像のタイミング（blender/build_scene.py の waypoints / camera_offsets / dive_attitude）を
変えたら、下の EVENTS とモーター音の曲線も合わせて直す。
"""
import os
import subprocess
import sys
import wave

import numpy as np

OUT = sys.argv[1]
SFX_DIR = os.environ.get("SFX_DIR", "/Users/yostos/Movies/Drone/Asset/FPV Core SFX")

SR = 48000
DUR = 12.0
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(3)

# 映像の出来事（秒）
EVENTS = {
    "tree_pass": [1.1, 2.2, 3.2],   # 岸の木々の脇を抜ける
    "riser_end": 4.95,              # 崖の縁を越える
    "lip": 4.95,
    "dive": 5.35,                   # 機首を下げて降下に入る
    "pull_up": 7.6,                 # 機首を持ち上げる
    "touch": 8.35,                  # 水面すれすれに降りる
    "away": 11.0,                   # 機体がカメラから離れていく
}


def load(rel, start=0.0, length=None):
    """素材を 48kHz ステレオの float に読み込む"""
    path = os.path.join(SFX_DIR, rel)
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start), "-i", path]
    if length:
        cmd += ["-t", str(length)]
    cmd += ["-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def ramp(points):
    xs, ys = zip(*points)
    return np.interp(t, xs, ys)


def smooth_ramp(points):
    """キーの間を smoothstep でつなぐ音量カーブ"""
    xs = np.array([p[0] for p in points])
    ys = np.array([p[1] for p in points])
    i = np.clip(np.searchsorted(xs, t, side="right") - 1, 0, len(xs) - 2)
    u = np.clip((t - xs[i]) / (xs[i + 1] - xs[i]), 0, 1)
    u = u * u * (3 - 2 * u)
    return ys[i] + (ys[i + 1] - ys[i]) * u


mix = np.zeros((N, 2))


def place(sig, at, gain=1.0):
    i0 = int(at * SR)
    a = max(i0, 0)
    b = min(i0 + len(sig), N)
    if b > a:
        mix[a:b] += sig[a - i0:b - i0] * gain


def place_peak(rel, peak_at, gain):
    """音の山（包絡の最大）が peak_at に来るように置く"""
    sig = load(rel)
    env = np.convolve(np.abs(sig).mean(axis=1), np.ones(2400) / 2400, mode="same")
    peak = int(np.argmax(env))
    place(sig, peak_at - peak / SR, gain)


def lp(x, w):
    return np.convolve(x, np.ones(w) / w, mode="same")


# ---- 環境音 -------------------------------------------------------------
forest = load("Core Ambience/Forest Ambience 1 (Wind, Trees, Birds, Insects).wav", 20.0, DUR)
falls = load("Core Ambience/Waterfall Ambience 1 (Large).wav", 8.0, DUR)
river = load("Core Ambience/Forest Ambience 4 (River, Birds, Trees).wav", 12.0, DUR)
mix[: len(forest)] += forest * smooth_ramp([(0, 0.55), (4.3, 0.55), (5.4, 0.08), (12, 0.08)])[:, None]
# 水の音は滝との距離で決める: 森ではほぼ聞こえず、近づくにつれ大きく、
# 降下中と水面に降りた直後が最大、川を下るにつれて小さく
# （森の場面で大きく聞こえるのはモーター音。滝の場面はモーターが下がるので、滝を強めに上げる）
mix[: len(falls)] += falls * smooth_ramp([(0, 0.03), (3.0, 0.08), (4.5, 0.6), (5.3, 2.0), (8.0, 2.6),
                                          (9.0, 2.0), (10.5, 0.7), (12, 0.22)])[:, None]
mix[: len(river)] += river * smooth_ramp([(0, 0.0), (7.8, 0.0), (8.8, 0.55), (10.5, 0.4),
                                          (12, 0.25)])[:, None]

# ---- ヒュー音 ------------------------------------------------------------
for k, at in enumerate(EVENTS["tree_pass"]):
    place_peak(f"Core Whoosh/Subtle Whoosh {k + 1}.wav", at, 0.35)
place_peak("Core Risers/Riser 1.wav", EVENTS["riser_end"], 0.22)
place_peak("Core Whoosh/Deep Whoosh 1.wav", EVENTS["lip"], 0.75)
place_peak("Core Whoosh/Agressive Whoosh 1.wav", EVENTS["dive"], 0.55)
place_peak("Core Whoosh/Whoosh 1.wav", EVENTS["touch"], 0.6)
place_peak("Core Whoosh/Light Whoosh 1.wav", EVENTS["away"], 0.35)

# ---- ドローンのモーター音（合成） ----------------------------------------
# 音程はアクセル量。縁の手前で戻して溜め、降下中は低く、持ち上げで一気に上げる
motor_f = smooth_ramp([
    (0.0, 610), (4.3, 640), (4.85, 470),        # 溜め: アクセルを戻す
    (5.3, 430), (7.3, 450),                     # 降下: 低め
    (8.1, 860),                                 # 持ち上げ: アクセルを入れる
    (9.0, 720), (10.4, 760), (12.0, 790),
])
# 機体が離れていくときのドップラー（遠ざかるほど低く聞こえる）
away = smooth_ramp([(0, 0), (10.4, 0), (12, 1)])
motor_f = motor_f * (1 - 0.08 * away)
motor_f = motor_f * (1 + 0.004 * np.sin(2 * np.pi * 6.0 * t))
phase = 2 * np.pi * np.cumsum(motor_f) / SR
motor = np.zeros(N)
for detune in (0.97, 0.99, 1.01, 1.03):
    ph = phase * detune
    motor += np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph) + 0.12 * np.sin(5 * ph)
motor /= 4
motor *= 1 + 0.15 * np.sin(phase * 0.25)  # 羽の通過による揺らぎ
noise = rng.standard_normal(N)
wash = lp(noise, 6) - lp(noise, 60)  # プロペラの風切り
wash = wash / np.std(wash)
throttle = (motor_f - 400) / 460
motor_sig = motor * 0.55 + wash * (0.25 + 0.35 * throttle)
# 距離による音量（カメラと機体の距離。終盤は 1.4m → 9m に離れる）
dist = smooth_ramp([(0, 1.6), (4.0, 1.5), (5.3, 6.0), (6.2, 2.9), (8.4, 2.1), (9.6, 1.4),
                    (10.3, 1.4), (11.1, 2.6), (12.0, 9.0)])
motor_gain = 0.20 * (1.5 / dist) ** 0.9
mix += (motor_sig * motor_gain)[:, None]

# ---- 仕上げ ---------------------------------------------------------------
fade = ramp([(0, 0), (0.25, 1), (DUR - 0.6, 1), (DUR, 0)])
mix *= fade[:, None]
mix = np.tanh(mix * 1.2)
mix = mix / np.max(np.abs(mix)) * 0.89

pcm = (mix * 32767).astype("<i2")
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print(f"wrote {OUT}: {DUR:.1f}s")
