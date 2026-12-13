# -*- coding: utf-8 -*-
"""Tables + figures for the 4-rule-set report. Run from uno-rl: python make_analysis.py <outdir>"""
import glob, json, os, statistics as st, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Meiryo", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#888", "axes.grid": True, "grid.color": "#e5e5e5", "grid.linewidth": 0.8})
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
RS = {"r1-base": "1 基本", "r2-4colours": "2 4色", "r3-fewer-plus": "3 +札少なめ", "r4-no-stacking": "4 重ね出しなし"}
M = {"sarsa": "Sarsa", "bucket_brigade": "バケツリレー", "profit_sharing": "Profit Sharing", "monte_carlo": "モンテカルロ法"}
COL = {"sarsa": "#257de0", "bucket_brigade": "#f47230", "profit_sharing": "#00b894", "monte_carlo": "#f2a600"}
T4 = 2.776  # t(0.975, df=4)

runs = [json.load(open(f)) for f in glob.glob("results/repeats/*.json")]
def sel(rs, al): return [r for r in runs if r["ruleset"] == rs and r["algo"] == al]
def ms(xs): m = st.mean(xs); s = st.stdev(xs) if len(xs) > 1 else 0; return m, s, T4 * s / len(xs) ** 0.5

lines, data = [], {}
lines.append("## 表1 ルールの違いと勝率（対ルールbot、5回平均 ± 95%信頼区間、200,000ゲーム学習）\n")
lines.append("| ルール | " + " | ".join(M.values()) + " |"); lines.append("|---" * 5 + "|")
for rs, rn in RS.items():
    row = []
    for al in M:
        m, s, ci = ms([100 * r["eval"]["rule"]["win"] for r in sel(rs, al)]); data[rs, al] = (m, ci)
        row.append(f"{m:.1f} ± {ci:.1f}")
    lines.append(f"| {rn} | " + " | ".join(row) + " |")
lines.append("\n## 表2 対ランダムbotの勝率（同じモデル、5回平均）\n")
lines.append("| ルール | " + " | ".join(M.values()) + " |"); lines.append("|---" * 5 + "|")
for rs, rn in RS.items():
    lines.append(f"| {rn} | " + " | ".join(f"{ms([100*r['eval']['random']['win'] for r in sel(rs, al)])[0]:.1f}" for al in M) + " |")
lines.append("\n## 表3 各回の勝率（対ルールbot）と訪れた状態数\n")
lines.append("| ルール | 手法 | 5回の勝率 | 標準偏差 | 状態数（平均 / 最大） | 学習時間(秒) |"); lines.append("|---" * 6 + "|")
for rs, rn in RS.items():
    for al, an in M.items():
        R = sorted(sel(rs, al), key=lambda r: r["seed"])
        w = [100 * r["eval"]["rule"]["win"] for r in R]
        lines.append(f"| {rn} | {an} | {', '.join(f'{x:.1f}' for x in w)} | {st.stdev(w):.1f} | "
                     f"{st.mean(r['n_states'] for r in R):.0f} / {R[0]['n_states_max']} | {st.mean(r['secs'] for r in R):.0f} |")
B = [("draw_free", "出せるのに引いた"), ("keep_drawn", "引いた札を出さず保持"), ("stack", "重ね出しできる時に重ねた"),
     ("d4_early", "他も出せる時に+4"), ("numx", "数字: 他色にも同じ数字がある札を選んだ"), ("turns_mean", "平均手数（両者）")]
lines.append("\n## 表4 学習後の行動（対ルールbot 1000ゲーム、5回平均、%は機会に対する割合）\n")
lines.append("| ルール | 手法 | " + " | ".join(b for _, b in B) + " |"); lines.append("|---" * (2 + len(B)) + "|")
for rs, rn in RS.items():
    for al, an in M.items():
        R = sel(rs, al)
        vals = []
        for k, _ in B:
            xs = [r["behaviour"][k] for r in R if r["behaviour"][k] is not None]
            vals.append(f"{st.mean(xs):.1f}" if xs else "–")
        lines.append(f"| {rn} | {an} | " + " | ".join(vals) + " |")
