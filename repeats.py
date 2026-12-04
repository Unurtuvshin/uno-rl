"""Repeated runs for the 4 rule sets (report, 12/2026):  python repeats.py [--seeds 5] [--episodes 200000] [--jobs N]
Each (rule set, method, seed) trains against the rule bot, then plays greedy games: win rate vs both bots, the learning
curve, and what the agent does in the situations that matter.  One file per run in results/repeats/ (resumable)."""
import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor

from algos import ALGOS
from algos.common import evaluate, train
from env import UnoEnv
from game import Rules
from opponents import OPPONENTS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results", "repeats")
BASE = dict(numbers=tuple(range(10)), hand_limit=0, draw_even_if_playable=True, number_choice=True, cap_is_loss=True)
RULESETS = {"r1-base": {}, "r2-4colours": dict(n_colors=4), "r3-fewer-plus": dict(copies=(("D2", 1), ("D4", 2))),
            "r4-no-stacking": dict(stacking=())}
METHODS = ["sarsa", "bucket_brigade", "profit_sharing", "monte_carlo"]


def behaviour(ag, env, games):
    """Greedy play: % of chances the agent took for each choice."""
    ab, nc = env.abs, env.abs.nc
    k = {n: i for i, n in enumerate(ab.kinds)}
    cnt = {n: [0, 0] for n in ("draw_free", "keep_drawn", "stack", "d4_early", "numx")}
    turns = []

    def tally(n, hit, ok):
        if ok:
            cnt[n][0] += bool(hit)
            cnt[n][1] += 1

    for _ in range(games):
        s, legal = env.reset()
        done = False
        while not done:
            a = ag.select(s, legal, greedy=True)
            pend, drawn = s[3], s[4]
            plays = [x for x in legal if x < ab.DRAW]
            kinds = {x // nc for x in plays}
            tally("draw_free", a == ab.DRAW, not pend and not drawn and plays and ab.DRAW in legal)
            tally("keep_drawn", a == ab.PASS, drawn and plays)
            tally("stack", a < ab.DRAW, pend and plays)
            tally("d4_early", a < ab.DRAW and a // nc == k.get("D4"), not pend and k.get("D4") in kinds and len(kinds) > 1)
            tally("numx", a < ab.DRAW and a // nc == k["NUMX"], {k["NUM"], k["NUMX"]} <= kinds and a < ab.DRAW and a // nc in (k["NUM"], k["NUMX"]))
            s, legal, _, done = env.step(a)
        turns.append(env.game.turns)
    out = {n: (100 * h / m if m else None) for n, (h, m) in cnt.items()}
    out["turns_mean"] = sum(turns) / len(turns)
    return out


def job(cfg):
    rs, algo, seed, n = cfg
    path = os.path.join(OUT, f"{rs}_{algo}_s{seed}.json")
    if os.path.exists(path):
        return path, "skipped"
    rules = Rules(**BASE, **RULESETS[rs])
    ag, curve, secs = train(ALGOS[algo], UnoEnv(rules, OPPONENTS["rule"], 100 + seed), n, 100 + seed, n // 40)
    ev = {o: dict(zip(("win", "draw", "loss"), evaluate(ag, UnoEnv(rules, OPPONENTS[o], 9000 + seed), 2000))) for o in OPPONENTS}
    beh = behaviour(ag, UnoEnv(rules, OPPONENTS["rule"], 7000 + seed), 1000)
    res = dict(ruleset=rs, algo=algo, seed=seed, episodes=n, secs=round(secs, 1), n_states=len(ag.Q),
               n_states_max=UnoEnv(rules).abs.n_states_max, n_actions=ag.n_actions, eval=ev, behaviour=beh,
               curve=[dict(ep=e, win=w, loss=l) for e, w, l, _, _ in curve])
    json.dump(res, open(path, "w"))
    return path, f"{secs:.0f}s vs rule {ev['rule']['win']:.3f}"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--episodes", type=int, default=200_000)
    p.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = p.parse_args()
    os.makedirs(OUT, exist_ok=True)
    cfgs = [(rs, al, s, a.episodes) for s in range(a.seeds) for rs in RULESETS for al in METHODS]
    with ProcessPoolExecutor(a.jobs) as ex:
        for i, (path, msg) in enumerate(ex.map(job, cfgs), 1):
            print(f"[{i}/{len(cfgs)}] {os.path.basename(path)}  {msg}", flush=True)
