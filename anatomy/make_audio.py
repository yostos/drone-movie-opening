"""シーン3（Avata 2 の分解図）の効果音を作る。BGM なし。

ヒュー音とヒット音は FPV Core SFX の素材を使い、クリック、サーボ、モーター、
電子音は合成する。素材はリポジトリに含めない（再配布できないため）。

使い方:
  .venv/bin/python anatomy/make_audio.py anatomy/out/scene3-audio.wav
  素材の場所を変える場合: SFX_DIR=/path/to/FPV\\ Core\\ SFX .venv/bin/python anatomy/make_audio.py out.wav

タイミングは motion/timeline.mjs の BASE_KEYS（10秒）に合わせている。
キーを変えたら EVENTS も合わせて直す。
"""
import os
import subprocess
import sys
import wave

import numpy as np

OUT = sys.argv[1]
SFX_DIR = os.environ.get("SFX_DIR", "/Users/yostos/Movies/Drone/Asset/FPV Core SFX")

SR = 48000
DUR = 10.0
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(5)

EVENTS = {
    "tumble": 0.9,                       # 回転の速さのピーク
    "whips": [1.84, 2.88, 4.12, 5.04],   # 素早い振り（0.24秒の中央）
    "tilt": (1.96, 2.76),                # ジンバルが傾く
    "spin": (3.0, 4.0),                  # プロペラが回る
    "leds": [4.42, 4.54, 4.66, 4.78],    # 残量 LED
    "batt_out": (5.16, 5.95),            # バッテリーが抜ける
    "batt_in": (5.95, 6.4),              # 戻る
    "explode": (6.93, 7.33),
    "implode": (8.25, 8.9),
    "hero": 8.9,
}

mix = np.zeros((N, 2))


def load(rel):
    path = os.path.join(SFX_DIR, rel)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def place(sig, at, gain=1.0, pan=0.0):
    if sig.ndim == 1:
        a = (pan + 1) * np.pi / 4
        sig = np.stack([sig * np.cos(a), sig * np.sin(a)], axis=1) * np.sqrt(2)
    i0 = int(at * SR)
    a = max(i0, 0)
    b = min(i0 + len(sig), N)
    if b > a:
        mix[a:b] += sig[a - i0:b - i0] * gain


def place_peak(rel, peak_at, gain, reverse=False, length=None):
    """音の山が peak_at に来るように置く"""
    sig = load(rel)
    if length:
        sig = sig[: int(length * SR)]
        fade = np.minimum(1, np.linspace(len(sig) / (0.15 * SR), 0, len(sig)))
        sig = sig * fade[:, None]
    if reverse:
        sig = sig[::-1]
    env = np.convolve(np.abs(sig).mean(axis=1), np.ones(1200) / 1200, mode="same")
    place(sig, peak_at - int(np.argmax(env)) / SR, gain)


def click(freq=3200, decay=900, length=0.03, noise=0.6):
    """小さなプラスチックのクリック"""
    n = int(length * SR)
    tt = np.arange(n) / SR
    s = np.sin(2 * np.pi * freq * tt) * np.exp(-tt * decay)
    s += noise * rng.standard_normal(n) * np.exp(-tt * decay * 1.6)
    body = np.sin(2 * np.pi * freq * 0.27 * tt) * np.exp(-tt * decay * 0.4) * 0.5
    return (s + body) / 2


def tone(freq, length, attack=0.004, release=0.05):
    n = int(length * SR)
    tt = np.arange(n) / SR
    env = np.minimum(1, tt / attack) * np.minimum(1, (length - tt) / release)
    return np.sin(2 * np.pi * freq * tt) * env


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ---- ヒュー音 -------------------------------------------------------------
place_peak("Core Whoosh/Subtle Whoosh 3.wav", EVENTS["tumble"], 0.5)
for k, at in enumerate(EVENTS["whips"]):
    place_peak(f"Core Whoosh/Light Whoosh {k + 2}.wav", at, 0.38, length=1.2)

