"""Avata 2 オープニング用の効果音を合成して public/opening-sfx.wav に書き出す。

映像のタイミング（30fps・330フレーム）に合わせて以下を重ねる:
  スキャン掃引音 / 回転の風切り音 / 停止のクリック / 緊張感のハム音 /
  ロボット声のカウントダウン / 飛び立ちのインパクトとジェット音
"""
import os
import subprocess
import sys
import wave

import numpy as np

OUT = sys.argv[1]
VOICE_DIR = sys.argv[2]

SR = 48000
FPS = 30
DUR = 255 / FPS
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(7)

TAKEOFF = 150 / FPS            # 5.0 秒
STOP = 100 / FPS               # 回転が止まる 3.33 秒
COUNT_FRAMES = [("Five", 20), ("Four", 44), ("Three", 68), ("Two", 92), ("One", 116)]


def ramp(points):
    xs, ys = zip(*points)
    return np.interp(t, xs, ys)


def lp(x, w):
    return np.convolve(x, np.ones(w) / w, mode="same")


def unit(x):
    return x / (np.std(x) + 1e-9)


noise = rng.standard_normal(N)
n_low = unit(lp(noise, 160))
n_mid = unit(lp(noise, 32) - lp(noise, 160))
n_high = unit(noise - lp(noise, 32))


def bezier_y(x, x1, y1, x2, y2):
    """cubic-bezier(x1,y1,x2,y2) の x → y（Remotion の Easing.bezier と同じ）"""
    lo = np.zeros_like(x)
    hi = np.ones_like(x)
    for _ in range(40):
        mid = (lo + hi) / 2
        xm = 3 * (1 - mid) ** 2 * mid * x1 + 3 * (1 - mid) * mid**2 * x2 + mid**3
        lo = np.where(xm < x, mid, lo)
        hi = np.where(xm < x, hi, mid)
    m = (lo + hi) / 2
    return 3 * (1 - m) ** 2 * m * y1 + 3 * (1 - m) * m**2 * y2 + m**3


def saw(freq, harmonics=6):
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return sum(np.sin(phase * h) / h for h in range(1, harmonics + 1)) * 0.6


left = np.zeros(N)
right = np.zeros(N)


def add(sig, pan=0.0):
    """pan: -1(左) .. 1(右)。時間変化もOK"""
    pan = np.broadcast_to(pan, sig.shape)
    angle = (pan + 1) * np.pi / 4
    global left, right
    left += sig * np.cos(angle)
    right += sig * np.sin(angle)


# ---- 2. 回転の風切り音（0〜5.67秒）----------------------------------------
x = np.clip(t / STOP, 0, 1)
rot = bezier_y(x, 0.4, 0.0, 0.2, 1.0)  # 映像の回転と同じカーブ
speed = np.gradient(rot, t)
speed = np.where(t < STOP, speed, 0)
speed = lp(speed / speed.max(), 1200)
whoosh = n_low * 0.5 * (1 - speed) + n_mid * speed + n_high * speed**2 * 0.7
add(whoosh * speed**1.2 * 0.38, np.sin(2 * np.pi * rot * 1.0) * 0.7)

# ---- 3. 停止のクリック（5.67秒）------------------------------------------
tau = np.clip(t - STOP, 0, None)
thump = np.sin(2 * np.pi * (60 + 90 * np.exp(-tau * 25)) * tau) * np.exp(-tau * 14)
click = n_high * np.exp(-tau * 220) * 0.5
add((thump * 0.55 + click) * (t >= STOP))

# ---- 4. ドローンのモーター／プロペラのうなり（0.5〜8.0秒）-----------------
# 4基のモーターが少しずつ違う回転数で唸る。音程は飛び立ちへ向けて上がり、
# 飛び立ち後は加速して高くなり、遠ざかるとドップラーで下がる。
whine_f = ramp(
    [(0.5, 700), (1.8, 900), (STOP, 1500), (TAKEOFF - 0.7, 2300), (TAKEOFF, 3200),
     (TAKEOFF + 1.2, 4400), (TAKEOFF + 3.0, 2600)]
)
whine_f = whine_f * (1 + 0.006 * np.sin(2 * np.pi * 7.0 * t))
whine_env = ramp(
    [(0.5, 0), (1.8, 0.035), (STOP, 0.07), (TAKEOFF - 0.7, 0.12), (TAKEOFF, 0.16),
     (TAKEOFF + 0.4, 0.24), (TAKEOFF + 1.4, 0.26), (TAKEOFF + 2.2, 0.12),
     (TAKEOFF + 3.0, 0)]
)
whine_phase = 2 * np.pi * np.cumsum(whine_f) / SR
whine_sig = np.zeros(N)
for detune in (0.965, 0.988, 1.012, 1.035):
    ph = whine_phase * detune
    whine_sig += np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)
whine_sig /= 4
whine_sig *= 1 + 0.18 * np.sin(2 * np.pi * 95 * t)  # ブレードの風切りによる揺らぎ
whine_sig += n_high * 0.18 * (whine_env > 0)
add(whine_sig * whine_env * 1.3)

# ---- 5. ロボット声のカウントダウン ---------------------------------------
for word, frame in COUNT_FRAMES:
    path = os.path.join(VOICE_DIR, f"{word.lower()}.wav")
    with wave.open(path, "rb") as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16) / 32768.0
    i0 = int(frame / FPS * SR)
    seg = data[: max(0, N - i0)]
    voice = np.zeros(N)
    voice[i0 : i0 + len(seg)] = seg
    add(voice * 1.7)

# ---- 6. 飛び立ち（7.17秒〜）-----------------------------------------------
tau = np.clip(t - TAKEOFF, 0, None)
after = (t >= TAKEOFF).astype(float)

boom = np.sin(2 * np.pi * (28 + 55 * np.exp(-tau * 1.8)) * tau) * np.exp(-tau * 1.5)
burst = n_low * np.exp(-tau * 4.5) * 0.9 + n_mid * np.exp(-tau * 9) * 0.5
add((boom * 0.95 + burst * 0.5) * after)

# ジェットのうなり：加速するほど高くなり、遠ざかって小さくなる
jet_f = 170 + 1500 * (np.clip(tau / 2.9, 0, 1)) ** 2.0
jet_env = ramp(
    [(TAKEOFF, 0), (TAKEOFF + 0.3, 0.30), (TAKEOFF + 1.3, 0.38),
     (TAKEOFF + 2.1, 0.18), (TAKEOFF + 2.9, 0.0)]
)
away = np.clip((t - TAKEOFF) / 2.6, 0, 1)
jet_noise = (n_mid * (1 - away) + n_low * away) * 0.5 + n_high * (1 - away) * 0.45
add(jet_noise * jet_env * after)

# ---- 仕上げ ---------------------------------------------------------------
fade = ramp([(0, 0), (0.05, 1), (DUR - 0.8, 1), (DUR, 0)])
left *= fade
right *= fade
mix = np.stack([left, right], axis=1)
mix = np.tanh(mix * 1.1)
mix = mix / np.max(np.abs(mix)) * 0.89

pcm = (mix * 32767).astype("<i2")
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())

print(f"wrote {OUT}: {DUR:.2f}s, peak={np.max(np.abs(mix)):.2f}")
