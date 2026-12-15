"""Follow-up to the 12/14 questions:  python repeats_400k.py [--seeds 30] [--hours 3.5] [--jobs N] [--selftest] [--smoke]
1. Opponent's last action in the state?  "old" = 6-part state, "opp" = the same plus what the opponent did last.
2. Why draw with a playable card?        draw rate split by what was playable, Q gap, and win rate with free draws forbidden.
3. Has learning finished?                tau falls 1.0 -> 0.05 over the first 200k games (exactly as in repeats.py) and then
                                         stays at 0.05 to 400k; greedy test every 50k games.
Imports the shared code unchanged.  One file per run in results/repeats_400k/ (resumable).
No new run starts after --hours; all 4 rule sets x 4 methods x 2 states are done for one seed before the next."""
import argparse
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor

from algos import ALGOS
from algos.common import Agent, evaluate
from env import UnoEnv
from game import Rules
from opponents import OPPONENTS
from repeats import BASE, METHODS, RULESETS, behaviour

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results", "repeats_400k")
OLD = os.path.join(HERE, "results", "repeats")
DECAY, TOTAL, STEP, WINDOW = 200_000, 400_000, 50_000, 5_000
NONE, SAME, CHANGED, DREW = range(4)          # opponent's last action


class OppEnv(UnoEnv):
    """Adds the opponent's last action: nothing yet / penalty draw, played keeping the colour, changed the colour, drew."""

    def _to_agent(self):
        g = self.game
        if g.turns == 0:
            self.last = NONE
        while not g.done and g.cur != 0:
            mv = self.opponent(g, g.cur, g.legal_moves(g.cur), self.rng)
            if mv[0] == "play":
                self.last = SAME if mv[2] == g.top_color else CHANGED
            elif mv[0] == "draw":
                self.last = NONE if g.pend else DREW
            g.apply(mv)

    def _obs(self):
        s, legal = super()._obs()
        return (None if s is None else s + (self.last,)), legal


ENVS = {"old": UnoEnv, "opp": OppEnv}


def free_draws(ag, env, games, forbid):
    """Greedy play. Returns (win rate, stats on turns where a card was playable and drawing was optional)."""
    ab = env.abs
    num = {k * ab.nc + c for k, n in enumerate(ab.kinds) if n in ("NUM", "NUMX") for c in range(ab.nc)}
    wins, n_num, d_num, n_sp, d_sp, gaps = 0, 0, 0, 0, 0, []
    for _ in range(games):
        s, legal = env.reset()
        done = False
        while not done:
            plays = [x for x in legal if x < ab.DRAW]
            free = plays and ab.DRAW in legal and not s[3] and not s[4]
            a = ag.select(s, plays if free and forbid else legal, greedy=True)
            if free:
                drew = a == ab.DRAW
                if num & set(plays):
                    n_num += 1; d_num += drew
                else:
                    n_sp += 1; d_sp += drew
                if drew:
                    q = ag.q(s)
                    gaps.append(q[a] - max(q[x] for x in plays))
            s, legal, r, done = env.step(a)
        wins += r == 1
    return wins / games, dict(n_num=n_num, d_num=d_num, n_special=n_sp, d_special=d_sp,
                              gap_mean=sum(gaps) / len(gaps) if gaps else None)


