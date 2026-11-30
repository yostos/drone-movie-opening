# drone-movie-opening

YouTube チャンネル「サヴォイア飛行隊稲毛支部」のドローン空撮動画に使う、DJI Avata 2 が主役の短い動画3本です。

| シーン | 内容 | 長さ | 作り方 | フォルダ |
|---|---|---|---|---|
| 1 オープニング | ワイヤーフレームの機体がサイバー空間に浮かび上がり、カウントダウンのあと奥へ飛び立つ | 8.5秒 | [Remotion](https://www.remotion.dev/) | `src/` |
| 2 森→滝→川 | 実写風の CG。森の上空から川沿いに降り、巨大な滝の前を降下して、水面すれすれで川を下る | 12秒 | [Blender](https://www.blender.org/) 5.3（Cycles） | `blender/` |
| 3 分解図 | 紙に描いた図解風の機体が回転し、カメラ、プロペラ、バッテリーを見せてから分解し、組み戻る | 10秒 | [anatomy-reveal-skill](https://github.com/annnguyentt/anatomy-reveal-skill) | `anatomy/` |

すべて BGM なしで、効果音だけを付けています。

完成した動画は、プロジェクト直下の `out/` にまとめています（Git の管理対象外）。

| シーン | ファイル | 仕様 |
|---|---|---|
| 1 | `out/opening-4k.mp4` | 3840×2160・8.5秒・音付き |
| 2 | `out/scene2-1440p.mp4` | 2560×1440・12秒・音付き |
| 3 | `out/avata2-anatomy-4k-audio.mp4` | 3840×2160・10秒・音付き |

# シーン1: オープニング

DJI Avata 2 のワイヤーフレームがサイバー空間に浮かび上がり、回転して止まり、カウントダウンのあと奥へ飛び立ちます。

## 動画の内容（8.5秒・30fps・255フレーム）

| 時間 | 内容 |
|---|---|
| 0.2〜1.8秒 | 光のリングが下から上へ走り、通った場所から機体の輪郭が浮かび上がる |
| 〜3.3秒 | ゆっくり回り出し、長い減速で機首を奥へ向けて止まる。止まった直後に小さく揺れて落ち着く |
| 0.7秒〜 | 0.8秒ごとに 5、4、3、2、1 のカウントダウン（ロボット声つき） |
| 5.0秒 | 少し沈んで一瞬止まる溜めのあと、一気に加速して、横へ弧を描きながら傾いて奥へ飛び立つ。閃光、光の筋、手ブレ、衝撃波 |
| 〜7.5秒 | 機体が霧の中に消える |
| 〜8.5秒 | 黒へフェードアウト |

- 背景は、床と天井に流れるグリッド、落下するデータの筋、霧による奥行きで作ったサイバー空間です。回転のピークでは環境を控えめにして、機体を立てています。
- 機体は暗いグレーの塗りに、シアンの輪郭線と発光を重ねています。
- 動きのカーブは3種に統一しています（通常 `(0.4,0,0.2,1)`、出現 `(0.05,0.7,0.1,1)`、退場・加速 `(0.3,0,1,1)`）。
- 音声は効果音のみです（BGM なし）。コードで合成しています。

構図は 1920×1080 を基準にしています。4K は書き出し時に `--scale=2` で作ります。

## 必要なもの

- Node.js 20.19 以上（または 22.13 以上）
- ffmpeg（効果音の合成と、書き出し結果の確認に使用）
- macOS（ロボット声の生成に `say` コマンドを使うため。声を作り直さない場合は不要）
- Python 3 と numpy（効果音を作り直す場合のみ）
- Avata 2 の 3D モデル（STL）。`public/avata2.stl` として同梱しています。出典とライセンスは「3D モデルについて」を参照

## セットアップ

```console
npm i --loglevel=error
```

効果音を作り直す場合は、Python の仮想環境も用意します。

```console
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## 3D モデルについて

機体の 3D モデル（`public/avata2.stl`）は、Printables で公開されている Voxel3D_NL さんの「DJI avata 2 3D model」を、そのまま同梱しています。

- 入手元: https://www.printables.com/model/863414-dji-avata-2-3d-model/files
- ライセンス: [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)（表示、非営利）。このリポジトリの MIT License は、この 3D モデルには及びません。
- 詳細は [THIRD_PARTY.md](./THIRD_PARTY.md) を参照してください。**非営利に限る**点に注意してください。

モデルを差し替える場合の注意です。

- バイナリ STL（Z 軸が上）を想定しています。向きは読み込み時に Y 軸が上になるよう回転し、最大寸法が 2.4 になるよう拡大縮小します。
- 「止まったとき機首が奥を向く」角度（`src/AvataWireframe.tsx` の `NOSE_AWAY`）は、同梱のモデルに合わせた値です。別のモデルを使う場合は調整してください。

## コマンド

**プレビュー（Remotion Studio）**

```console
npm run dev
```

**4K（3840×2160）の MP4 に書き出す**

```console
npx remotion render Opening out/opening-4k.mp4 --scale=2 --codec=h264 --crf=16 --audio-codec=aac --gl=angle
```

3D の描画には `--gl=angle` が必要でした。`out/` は Git の管理対象外です。

**静止画で確認する（例: 2.7秒）**

```console
npx remotion still Opening out/frame.png --frame=80 --gl=angle
```

**効果音を作り直す**

```console
scripts/make_voice.sh build/voice
.venv/bin/python scripts/make_sfx.py public/opening-sfx.wav build/voice
```

映像のタイミング（30fps、255フレーム）は `scripts/make_sfx.py` と `src/Opening.tsx`、`src/AvataWireframe.tsx` にそれぞれ書いてあります。映像側のタイミングを変えたら、効果音のスクリプトも合わせて直してください（`STOP`、`TAKEOFF`、カウントダウンの開始フレームなど）。

**型チェックと lint**

```console
npm run lint
```

## ファイル構成

```
src/
  Root.tsx            コンポジション登録（Opening, 1920x1080, 30fps, 255フレーム）
  Opening.tsx         背景、カウントダウン、閃光、フェード、効果音の配置
  AvataWireframe.tsx  3D 部分（機体、グリッド、光の筋、粒、リング、カメラ）
scripts/
  make_voice.sh       ロボット声のカウントダウンを生成（macOS の say を使用）
  make_sfx.py         効果音を合成して wav に書き出す
blender/
  build_scene.py      シーン2の組み立てとレンダリング（Blender 5.3 で実行）
  make_audio.py       シーン2の効果音
anatomy/
  object/geometry.mjs シーン3の機体（117部品）
  object/film.mjs     シーン3の題名、表示範囲、動かす機能
  motion/timeline.mjs シーン3のカット割り
  make_audio.py       シーン3の効果音
  kit/                Anatomy の描画キット（MIT）
THIRD_PARTY.md        第三者の素材の出典とライセンス
public/
  opening-sfx.wav     合成済みの効果音（8.5秒、48kHz、ステレオ）
  avata2.stl          機体の 3D モデル（CC BY-NC 4.0、出典は THIRD_PARTY.md）
```

`build/` と `out/`（`anatomy/out/` を含む）は Git の管理対象外です。

Studio のタイムラインでは、背景、文字、色、タイミングなどを編集できます。3D 部分とカウントダウンのぼかしは、フレームごとの計算で動いているため、Studio からは編集できません。

# シーン2: 森→滝→川（Blender）

`blender/build_scene.py` が、空のシーンから地形、森、川、滝、霧、空、機体、飛行経路、カメラまでをすべて組み立てます。機体は `public/avata2.stl`（実寸、約0.2m）を使います。

## 動画の内容（12秒・30fps・360フレーム）

| 時間 | 内容 |
|---|---|
| 0〜2.6秒 | 高空から、森を流れる川へ降りていく |
| 2.6〜4.75秒 | 両岸の木々の間を、川面の上を低く飛ぶ |
| 4.75〜5.3秒 | 崖の縁の手前で一瞬減速して浮き（溜め）、縁を越えた瞬間にカメラが引いて谷と滝を見せる |
| 5.3〜8.3秒 | 機首を大きく下げて滝の前を降下し、谷底へ向けて徐々に機首を持ち上げる。カメラは滝の正面側へ回り込む |
| 8.3〜10.3秒 | 水面すれすれで川を下る |
| 10.3〜12秒 | 機体が加速してカメラから離れ、川の先へ小さくなる |

- 朝の斜光（太陽高度11°）。滝の正面やや横から朝日が当たり、森と川の場面は逆光です。
- 木は Poly Haven のモミ3種と広葉樹2種を、Geometry Nodes で約3.6万本並べています。
- 滝は、流れる筋のシェーダーを貼った2枚の幕と、まだらな霧の Volume で作っています。
- 動きは motion-design スキルの4幕構成（溜め、行動、反応、解決）に沿って配分しています。

## 必要なもの

- Blender 5.3（`/Applications/Blender.app`）。GPU は Apple Silicon の Metal を使います
- Poly Haven の素材と FPV Core SFX（リポジトリに含みません。入手先と置き場所は [THIRD_PARTY.md](./THIRD_PARTY.md) を参照）
- Python 3 と numpy（効果音を作る場合）

## コマンド

**静止画で確認する（例: 3.3秒、7秒）**

```console
/Applications/Blender.app/Contents/MacOS/Blender -b -P blender/build_scene.py -- --frames 100,210 --width 960 --samples 32
```

`build/blender/preview_100.png` などに書き出します。`--hide Mist,Haze` で指定したオブジェクトを外して描けます（原因の切り分け用）。`--simple-trees` で Poly Haven の木を使わない簡易な木になります。

**連番で書き出す**

```console
/Applications/Blender.app/Contents/MacOS/Blender -b -P blender/build_scene.py -- --anim --out build/blender/anim_lo/f_ --width 640 --samples 16
ffmpeg -framerate 30 -i build/blender/anim_lo/f_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 20 build/blender/preview_lo.mp4
```

960×540・32サンプルで1枚約9秒です。`--start` と `--end` で範囲を分けて書き出せます。

**完成版（WQHD、2560×1440）を書き出す**

```console
/Applications/Blender.app/Contents/MacOS/Blender -b -P blender/build_scene.py -- --anim --out build/blender/anim_1440/f_ --width 2560 --samples 48
ffmpeg -framerate 30 -start_number 1 -i build/blender/anim_1440/f_%04d.png -i build/blender/scene2-audio.wav -c:v libx264 -pix_fmt yuv420p -crf 16 -c:a aac -b:a 192k -shortest out/scene2-1440p.mp4
```

M3 Max で1枚約55秒、全体で約5.5時間かかりました。完成版は WQHD とし、4K（`--width 3840`、全体で約12時間の見込み）は作りません。

**効果音を作って動画に付ける**

```console
.venv/bin/python blender/make_audio.py build/blender/scene2-audio.wav
ffmpeg -i build/blender/preview_lo.mp4 -i build/blender/scene2-audio.wav -c:v copy -c:a aac -b:a 192k -shortest build/blender/preview_lo_audio.mp4
```

環境音（森、滝、川）とヒュー音は FPV Core SFX、ドローンのモーター音は合成です。水の音は、森ではほぼ聞こえず、滝に近づくにつれて大きくなり、川を下るにつれて小さくなります。映像のタイミングを変えたら、`make_audio.py` の `EVENTS` と音量カーブも合わせて直してください。

# シーン3: 分解図（anatomy-reveal）

`anatomy/` は anatomy-reveal-skill の雛形から作ったプロジェクトです。機体は STL ではなく、公式寸法（185 × 212 × 64 mm）をもとに、117個の凸な部品（プリズムと円柱）で組み立て直しています。DJI のロゴは描かず、「FPV drone」と一般名にしています。

## 動画の内容（10秒・30fps・1920×1080）

| 時間 | 内容 |
|---|---|
| 0〜1.6秒 | 後ろ上方から回転しながら、斜め前の向きへ |
| 1.7〜2.8秒 | ジンバルカメラのアップ。カメラが下から上へ傾く |
| 2.8〜4.0秒 | プロペラのアップ。プロペラが回る |
| 4.0〜4.9秒 | バッテリーの後ろの面（残量 LED と電源ボタン） |
| 4.9〜6.4秒 | バッテリーが後ろへ抜けて戻る |
| 6.4〜8.9秒 | 引いて分解し、漂ってから組み戻る |
| 8.9〜10秒 | 斜め前からの決めカット |

内部の配置（基板、ファン、GPS、アンテナ）は、分解記事が見つからなかったため推定です。動画の最後に「internal layout estimated」と表示しています。

## 必要なもの

- Node.js 20 以上、Google Chrome（または Chromium、Edge）、ffmpeg、ImageMagick 7
- FPV Core SFX（効果音を作る場合）

## コマンド

```console
cd anatomy
npm i --no-audit --no-fund
node object/test-page.mjs --light                        # 形の確認用ページ
node object/build.mjs && node object/build.mjs --light   # 操作できる分解図のページ（object/figure*.html）
node motion/build.mjs --duration 10 --ratio 16:9         # 動画のページ
node motion/render.mjs stills 0,2.3,5.95,7.8,10 out/s    # 要所の静止画
node motion/render.mjs blur out/blur --step 4 --most 40  # 本番（モーションブラー付き、約20分）
node motion/encode.mjs out/blur out/avata2-anatomy.mp4
cd ..
.venv/bin/python anatomy/make_audio.py anatomy/out/scene3-audio.wav
ffmpeg -i anatomy/out/avata2-anatomy.mp4 -i anatomy/out/scene3-audio.wav -c:v copy -c:a aac -b:a 192k -shortest anatomy/out/avata2-anatomy-audio.mp4
```

**完成版（4K、3840×2160）を書き出す**

拡大ではなく、描画倍率（`--dpr 4`）を上げて4Kで直接描きます。約3時間かかりました。

```console
cd anatomy
node motion/render.mjs blur out/blur4k --step 8 --most 40 --dpr 4
node motion/encode.mjs out/blur4k out/avata2-anatomy-4k.mp4
cd ..
ffmpeg -i anatomy/out/avata2-anatomy-4k.mp4 -i anatomy/out/scene3-audio.wav -c:v copy -c:a aac -b:a 192k -shortest out/avata2-anatomy-4k-audio.mp4
```

形を変えたら `node object/scan-apart.mjs <yaw> <pitch>` で、分解中に部品が突き抜けないかを確かめてください。

## Claude Code で使ったスキル

この動画は Claude Code（モデルは Claude Sonnet 5.5、シーン2の途中から Claude Opus 5.5）と対話しながら作りました。使ったスキルは次のとおりです。

**シーン2、3で起動したスキル**

- `motion-design`: シーン2の飛行経路とカメラワークの設計に使いました。12秒を4幕（溜め、行動、反応、解決）に配分し、崖の縁での予備動作、滝の見せ場、カメラ位置の切り替えのイージング、最後に機体が加速して離れていく退場を入れました。
- `anatomy-reveal`: シーン3の作成に使いました。雛形の作成、部品の組み立て、カット割り、モーションブラー付きのレンダリングまで、このスキルの手順に沿っています。

**シーン1で起動したスキル**

- `remotion-best-practices`: Remotion の作業全体の入口になるスキルです。動画の新規作成、Studio でのプレビュー、書き出しの方針を決めるのに使いました。このスキルから、下のスキルの手順書をたどりました。
- `motion-design`: 動きの見直しに使いました。完成した動画を、物語の配分、イージングの向き、追従の動き、同時に動く数、手前ほど速い奥行きなどの観点でレビューし、指摘のうち次を反映しました。
  - 尺を11秒から8.5秒へ短縮（カウントは1拍0.8秒）
  - イージングを3種に統一
  - カウントダウンの出（長い）と消え（短く加速）を分離
  - 飛び立ちの立ち上がりを前倒しし、溜めに一瞬の静止を追加
  - 停止後の小さな揺れ、リングの追従
  - 飛び去る軌道に弧とバンクを追加
  - 回転中は環境を控えめにし、環境の視差を整理
  - 声と数字の同期、閃光を弱める

**参照して従ったスキル（手順書を読んで作業に反映したもの）**

| スキル | 参照した内容 | 使いどころ |
|---|---|---|
| `remotion-create` | プロジェクトの作成手順、動画向けのレイアウト規則 | `create-video` での雛形作成、文字サイズと安全領域 |
| `remotion-interactivity` | Studio で編集できる構造（`Interactive`、`Track`、`interpolate` の書き方） | 各レイヤーを `Track` に分け、アニメーションを `interpolate` で書く |
| `remotion-markup` | 3D（`@remotion/three`）、Google Fonts、コンポジション、音声 | 機体の3D表示、フォント読み込み、コンポジション登録、`<Audio>` での効果音 |

シーン1の `motion-design` の見直しは、完成後に一度だけ行いました。

**スキル以外に使ったもの**

- Remotion CLI（`remotion studio`、`still`、`render`）
- Blender 5.3（シーン2）、Poly Haven の CC0 素材
- ffmpeg（声の加工、動画と音の結合、書き出し結果の確認）、ImageMagick（シーン3）
- macOS の `say`（ロボット声）
- numpy（効果音の合成）

## ライセンス

このリポジトリのコードは [MIT License](./LICENSE) です。ただし `public/avata2.stl`（機体の 3D モデル）は MIT ではなく、[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) です（営利目的の利用は不可）。`anatomy/kit/` と `anatomy/` の雛形は、それぞれの作者の MIT License です。リポジトリに含めない素材（Poly Haven、FPV Core SFX）も含め、出典は [THIRD_PARTY.md](./THIRD_PARTY.md) にあります。

Remotion は、一部の組織では企業ライセンスが必要です。[利用条件はこちら](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md)を確認してください。

DJI の製品名・形状に関する権利は DJI に帰属します。
