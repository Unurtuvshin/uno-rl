"""Numbers and figure for the report section on the follow-up runs:  python analysis/report_400k.py <figure dir>
Uses the seeds finished for every case, so all 32 cases have the same number of repeats.  Differences are paired by seed."""
import collections, glob, json, math, os, statistics as st, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import t as T
plt.rcParams.update({"font.family": "Meiryo", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#888", "axes.grid": True, "grid.color": "#e5e5e5", "grid.linewidth": 0.8})
RS = {"r1-base": "1 基本", "r2-4colours": "2 4色", "r3-fewer-plus": "3 +札少なめ", "r4-no-stacking": "4 重ね出しなし"}
M = {"sarsa": "Sarsa", "bucket_brigade": "バケツリレー", "profit_sharing": "Profit Sharing", "monte_carlo": "モンテカルロ法"}
COL = {"sarsa": "#257de0", "bucket_brigade": "#f47230", "profit_sharing": "#00b894", "monte_carlo": "#f2a600"}
D = collections.defaultdict(dict)
for f in glob.glob("results/repeats_400k/*.json"):
    r = json.load(open(f)); D[r["ruleset"], r["algo"], r["state"]][r["seed"]] = r
seeds = sorted(set.intersection(*(set(v) for v in D.values()))); n = len(seeds)
assert len(D) == 32
q = T.ppf(.975, n - 1)
win = lambda rs, al, s, i: [100 * D[rs, al, s][k]["checks"][i]["eval"]["rule"]["win"] for k in seeds]
ban = lambda rs, al, s: [100 * D[rs, al, s][k]["checks"][7]["win_nodraw"] for k in seeds]
def draw(rs, al, s, i, kinds=("num", "special")):
    F = [D[rs, al, s][k]["checks"][i]["free"] for k in seeds]
    return 100 * sum(f["d_" + x] for f in F for x in kinds) / sum(f["n_" + x] for f in F for x in kinds)
def table(name, fa, fb):
    print(f"\n{name}  (n={n})"); rows = []
    for rs in RS:
        for al in M:
            a, b = fa(rs, al), fb(rs, al); d = [y - x for x, y in zip(a, b)]
            se = st.stdev(d) / math.sqrt(n); tt = st.mean(d) / se
            rows.append([2 * T.sf(abs(tt), n - 1), rs, al, st.mean(a), st.mean(b), st.mean(d), q * se, tt])
    ok, sig = True, set()
    for i, r in enumerate(sorted(rows)):
        ok = ok and r[0] <= .05 / (len(rows) - i)
        if ok: sig.add((r[1], r[2]))
    for p, rs, al, a, b, d, ci, tt in rows:
        print(f"{rs:15}{al:15}{a:6.1f}{b:6.1f}{d:+6.1f} ±{ci:.1f} t={tt:.1f} p={p:.2g} {'HOLM' if (rs, al) in sig else ''}")
table("200k -> 400k, old state", lambda r, a: win(r, a, "old", 3), lambda r, a: win(r, a, "old", 7))
table("400k normal -> free draws banned", lambda r, a: win(r, a, "old", 7), lambda r, a: ban(r, a, "old"))
table("old -> opponent's last action, 400k", lambda r, a: win(r, a, "old", 7), lambda r, a: win(r, a, "opp", 7))
print("\nMonte Carlo minus others, 400k normal | banned (paired)")
for rs in RS:
    for al in list(M)[:3]:
        o = []
        for f in (lambda a: win(rs, a, "old", 7), lambda a: ban(rs, a, "old")):
            d = [x - y for x, y in zip(f("monte_carlo"), f(al))]; o.append(f"{st.mean(d):+.1f} ±{q * st.stdev(d) / math.sqrt(n):.1f}")
        print(f"{rs:15}{al:15}", " | ".join(o))
print("\ndraw rate % 400k: all, number playable, only specials playable; states old/opp")
for rs in RS:
    for al in M:
        print(f"{rs:15}{al:15}{draw(rs, al, 'old', 7):6.1f}{draw(rs, al, 'old', 7, ['num']):6.1f}{draw(rs, al, 'old', 7, ['special']):6.1f}",
              *(round(st.mean(D[rs, al, s][k]["checks"][7]["n_states"] for k in seeds)) for s in ("old", "opp")))
fig, axs = plt.subplots(2, 2, figsize=(8.4, 5.6), sharex=True, sharey=True)
X = [50 * i for i in range(1, 9)]
for ax, (rs, rn) in zip(axs.flat, RS.items()):
    ax.axvline(200, color="#888", lw=1, ls="--")
    for al, an in M.items():
        Y = [win(rs, al, "old", i) for i in range(8)]; m = [st.mean(y) for y in Y]; c = [q * st.stdev(y) / math.sqrt(n) for y in Y]
        ax.plot(X, m, "o-", ms=3.5, lw=1.6, color=COL[al], label=an)
        ax.fill_between(X, [a - b for a, b in zip(m, c)], [a + b for a, b in zip(m, c)], color=COL[al], alpha=.18, lw=0)
    ax.set_title(rn, fontsize=10); ax.set_ylim(0, 60); ax.set_xticks([100, 200, 300, 400])
axs[0, 0].text(205, 4, "探索を最小で固定 →", fontsize=8.5, color="#555")
for a in axs[1]: a.set_xlabel("学習ゲーム数（千）")
for a in axs[:, 0]: a.set_ylabel("対ルールbot 勝率 (%)")
fig.legend(*axs[0, 0].get_legend_handles_labels(), loc="upper center", ncol=4, frameon=False)
fig.tight_layout(rect=(0, 0, 1, .95)); fig.savefig(os.path.join(sys.argv[1], "図4_40万ゲーム.png"), dpi=200)