# library (one run each, trained vs rule bot) by size
SZ = [10_000, 20_000, 50_000, 100_000, 200_000, 500_000, 1_000_000]
lines.append("\n## 表5 学習ゲーム数と勝率（対ルールbot、各1回、models/ のモデル）\n")
lines.append("| ルール | 手法 | " + " | ".join(f"{n//1000}k" for n in SZ) + " |"); lines.append("|---" * (2 + len(SZ)) + "|")
lib = {}
for rs, rn in RS.items():
    for al, an in M.items():
        w = [100 * json.load(open(f"models/{rs}/{al}_rule_{n}.json"))["eval"]["rule"]["win"] for n in SZ]; lib[rs, al] = w
        lines.append(f"| {rn} | {an} | " + " | ".join(f"{x:.1f}" for x in w) + " |")
open(os.path.join(OUT, "tables.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

# fig 1: grouped bars with CI
fig, ax = plt.subplots(figsize=(8, 4.2)); W = 0.19
for j, al in enumerate(M):
    xs = [i + (j - 1.5) * (W + 0.01) for i in range(len(RS))]
    ys = [data[rs, al][0] for rs in RS]; es = [data[rs, al][1] for rs in RS]
    ax.bar(xs, ys, W, color=COL[al], label=M[al], yerr=es, capsize=3, error_kw=dict(ecolor="#444", lw=1))
ax.axhline(50, color="#444", lw=1, ls="--"); ax.text(-0.45, 51, "ルールbot同士 = 50%", ha="left", fontsize=9, color="#444")
ax.set_xticks(range(len(RS)), RS.values()); ax.set_ylabel("対ルールbot 勝率 (%)"); ax.set_ylim(0, 65)
ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.13), frameon=False); ax.grid(axis="x", visible=False)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "図1_ルール別勝率.png"), dpi=200); plt.close(fig)

# fig 2: learning curves (training win rate vs rule bot, mean of 5)
fig, axs = plt.subplots(2, 2, figsize=(9, 6), sharex=True, sharey=True)
for ax, (rs, rn) in zip(axs.flat, RS.items()):
    for al in M:
        R = sel(rs, al); n = min(len(r["curve"]) for r in R)
        x = [R[0]["curve"][i]["ep"] / 1000 for i in range(n)]
        y = [100 * st.mean(r["curve"][i]["win"] for r in R) for i in range(n)]
        ax.plot(x, y, color=COL[al], lw=2, label=M[al])
    ax.axhline(50, color="#444", lw=1, ls="--"); ax.set_title(rn, fontsize=11)
for ax in axs[1]: ax.set_xlabel("学習ゲーム数（千）")
for ax in axs[:, 0]: ax.set_ylabel("学習中の勝率 (%)")
axs[0, 0].legend(fontsize=9, frameon=False, loc="lower right")
fig.suptitle("学習曲線（対ルールbot、探索込み、5回平均）", fontsize=11); fig.tight_layout()
fig.savefig(os.path.join(OUT, "図2_学習曲線.png"), dpi=200); plt.close(fig)

# fig 3: win vs training size (library, one run each)
fig, axs = plt.subplots(2, 2, figsize=(9, 6), sharex=True, sharey=True)
for ax, (rs, rn) in zip(axs.flat, RS.items()):
    for al in M:
        ax.plot(SZ, lib[rs, al], color=COL[al], lw=2, marker="o", ms=4, label=M[al])
    ax.axhline(50, color="#444", lw=1, ls="--"); ax.set_xscale("log"); ax.set_title(rn, fontsize=11)
for ax in axs[1]: ax.set_xlabel("学習ゲーム数（対数）")
for ax in axs[:, 0]: ax.set_ylabel("対ルールbot 勝率 (%)")
axs[0, 0].legend(fontsize=9, frameon=False, loc="lower right")
fig.suptitle("学習ゲーム数と勝率（各1回）", fontsize=11); fig.tight_layout()
fig.savefig(os.path.join(OUT, "図3_学習量と勝率.png"), dpi=200); plt.close(fig)
print(open(os.path.join(OUT, "tables.md"), encoding="utf-8").read())
