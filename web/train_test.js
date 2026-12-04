// node web/train_test.js [episodes] : models trained by the JS port (createTrainer in engine.js) must reach about the same win rates as the Python-trained ones
const fs = require('fs'), path = require('path'), E = require('./engine.js');
const N = +process.argv[2] || 50000;
for (const algo of Object.keys(E.ALGOS)) {
  const t = E.createTrainer(algo, E.DEFAULT_RULES, 'rule', N, 1), t0 = Date.now();
  while (!t.done) t.run(500);
  const m = t.toModel(2000), py = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'models', 'default', `${algo}_rule_${N}.json`), 'utf8'));
  console.log(algo.padEnd(15), `${((Date.now() - t0) / 1000).toFixed(1)}s`, 'JS vs rule', m.eval.rule.win.toFixed(3), 'vs random', m.eval.random.win.toFixed(3), '| Python', py.eval.rule.win.toFixed(3), py.eval.random.win.toFixed(3));
}
const r = { ...E.DEFAULT_RULES, n_colors: 4, numbers: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], hand_limit: 0, copies: [['D2', 1], ['SKIP', 1], ['D4', 4]] };
const t = E.createTrainer('sarsa', r, 'random', 5000, 3); while (!t.done) t.run(500);
const m = t.toModel(500);
console.log('custom 4 colours 0-9 no limit:', m.n_states, 'states, vs random', m.eval.random.win.toFixed(3), 'draw', m.eval.random.draw.toFixed(3));
