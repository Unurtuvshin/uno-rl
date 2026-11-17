# 結果の共有のしかた

それぞれが違うルールや手法で試すので，学習済みモデルは**ルールセットごとのフォルダ**に入れて共有する．発表と報告書の前に，ウヌルーが全ブランチのモデルを `python collect.py` で集めて比べる．

## 共有するもの

`models/<ルールセット名>/<手法>_<学習相手>_<試合数>.json` の1ファイルが1つのモデルである．中に，そのモデルを学習したときのルール `rules`，Q 表，学習直後の勝率（対ランダム・対ルールベース）が入っている．ルールセット名は自分で付ける（例：`tsuka-4colors`，`morioka-less-plus`）．既存のフォルダ `default`（ルールシートのルール）と `numbers-0-9-no-limit` には触らない．

フォルダが人ごとに違うので，ファイルが衝突しない．

## 手順

```bash
git pull origin main
git checkout -b ruleset/自分の名前                         # 例：ruleset/tsuka

# 自分のルールで学習する（--rule は run.py と同じ書き方で，何度でも指定できる）
python train_all.py --ruleset tsuka-4colors --rule "numbers=(1,)" --rule n_colors=4 \
    --rule "copies=(('SKIP',1),('D2',1))" --jobs 5          # 約3分
python train_all.py --ruleset tsuka-4colors --rule ... --algo sarsa    # 手法を1つだけにすることもできる

git add models/tsuka-4colors
git commit -m "塚：4色，数字1，スキップと+2を各色1枚のモデルを追加"
git push -u origin ruleset/自分の名前
```

`--rule` を付けるときは `--ruleset` の名前が必須である．同じ名前で学習し直すときは `--force` を付ける．main に入れるかどうかは気にしなくてよい．**ブランチに push するだけで，集計に入る**．

## 簡単な書き方（一般のUNO）

よく変える項目は，短いオプションでも指定できる．指定しない項目はルールシートの値のままである．`--ruleset` を省くと，名前が自動で付く（下の例は `c4-n10-plus2x1-skipx1-plus4x4-limit0`）．

```bash
python train_all.py --colors 4 --numbers 10 --d2 1 --skip 1 --d4 4 --limit 0
```

| オプション | 意味 |
| --- | --- |
| `--colors 1〜4` | 色の数 |
| `--numbers N` | 数字カードは 0〜N-1（N は 1〜10）．0 は各色1枚，ほかは各色2枚 |
| `--d2 K` | +2 の枚数（各色．0 でなし） |
| `--skip K` | スキップの枚数（各色．0 でなし） |
| `--d4 K` | +4 の枚数（全体で 0，2，4，6，8） |
| `--limit L` | 手札が L 枚になると負け．0 で上限なし |

勝ちは +1，負けは -1，ほかは 0 で固定である．

## ルールの変え方

`copies` は，カードの枚数の上書きである．`(('SKIP',1),('D2',1))` なら，スキップと+2が各色1枚になる．種類は `NUM`（数字，既定は各色・各数字2枚），`SKIP`，`REV`，`D2`（既定は各色2枚），`WILD`，`D4`（既定は全体で4枚）である．ほかのルールは `game.py` の `Rules` を見る．

## 手法を変えたとき

`algos/` に自分の手法のファイルを追加または編集して，`algos/__init__.py` に登録する．手法の名前は，そのまま選択欄に出る．コードを変えたブランチを push すれば，`collect.py` はそのブランチのモデルも集める．

## 発表の準備（ウヌルー）

```bash
python collect.py            # 全ブランチを取得し，collected/summary.md（表），summary.csv，uno_player_all.html を作る
```

`collected/` は Git の対象外であり，毎回作り直せる．

## 守ってほしいこと

- `game.py`，`env.py`，`opponents.py` のゲームの部分は全員で同じにする．ルールは `Rules` の値で変える．ゲーム本体を変えたいときは，先にチームで相談する．
- `uno_player.html` は集計のときに作り直すので，ブランチに入れなくてよい．
- 1回だけの学習結果は，ばらつきで数ポイント変わる．比べるときは，評価の試合数（各2,000試合）と学習相手をそろえる．
- 手札の上限をなくすと，負けより引き分けのほうが得になり，500手番まで粘るモデルが出る．`summary.md` に引き分けの多いモデルの数が出るので，結果を読むときに見る．
- `results/` は共有しない（Git の対象外）．
