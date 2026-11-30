#!/bin/sh
# ロボット声のカウントダウン音声（Five〜One）を生成する。macOS 専用（say と ffmpeg が必要）。
# 使い方: scripts/make_voice.sh build/voice
set -eu

out="${1:?出力ディレクトリを指定してください（例: build/voice）}"
mkdir -p "$out"

for word in Five Four Three Two One; do
  lower=$(echo "$word" | tr 'A-Z' 'a-z')
  say -v Zarvox -r 125 -o "$out/raw-$lower.aiff" "$word"
  # 頭の無音を詰め、少しエコーを掛けてロボット感を出す
  ffmpeg -y -loglevel error -i "$out/raw-$lower.aiff" -ar 48000 -ac 1 \
    -af "silenceremove=start_periods=1:start_threshold=-45dB,highpass=f=140,aecho=0.7:0.5:38:0.3,volume=1.6,alimiter=limit=0.9" \
    "$out/$lower.wav"
done
