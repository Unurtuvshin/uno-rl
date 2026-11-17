# 結果の共有のしかた

学習済みモデルを全員で共有し，だれも0から学習し直さなくてよいようにする．共有するのは `models/` の中身である．

## 共有するもの

`models/<手法>_<学習相手>_<試合数>.json` の1ファイルが1つのモデルである．中に Q 表と，学習直後の勝率（対ランダム・対ルールベース）が入っている．`uno_player.html` はこのフォルダから作られるので，モデルを入れればページで見られる．

手法ごとにファイル名が違うので，各自が自分の手法のファイルだけを更新すれば，他の人のファイルと衝突しない．

## 自分のアルゴリズムの結果を共有する手順

```bash
git pull origin main                                      # 最新を取る
git checkout -b 手法名-自分の名前                          # 例：monte-carlo-tsuka

# algos/ の自分のファイルを編集したら，自分の手法だけを学習し直す（既存のファイルは --force で上書き）
python train_all.py --algo monte_carlo --force
python test_env.py                                        # ALL OK を確認

git add models/monte_carlo_*.json algos/monte_carlo.py
git commit -m "モンテカルロ法を更新し，モデルを学習し直した"
git push -u origin 手法名-自分の名前
```

そのあと GitHub で Pull Request を作り，ウヌルーが main に取り込む．

## 守ってほしいこと

- `models/` のファイルは，自分の手法のものだけ変える．`uno_player.html` は取り込んだあとにウヌルーが `python build_page.py` で作り直す．各自のブランチに入れなくてよい．
- ルール（`game.py` の `Rules`）を変えたモデルは main に入れない．ファイル名にルールが入っていないため，別のルールのモデルが混ざると比較できなくなる．別のルールで試した結果は，別のブランチ（例：`experiment/ルールの名前`）に入れる．
- 1回だけの学習結果は，ばらつきで数ポイント変わる．比べるときは，評価の試合数（既定は各2,000試合）と，同じルール・同じ学習相手であることをそろえる．
- 学習の途中の大きなファイル（`results/` の `_q.json` など）は共有しない．`results/` は Git の対象外にしてある．
