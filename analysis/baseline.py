import sys, random
sys.path.insert(0, sys.argv[1])
from game import Game, Rules
from opponents import rule_opp, random_opp
BASE = dict(numbers=tuple(range(10)), hand_limit=0, draw_even_if_playable=True, number_choice=True, cap_is_loss=True)
RS = {"r1": {}, "r2": dict(n_colors=4), "r3": dict(copies=(("D2", 1), ("D4", 2))), "r4": dict(stacking=())}
for name, extra in RS.items():
    rules = Rules(**BASE, **extra)
    for opp1 in (rule_opp, random_opp):
        rng = random.Random(1); w = d = 0; N = 4000
        for i in range(N):
            g = Game(rules, rng, start=i % 2)
            while not g.done:
                f = rule_opp if g.cur == 0 else opp1
                g.apply(f(g, g.cur, g.legal_moves(g.cur), rng))
            w += g.winner == 0; d += g.winner is None
        print(name, 'rule vs', opp1.__name__, f'win {100*w/N:.1f} draw {100*d/N:.1f} cards {len(g.deck)+len(g.discard)+sum(map(len,g.hands))}')
