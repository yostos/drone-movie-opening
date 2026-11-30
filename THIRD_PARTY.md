# 第三者の素材

このリポジトリのコードは [MIT License](./LICENSE) ですが、次の素材は MIT ではなく、それぞれ記載のライセンスに従います。

## DJI Avata 2 の 3D モデル（`public/avata2.stl`）

| 項目 | 内容 |
|---|---|
| タイトル | DJI avata 2 3D model |
| 作者 | Voxel3D_NL（Printables のユーザー名） |
| 入手元 | https://www.printables.com/model/863414-dji-avata-2-3d-model/files |
| ライセンス | [Creative Commons Attribution-NonCommercial 4.0 International（CC BY-NC 4.0）](https://creativecommons.org/licenses/by-nc/4.0/) |
| 変更 | ファイルの中身は変更していません。ファイル名だけ `DJI_avata2 3D model. Realsize.stl` から `avata2.stl` に変えています。動画の描画時にコードで位置・向き・大きさを調整しますが、ファイル自体は元のままです |

入手元のページには、このモデルが DJI の公式 3D モデル（dji.com の「DJI Avata 2」）を取り出して変換した派生物であると書かれています。DJI の製品名・形状に関する権利は DJI に帰属します。

### 利用上の注意

- **非営利に限ります。** CC BY-NC 4.0 のため、このモデルを営利目的で使うことはできません。動画の公開やチャンネルの運営がこれに当たるかどうかは、利用する人が自分で判断してください。
- 再配布や改変物の公開では、上の作者名、入手元、ライセンスを表示してください。
- このリポジトリの MIT License は、この 3D モデルには及びません。

## シーン3の描画キット（`anatomy/kit/` と `anatomy/` の雛形）

| 項目 | 内容 |
|---|---|
| `anatomy/kit/` | [Anatomy](https://github.com/wheresryan22/anatomy)（Copyright (c) 2026 Ryan、MIT License）。全文は `anatomy/kit/LICENSE` |
| `anatomy/` のその他の雛形（`object/`、`motion/`、`scripts/` のうち `geometry.mjs`、`film.mjs`、`timeline.mjs` 以外） | [anatomy-reveal-skill](https://github.com/annnguyentt/anatomy-reveal-skill)（Copyright (c) 2026 Ann Nguyen、MIT License）のテンプレート |
| 変更 | `object/geometry.mjs`（機体の形）、`object/film.mjs`（題名、表示範囲、動かす機能）、`motion/timeline.mjs`（カット割り）を Avata 2 用に書き換えました |

## リポジトリに含めないが、使っている素材

次の素材は再配布しないため、リポジトリに入れていません。作り直すときは、各自で入手して所定の場所に置いてください。

| 素材 | 使う場所 | ライセンス | 置き場所（既定） |
|---|---|---|---|
| [Poly Haven](https://polyhaven.com/) の `fir_tree_01`、`island_tree_01`、`island_tree_02`、`cliff_side`、`forest_ground_04`（.blend 2k） | シーン2の木、崖、地面 | [CC0](https://polyhaven.com/license)（クレジット不要） | `/Users/yostos/Movies/Drone/Asset/Poly Haven/`（環境変数 `POLYHAVEN_DIR` で変更可） |
| FPV Core SFX（環境音、ヒュー音、ヒット音） | シーン2、3の効果音 | 購入元の利用条件に従う（再配布不可の前提で扱う） | `/Users/yostos/Movies/Drone/Asset/FPV Core SFX/`（環境変数 `SFX_DIR` で変更可） |

シーン3の内部構造（基板、ファン、GPS、アンテナの配置）は、分解記事が見つからなかったため推定です。実物の内部を正確に表したものではありません。