def run(rs, algo, state, seed, total=TOTAL, decay_games=DECAY, step=STEP, games=2000):
    rules, Env, A = Rules(**BASE, **RULESETS[rs]), ENVS[state], ALGOS[algo]
    env = Env(rules, OPPONENTS["rule"], 100 + seed)
    ag = Agent(A, env.n_actions, 100 + seed)
    decay = (ag.hp["tau_min"] / ag.hp["tau0"]) ** (1 / decay_games)
    curve, checks, w, l, t0 = [], [], 0, 0, time.time()
    for ep in range(1, total + 1):
        r = A.episode(ag, env)
        w += r == 1
        l += r == -1
        ag.tau = max(ag.hp["tau_min"], ag.tau * decay)
        if ep % WINDOW == 0:
            curve.append(dict(ep=ep, win=w / WINDOW, loss=l / WINDOW))
            w = l = 0
        if ep % step == 0:
            keep, n_states = ag.rng.getstate(), len(ag.Q)          # testing must not disturb the training run
            ev = {o: dict(zip(("win", "draw", "loss"), evaluate(ag, Env(rules, OPPONENTS[o], 9000 + seed), games))) for o in OPPONENTS}
            beh = behaviour(ag, Env(rules, OPPONENTS["rule"], 7000 + seed), games // 2)
            _, fd = free_draws(ag, Env(rules, OPPONENTS["rule"], 5000 + seed), games, False)
            nodraw, _ = free_draws(ag, Env(rules, OPPONENTS["rule"], 9000 + seed), games, True)
            checks.append(dict(ep=ep, n_states=n_states, eval=ev, behaviour=beh, free=fd, win_nodraw=nodraw))
            ag.rng.setstate(keep)
    return dict(ruleset=rs, algo=algo, state=state, seed=seed, episodes=total, secs=round(time.time() - t0, 1),
                n_states_max=env.abs.n_states_max * (4 if state == "opp" else 1), curve=curve, checks=checks)


def job(cfg):
    rs, algo, state, seed, deadline, smoke = cfg
    path = os.path.join(OUT, f"{rs}_{algo}_{state}_s{seed}.json")
    if os.path.exists(path) and not smoke:
        return path, "skipped"
    if time.time() > deadline:
        return path, None
    if smoke:                                                       # quick check of the whole chain, saves nothing
        return path, f"smoke {run(rs, algo, state, seed, 800, 400, 400, 20)['secs']}s"
    res = run(rs, algo, state, seed)
    note = ""
    if state == "old" and os.path.exists(os.path.join(OLD, f"{rs}_{algo}_s{seed}.json")):                                              # first 200k games must equal the published run
        old = json.load(open(os.path.join(OLD, f"{rs}_{algo}_s{seed}.json")))
        ck = next(c for c in res["checks"] if c["ep"] == DECAY)
        res["matches_200k"] = old["curve"] == res["curve"][:40] and old["eval"]["rule"] == ck["eval"]["rule"]
        note = f"  matches 200k run: {res['matches_200k']}"
    with open(path + ".tmp", "w") as f:
        json.dump(res, f)
    os.replace(path + ".tmp", path)
    c = res["checks"]
    return path, f"{res['secs']:.0f}s  200k {c[3]['eval']['rule']['win']:.3f}  400k {c[-1]['eval']['rule']['win']:.3f}{note}"


def selftest():
    env = OppEnv(Rules(**BASE), OPPONENTS["rule"], 1)
    seen = set()
    for _ in range(300):
        s, legal = env.reset()
        done = False
        while not done:
            assert len(s) == 7 and s[:6] == env.abs.encode(env.game)[0]
            if s[6] in (SAME, CHANGED) and env.game.discard[-1][0] < 4:
                assert env.game.discard[-1][0] == env.game.top_color
            seen.add(s[6])
            s, legal, _, done = env.step(env.rng.choice(legal))
    assert seen == {NONE, SAME, CHANGED, DREW}, seen
    a = run("r1-base", "sarsa", "opp", 0, 4000, 2000, 2000, 200)
    b = run("r1-base", "sarsa", "opp", 0, 4000, 2000, 4000, 200)
    assert a["checks"][-1]["eval"] == b["checks"][-1]["eval"]       # checkpoints do not change the training
    print("ok")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--hours", type=float, default=3.5)
    p.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args()
    if a.selftest:
        raise SystemExit(selftest())
    if os.name == "nt":                                             # keep Windows awake while this program is open
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    os.makedirs(OUT, exist_ok=True)
    end = time.time() + a.hours * 3600
    print("No new run starts after", time.strftime("%H:%M", time.localtime(end)), flush=True)
    cfgs = [(rs, al, st, s, end, a.smoke) for s in range(1 if a.smoke else a.seeds) for rs in RULESETS for al in METHODS for st in ENVS]
    n = 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for path, msg in ex.map(job, cfgs):
            if msg:
                n += 1
                print(f"{time.strftime('%H:%M')} [{n}] {os.path.basename(path)}  {msg}", flush=True)
    print("FINISHED:", n, "runs ready", flush=True)
