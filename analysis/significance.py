"""Welch t-tests behind slide 11: Monte Carlo vs the other methods, per rule set (win rate vs the rule bot, 5 runs each).
python analysis/significance.py   (run in the repository root; standard library only)"""
import glob, json, math, statistics as st


def p_value(a, b):
    va, vb = st.variance(a) / len(a), st.variance(b) / len(b)
    t = abs(st.mean(a) - st.mean(b)) / math.sqrt(va + vb)
    v = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    c = math.gamma((v + 1) / 2) / math.sqrt(v * math.pi) / math.gamma(v / 2)
    n = 20000; h = t / n
    f = lambda x: c * (1 + x * x / v) ** (-(v + 1) / 2)
    return 1 - 2 * h * (sum(f(i * h) for i in range(1, n)) + (f(0) + f(t)) / 2)   # trapezoid rule


assert abs(p_value([1, 2, 3, 4, 5], [2, 3, 4, 5, 6]) - 0.3466) < 1e-3   # t = 1, df = 8

runs = {}
for f in glob.glob("results/repeats/*_s*.json"):
    r = json.load(open(f))
    runs.setdefault((r["ruleset"], r["algo"]), []).append(100 * r["eval"]["rule"]["win"])
assert len(runs) == 16 and all(len(v) == 5 for v in runs.values()), "expected 4 rule sets x 4 methods x 5 runs"

tests = sorted((p_value(v, runs[rs, "monte_carlo"]), rs, m) for (rs, m), v in runs.items() if m != "monte_carlo")
k, holm, bh, still = len(tests), 0, 0, True
print(f"{'rule set':16}{'vs':16}{'diff':>6}{'p':>9}")
for i, (p, rs, m) in enumerate(tests):
    still = still and p <= .05 / (k - i)
    holm += still
    if p <= .05 * (i + 1) / k: bh = i + 1
    print(f"{rs:16}{m:16}{st.mean(runs[rs, 'monte_carlo']) - st.mean(runs[rs, m]):6.1f}{p:9.4f}")
print(f"significant at 5%: uncorrected {sum(p <= .05 for p, *_ in tests)}/{k}, Holm {holm}/{k}, Benjamini-Hochberg {bh}/{k}")
