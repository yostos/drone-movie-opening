# drone-movie-opening

YouTube チャンネル「サヴォイア飛行隊稲毛支部」のドローン空撮動画の頭に付ける、8.5秒のオープニング動画です。[Remotion](https://www.remotion.dev/) で作っています。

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
THIRD_PARTY.md        第三者の素材（3D モデル）の出典とライセンス
public/
  opening-sfx.wav     合成済みの効果音（8.5秒、48kHz、ステレオ）
  avata2.stl          機体の 3D モデル（CC BY-NC 4.0、出典は THIRD_PARTY.md）
```

Studio のタイムラインでは、背景、文字、色、タイミングなどを編集できます。3D 部分とカウントダウンのぼかしは、フレームごとの計算で動いているため、Studio からは編集できません。

## Claude Code で使ったスキル

この動画は Claude Code（モデルは Claude Sonnet 5.5）と対話しながら作りました。使ったスキルは次のとおりです。

**起動したスキル**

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

`motion-design` の見直しは、完成後に一度だけ行いました。それ以外の Remotion 以外のスキルは使っていません。

**スキル以外に使ったもの**

- Remotion CLI（`remotion studio`、`still`、`render`）
- ffmpeg（声の加工と、書き出し結果の確認）
- macOS の `say`（ロボット声）
- numpy（効果音の合成）

## ライセンス

このリポジトリのコードは [MIT License](./LICENSE) です。ただし `public/avata2.stl`（機体の 3D モデル）は MIT ではなく、[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) です（営利目的の利用は不可）。出典は [THIRD_PARTY.md](./THIRD_PARTY.md) にあります。

Remotion は、一部の組織では企業ライセンスが必要です。[利用条件はこちら](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md)を確認してください。

DJI の製品名・形状に関する権利は DJI に帰属します。