# ---- ジンバルのサーボ ------------------------------------------------------
a, b = EVENTS["tilt"]
n = int((b - a) * SR)
tt = np.arange(n) / SR
x = tt / (b - a)
f = 520 + 260 * ease(x)
ph = 2 * np.pi * np.cumsum(f) / SR
servo = (np.sin(ph) + 0.4 * np.sin(2.01 * ph) + 0.25 * np.sign(np.sin(3 * ph)) * 0.3)
servo *= np.minimum(1, tt / 0.06) * np.minimum(1, (b - a - tt) / 0.08)
place(servo, a, 0.05, pan=-0.2)
place(click(2400, 700), b - 0.02, 0.25)

# ---- プロペラ: モーターが回り出して上がっていく --------------------------
a, b = EVENTS["spin"]
n = int((b - a + 0.25) * SR)
tt = np.arange(n) / SR
x = np.clip(tt / (b - a), 0, 1)
rpm_f = 90 + 520 * x ** 1.5           # 羽根の通過音（Hz）
ph = 2 * np.pi * np.cumsum(rpm_f) / SR
motor = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph)
noise = rng.standard_normal(n)
wash = np.convolve(noise, np.ones(8) / 8, mode="same") - np.convolve(noise, np.ones(80) / 80, mode="same")
env = np.minimum(1, tt / 0.15) * np.clip((b - a + 0.25 - tt) / 0.3, 0, 1)
place((motor * 0.6 + wash * 2.0 * x) * env, a, 0.12, pan=0.3)

# ---- バッテリーの残量 LED ----------------------------------------------------
for k, at in enumerate(EVENTS["leds"]):
    place(tone(1800 + 120 * k, 0.07), at, 0.12)

# ---- バッテリー: 滑って抜ける、戻って「カチッ」 ----------------------------
for (a, b), direction in ((EVENTS["batt_out"], 1), (EVENTS["batt_in"], -1)):
    n = int((b - a) * SR)
    tt = np.arange(n) / SR
    x = tt / (b - a)
    noise = rng.standard_normal(n)
    slide = np.convolve(noise, np.ones(24) / 24, mode="same")
    slide *= np.sin(np.pi * np.clip(x, 0, 1)) ** 1.5
    place(slide, a, 0.6, pan=-0.1)
place(click(1500, 500, 0.05), EVENTS["batt_out"][0] + 0.02, 0.4)   # ロックが外れる
place(click(1300, 420, 0.06), EVENTS["batt_in"][1] - 0.01, 0.55)   # はまる

# ---- 分解: 部品が外れるクリックの連打 ----------------------------------------
place_peak("Core Whoosh/Deep Whoosh 3.wav", EVENTS["explode"][0] + 0.12, 0.55, length=1.6)
a, b = EVENTS["explode"]
for k in range(16):
    at = a + (b - a) * (k / 16) ** 0.8 + rng.uniform(-0.01, 0.01)
    place(click(rng.uniform(1800, 4200), rng.uniform(600, 1100)), at, rng.uniform(0.15, 0.3), pan=rng.uniform(-0.7, 0.7))
place_peak("Core Particles/Particles 2.wav", a + 0.3, 0.18, length=1.4)

# ---- 組み戻る: 逆向きのヒュー音と、はまるクリックの連打 ----------------------
a, b = EVENTS["implode"]
place_peak("Core Whoosh/Deep Whoosh 3.wav", b - 0.08, 0.45, reverse=True, length=1.6)
for k in range(12):
    at = a + 0.25 + (b - a - 0.25) * (k / 12) ** 1.3 + rng.uniform(-0.008, 0.008)
    place(click(rng.uniform(1500, 3000), rng.uniform(500, 900), 0.04), at, rng.uniform(0.2, 0.32), pan=rng.uniform(-0.6, 0.6))

# ---- 決めカット ---------------------------------------------------------------
place_peak("Core Hits/Cinematic Hit 4.wav", EVENTS["hero"] + 0.02, 0.35)

# ---- 仕上げ ---------------------------------------------------------------------
fade = np.interp(t, [0, 0.05, DUR - 0.5, DUR], [0, 1, 1, 0])
mix *= fade[:, None]
mix = np.tanh(mix * 1.1)
mix = mix / np.max(np.abs(mix)) * 0.89
pcm = (mix * 32767).astype("<i2")
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print(f"wrote {OUT}: {DUR:.1f}s")
