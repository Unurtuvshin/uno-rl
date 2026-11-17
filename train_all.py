"""Train a model library once:  python train_all.py [--ruleset NAME --rule key=value ...] [--jobs 6] [--sizes 10000,20000,...]
5 methods x 2 training opponents x 7 sizes -> models/<ruleset>/<algo>_<opp>_<episodes>.json (resumable: existing files are skipped).
Without --rule the ruleset is "default" (the rule sheet).  Each file records its rules, so uno_player.html and collect.py can use it.
Each size is its own run (the exploration schedule ends at that size).  Each file holds the Q table (int16, Q*10000, for
bucket brigade the bid c*Q) and the greedy win rate vs both bots.  uno_player.html is built from these with build_page.py."""
import argparse
import dataclasses
import base64
import json
import os
import sys
import time
from array import array
from concurrent.futures import ProcessPoolExecutor

from algos import ALGOS
from algos.common import evaluate, train
from env import UnoEnv
from game import Rules
from opponents import OPPONENTS
from run import parse_rules

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = [10_000, 20_000, 50_000, 100_000, 200_000, 500_000, 1_000_000]
EVAL = 2000


def pack(ag, ranges):
    idx, val = array("H"), array("h")
    for s, row in ag.Q.items():
        if not any(row):
            continue
        i = 0
        for x, m in zip(s, ranges):
            i = i * m + x
        idx.append(i)
        val.extend(max(-32000, min(32000, round(v * ag.scale * 10000))) for v in row)
    if sys.byteorder == "big":
        idx.byteswap()
        val.byteswap()
    return base64.b64encode(idx.tobytes()).decode(), base64.b64encode(val.tobytes()).decode()


def job(cfg):
    algo, opp, n, out, force, rd, ruleset = cfg
    path = os.path.join(out, f"{algo}_{opp}_{n}.json")
    if os.path.exists(path) and not force:
        return path, "skipped"
    rules, seed = Rules(**{**rd, "stacking": tuple(map(tuple, rd["stacking"])), "copies": tuple(map(tuple, rd["copies"]))}), list(ALGOS).index(algo)
    ag, _, secs = train(ALGOS[algo], UnoEnv(rules, OPPONENTS[opp], seed), n, seed, max(n // 10, 1))
    ev = {}
    for name, o in OPPONENTS.items():
        w, d, l = evaluate(ag, UnoEnv(rules, o, seed + 10_000), EVAL)
        ev[name] = dict(win=w, draw=d, loss=l)
    ranges = UnoEnv(rules).abs.ranges
    idx, val = pack(ag, ranges)
    with open(path, "w") as f:
        json.dump(dict(ruleset=ruleset, rules=rd, algo=algo, opp=opp, episodes=n, n_states=len(ag.Q), secs=round(secs, 1), eval=ev, eval_games=EVAL,
                       ranges=list(ranges), n_actions=ag.n_actions, idx=idx, val=val), f)
    return path, f"{secs:.0f}s, vs random {ev['random']['win']:.2f}, vs rule {ev['rule']['win']:.2f}"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    p.add_argument("--sizes", default=",".join(map(str, SIZES)))
    p.add_argument("--algo", default="all", help="one or more of the method names, comma separated")
    p.add_argument("--force", action="store_true", help="retrain and overwrite existing models (use after changing your own algos/<name>.py)")
    p.add_argument("--ruleset", default=None, help="name of the rule set = folder under models/ (default: 'default' when no --rule is given)")
    p.add_argument("--rule", action="append", default=[], help="key=value like run.py, repeatable, e.g. --rule 'numbers=(1,)' --rule n_colors=4")
    g = p.add_argument_group("shorthand for a general game (each is optional; unset ones keep the rule-sheet value)")
    g.add_argument("--colors", type=int, choices=[1, 2, 3, 4], help="number of colours")
    g.add_argument("--numbers", type=int, choices=range(1, 11), metavar="N", help="number cards 0..N-1 per colour (N = 1..10)")
    g.add_argument("--d2", type=int, choices=range(0, 5), metavar="K", help="+2 cards per colour (0 = none)")
    g.add_argument("--skip", type=int, choices=range(0, 5), metavar="K", help="skip cards per colour (0 = none)")
    g.add_argument("--d4", type=int, choices=[0, 2, 4, 6, 8], help="+4 cards in the whole deck (0 = none)")
    g.add_argument("--limit", type=int, help="lose when holding this many cards; 0 = no limit")
    a = p.parse_args()
    flags = {k: v for k, v in dict(c=a.colors, n=a.numbers, plus2x=a.d2, skipx=a.skip, plus4x=a.d4, limit=a.limit).items() if v is not None}
    if (a.rule or flags) and not (a.ruleset or flags):
        p.error("--ruleset NAME is required together with --rule")
    rules = parse_rules(a.rule)
    if flags:                                  # shorthand flags override --rule and the rule sheet
        r = dataclasses.asdict(rules)
        cp, sp = dict(map(tuple, r["copies"])), [k for k in r["specials"]]
        if a.colors is not None: r["n_colors"] = a.colors
        if a.numbers is not None: r["numbers"] = tuple(range(a.numbers))
        if a.limit is not None: r["hand_limit"] = a.limit
        for flag, kind in ((a.d2, "D2"), (a.skip, "SKIP"), (a.d4, "D4")):
            if flag is not None:
                cp[kind] = flag
                if flag and kind not in sp: sp.append(kind)
                if not flag and kind in sp: sp.remove(kind)
        r["specials"], r["copies"] = tuple(k for k in ("SKIP", "REV", "D2", "WILD", "D4") if k in sp), tuple(cp.items())
        rules = Rules(**r)
    rd = dataclasses.asdict(rules)
    name = a.ruleset or ("-".join(f"{k}{v}" for k, v in flags.items()) if flags else "default")
    out = os.path.join(HERE, "models", name)
    os.makedirs(out, exist_ok=True)
    algos = list(ALGOS) if a.algo == "all" else a.algo.split(",")
    cfgs = [(al, o, int(n), out, a.force, rd, name) for n in sorted(map(int, a.sizes.split(",")), reverse=True) for al in algos for o in OPPONENTS]
    t0 = time.time()
    with ProcessPoolExecutor(a.jobs) as ex:
        for i, (path, msg) in enumerate(ex.map(job, cfgs), 1):
            print(f"[{i}/{len(cfgs)}] {os.path.basename(path)}  {msg}", flush=True)
    print(f"done in {time.time() - t0:.0f}s")
