"""Bundle web/engine.js + models/<ruleset>/*.json + web/player_template.html into one file:  python build_page.py [--models DIR] [--out FILE]"""
import argparse
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--models", default=os.path.join(HERE, "models"))
ap.add_argument("--out", default=os.path.join(HERE, "uno_player.html"))
a = ap.parse_args()
models = {}
for f in sorted(glob.glob(os.path.join(a.models, "*", "*.json"))):
    m = json.load(open(f, encoding="utf8"))
    models[f"{m['ruleset']}/{m['algo']}_{m['opp']}_{m['episodes']}"] = m
tpl = open(os.path.join(HERE, "web", "player_template.html"), encoding="utf8").read()
eng = open(os.path.join(HERE, "web", "engine.js"), encoding="utf8").read()
esc = lambda s: s.replace("</", "<" + chr(92) + "/")           # keep "</script>" out of the embedded data
out = tpl.replace("/*ENGINE*/", "").replace("/*MODELS*/null", esc(json.dumps(models, separators=(",", ":"))))
out = out.replace("<script>\n", "<script>\n" + esc(eng) + "\n</script>\n<script>\n", 1)    # engine in its own script, before the page's
path = a.out
open(path, "w", encoding="utf8").write(out)
print(f"wrote {path}: {len(models)} models, {os.path.getsize(path) / 1e6:.1f} MB")
