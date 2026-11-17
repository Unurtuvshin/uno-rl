"""Gather every teammate's models from all GitHub branches and compare them:  python collect.py [--no-fetch] [--no-page]
Reads models/<ruleset>/*.json of every remote branch (git show, no checkout needed) plus your working copy, writes
collected/models/<ruleset>/*.json, collected/summary.csv, collected/summary.md (tables for the report) and
collected/uno_player_all.html (the player with every rule set of every branch).  Same ruleset name with different rules
on two branches -> the later one is kept as <ruleset>@<branch>."""
import argparse
import csv
import dataclasses
import glob
import json
import os
import subprocess

from game import Rules, make_deck

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "collected")
git = lambda *a: subprocess.check_output(["git", "-C", HERE, *a], encoding="utf8", errors="replace")


def sources():
    """yield (branch, ruleset, filename, text) for every model file on every branch and in the working copy"""
    for ref in git("for-each-ref", "--format=%(refname:short)", "refs/remotes").split():
        if ref.endswith("/HEAD"):
            continue
        for path in git("ls-tree", "-r", "--name-only", ref, "models/").split("\n"):
            parts = path.strip().split("/")
            if len(parts) == 3 and parts[2].endswith(".json"):
                yield ref.split("/", 1)[1], parts[1], parts[2], git("show", f"{ref}:{path}")
    for f in glob.glob(os.path.join(HERE, "models", "*", "*.json")):
        yield "working-copy", os.path.basename(os.path.dirname(f)), os.path.basename(f), open(f, encoding="utf8").read()


def diff_rules(r):
    d = dataclasses.asdict(Rules())
    return ", ".join(f"{k}={v}" for k, v in r.items() if json.loads(json.dumps(d.get(k))) != json.loads(json.dumps(v))) or "(default)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--no-page", action="store_true")
    a = ap.parse_args()
    if not a.no_fetch:
        git("fetch", "--all", "--prune")
    seen, rules_of, rows = {}, {}, []          # seen: (dest ruleset, file) -> sha; rules_of: dest ruleset -> rules json
    for branch, rs, fn, txt in sources():
        m = json.loads(txt)
        if "rules" not in m:
            print(f"skip {branch}:{rs}/{fn} (no rules recorded; retrain with the current train_all.py)")
            continue
        rj = json.dumps(m["rules"], sort_keys=True)
        dest = rs
        if rules_of.setdefault(rs, rj) != rj:
            dest = f"{rs}@{branch.replace('/', '-')}"
            rules_of.setdefault(dest, rj)
        if (dest, fn) in seen:
            continue
        seen[(dest, fn)] = 1
        os.makedirs(os.path.join(OUT, "models", dest), exist_ok=True)
        m["ruleset"] = dest
        json.dump(m, open(os.path.join(OUT, "models", dest, fn), "w"))
        r = m["rules"]
        rows.append(dict(ruleset=dest, branch=branch, algo=m["algo"], train_opp=m["opp"], episodes=m["episodes"],
                         win_vs_random=m["eval"]["random"]["win"], draw_vs_random=m["eval"]["random"]["draw"],
                         win_vs_rule=m["eval"]["rule"]["win"], draw_vs_rule=m["eval"]["rule"]["draw"], n_states=m["n_states"],
                         secs=m["secs"], deck=len(make_deck(Rules(**{**r, "stacking": tuple(map(tuple, r["stacking"])), "copies": tuple(map(tuple, r["copies"]))}))) if "copies" in r else "",
                         rules=diff_rules(r)))
    rows.sort(key=lambda x: (x["ruleset"], x["algo"], x["train_opp"], x["episodes"]))
    with open(os.path.join(OUT, "summary.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    md = ["# UNO RL: all rule sets\n", "Win rates of the greedy policy over 2,000 test games (`draw` = games hitting the 500-move cap).\n"]
    for rs in sorted({r["ruleset"] for r in rows}):
        rr = [r for r in rows if r["ruleset"] == rs]
        sizes = sorted({r["episodes"] for r in rr})
        md += [f"## {rs}\n", f"- branch(es): {', '.join(sorted({r['branch'] for r in rr}))}",
               f"- rules differing from default: {rr[0]['rules']}", f"- deck: {rr[0]['deck']} cards, models: {len(rr)}\n"]
        for opp, title in (("rule", "vs rule-based bot"), ("random", "vs random bot")):
            md += [f"**Win rate {title}** (rows: method / trained against, columns: episodes)\n",
                   "| method | " + " | ".join(f"{n:,}" for n in sizes) + " |", "|---|" + "---|" * len(sizes)]
            for algo in sorted({r["algo"] for r in rr}):
                for to in ("random", "rule"):
                    cell = {r["episodes"]: r for r in rr if r["algo"] == algo and r["train_opp"] == to}
                    if cell:
                        md.append(f"| {algo} / {to} | " + " | ".join(f"{100 * cell[n]['win_vs_' + opp]:.1f}" if n in cell else "-" for n in sizes) + " |")
            md.append("")
        stall = [r for r in rr if r["draw_vs_random"] > .05 or r["draw_vs_rule"] > .05]
        if stall:
            md.append(f"Stalling models (more than 5% draws): {len(stall)} of {len(rr)}; worst {max(max(r['draw_vs_random'], r['draw_vs_rule']) for r in stall):.0%}.\n")
    md += ["## Comparison across rule sets (best win rate over methods, 1M-episode models if present)\n",
           "| rule set | best vs rule bot | method | best vs random bot | method |", "|---|---|---|---|---|"]
    for rs in sorted({r["ruleset"] for r in rows}):
        rr = [r for r in rows if r["ruleset"] == rs]
        top = max(r["episodes"] for r in rr)
        rr = [r for r in rr if r["episodes"] == top]
        br, bn = max(rr, key=lambda r: r["win_vs_rule"]), max(rr, key=lambda r: r["win_vs_random"])
        md.append(f"| {rs} ({top:,} ep.) | {100 * br['win_vs_rule']:.1f}% | {br['algo']} | {100 * bn['win_vs_random']:.1f}% | {bn['algo']} |")
    open(os.path.join(OUT, "summary.md"), "w", encoding="utf8").write("\n".join(md) + "\n")
    print(f"{len(rows)} models, {len({r['ruleset'] for r in rows})} rule sets -> {OUT}")
    if not a.no_page:
        subprocess.check_call(["python", os.path.join(HERE, "build_page.py"), "--models", os.path.join(OUT, "models"), "--out", os.path.join(OUT, "uno_player_all.html")])


main()
