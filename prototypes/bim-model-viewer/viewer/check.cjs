// Opens the built pages in a real browser, network off, and holds what they show against the file. Pictures go to build/proof.
// Run after the build (ONE=1: the one-file pages, not the folders): NODE_PATH=$(npm root -g) node viewer/check.cjs
const fs = require('fs'), path = require('path'), { chromium } = require('playwright');
const root = path.join(__dirname, '..'), out = path.join(root, 'build'), proof = path.join(out, 'proof'), load = (n) => JSON.parse(fs.readFileSync(path.join(__dirname, 'examples', n + '.json'), 'utf8'));
fs.mkdirSync(proof, { recursive: true });
let bad = 0, good = 0; const is = (what, ok, more = '') => { ok ? good++ : bad++; if (!ok) console.log('NOT OK', what, more); };
const fixed = (l) => (l.number == null ? 'not known' : `${Number.isInteger(l.number) && !/^m/.test(l.unit) ? l.number : l.number.toFixed(1)} ${l.unit === 'm2' ? 'm²' : l.unit}`.trim());

async function open(b, name, phone, steps) {
  const c = await b.newContext({ viewport: phone ? { width: 390, height: 780 } : { width: 1366, height: 768 }, hasTouch: !!phone, isMobile: !!phone, offline: true }), p = await c.newPage(), errors = [], asked = [];
  p.on('pageerror', (e) => errors.push(e.message)); p.on('console', (m) => m.type() === 'error' && errors.push(m.text())); p.on('request', (r) => /^http/.test(r.url()) && asked.push(r.url()));
  await p.goto('file://' + path.join(out, fs.existsSync(path.join(out, name, 'index.html')) && !process.env.ONE ? name + '/index.html' : name + '.html')); await p.waitForTimeout(1200);
  const shot = async (n) => { await p.waitForTimeout(1000); await p.screenshot({ path: path.join(proof, n + '.png') }); };
  await steps(p, shot); is(`${name}: no error`, !errors.length, errors.join('; ')); is(`${name}: asks nothing of the network`, !asked.length, asked.join()); await c.close();
}
const text = (p, s) => p.$eval(s, (e) => e.innerText);
async function numbers(p, d, name) { // each thing and each line of the file is on the page, with the file's own number
  await p.click('[data-b=nums]'); const rows = await p.$$eval('#lines .l', (x) => x.map((r) => [r.dataset.e || '', r.innerText.replace(/\s+/g, ' ')]));
  const cut = await p.$$eval('#lines .l', (x) => x.filter((r) => { const b = r.querySelector('b').getBoundingClientRect(), a = r.getBoundingClientRect(); return b.right > a.right + 1 || r.querySelector('b').scrollWidth > b.width + 1; }).map((r) => r.innerText)); is(`${name}: no number is cut off`, !cut.length, cut[0]);
  const flat = (s) => s.replace(/\s+/g, ' ').trim();
  for (const l of d.lines.filter((x) => !x.of)) is(`${name}: line ${l.id}`, rows.some(([, t]) => t.startsWith(flat(l.item)) && t.endsWith(fixed(l))), l.item);
  for (const t of d.things.filter((x) => x.kind === 'room' && x.held !== 'thrown out' || x.no_place)) is(`${name}: thing ${t.id} in the list`, rows.some(([id]) => id === t.id));
  for (const l of d.lines.filter((x) => x.of)) is(`${name}: line ${l.id} can be found`, rows.some(([id]) => id === l.of), l.item);
  for (const t of d.things.filter((x) => d.lines.some((l) => l.of === x.id) || (x.kind === 'room' && x.held === 'counted'))) {
    await p.click(`#lines [data-e="${t.id}"]`); const c = flat(await text(p, '#card'));
    for (const l of d.lines.filter((x) => x.of === t.id)) is(`${name}: number of ${t.id}, ${l.item}`, c.includes(l.id === t.main_line ? (l.number == null ? 'not known' : l.number.toFixed(1)) : fixed(l)), c);
    is(`${name}: height of ${t.id}`, c.includes(t.top ? `${(t.top.m - (t.foot ? t.foot.m : 0)).toFixed(2)} m` : 'not known') && (!t.top || c.includes(t.top.from)), c);
  }
  for (const q of await p.$$('#lines .l')) await q.click(); // each row can be clicked, one with no place too
  await p.click('[data-b=tour]');
}
async function tour(p, name) { const n = await p.$$eval('#track button', (x) => x.length), all = []; for (let i = 0; i < n; i++) { await p.click(`[data-k="${i}"]`); all.push(await text(p, '#tour')); for (const q of await p.$$('#tour [data-go]')) await q.click(); } return all; }

(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const jobs = {
    async same() { // the same house as in the prototype: the same words and numbers on the house
      const seen = {}; for (const n of ['3-take-me-round', 'viewer-house']) await open(b, n, 0, async (p, shot) => { await p.click('[data-k="1"]'); await p.click('[data-m=top]'); await shot(n); seen[n] = (await p.$$eval('.tags>div', (x) => x.filter((d) => !d.classList.contains('fl')).map((d) => d.innerText.replace(/\s+/g, ' ')))).sort(); seen[n + ' tour'] = await p.$$eval('#track button', (x) => x.map((q) => q.title)); });
      const a = seen['3-take-me-round'], c = seen['viewer-house']; is('the same labels as the prototype', JSON.stringify(a) === JSON.stringify(c), `\n only before: ${a.filter((x) => !c.includes(x))}\n only now: ${c.filter((x) => !a.includes(x))}`);
      const t = seen['3-take-me-round tour'], u = seen['viewer-house tour']; console.log(`tour: ${t.length} stops before, ${u.length} now; only before: ${t.filter((x) => !u.includes(x)).join(', ') || 'none'}; only now: ${u.filter((x) => !t.includes(x)).join(', ') || 'none'}`);
    },
    async house() { const d = load('house'); await open(b, 'viewer-house', 0, async (p, shot) => { await shot('house-1'); await numbers(p, d, 'house'); const t = await tour(p); is('house: the m2 of a space not counted', t.some((x) => x.includes('Plant room') && /not in the draft: 3.4 m²/.test(x))); is('house: the name of the job is its title', /^A made-up house/.test(await p.title())); is('house: red is explained', t[1].includes('Red')); is('house: no word of gaps not worked out', !t.join().includes('not worked out')); await p.click('[data-k="1"]'); await p.click('#lay'); await shot('house-2'); await p.click('#lay'); await p.click('[data-k="4"]'); await shot('house-3'); }); },
    async whole() { const d = load('whole'); is('whole: no gap', Array.isArray(d.gaps) && !d.gaps.length); await open(b, 'viewer-whole', 0, async (p, shot) => { await numbers(p, d, 'whole'); await p.click('[data-k="1"]'); await p.click('[data-m=top]'); await shot('whole-1'); await p.click('[data-k="3"]'); await p.click('[data-m=top]'); await shot('whole-2'); is('whole: nothing red', !(await p.$('.tags .gp'))); }); },
    async hard() {
      const d = load('hard'); await open(b, 'viewer-hard', 0, async (p, shot) => {
        await shot('hard-1'); const flag = () => p.$eval('#flag', (e) => getComputedStyle(e).display); is('hard: gaps not worked out is said on the picture', await flag() === 'block');
        await numbers(p, d, 'hard'); const t = await tour(p), all = t.join('\n'); t.filter((x) => /: the rooms/i.test(x)).forEach((x) => is('hard: and at each floor stop', x.includes('not worked out what is missing') && !x.includes('we have nothing there')));
        for (const w of ['The run did not keep where it stood.', 'Its name stands in the list of rooms, and on no drawing.', 'You gave its length, and not which wall it is.', 'The drawing is too faint to read.', 'It runs past the end of its wall.', 'The file does not say on which floor it is.', '5 rooms, 1 of them with no place to show; 46.5 m² of floor', 'Is there a larder at all?', 'Is the house new, or is it there already?', 'What is this room?']) is(`hard: says "${w}"`, all.includes(w));
        is('hard: a name with signs in it is shown as it stands', all.includes('WC & <b>bath</b>'), ''); for (const q of d.questions.filter((x) => x.answer == null)) is(`hard: ${q.id} is asked`, all.includes(q.text)); is('hard: answered questions are no open doubt', !t.some((x) => /doubt/i.test(x) && x.includes('one room or two')));
        for (const [i, n] of [[1, 'hard-2'], [2, 'hard-3']]) { await p.click(`[data-k="${i}"]`); await shot(n); } const i = t.findIndex((x) => x.includes('can not show where')); await p.click(`[data-k="${i}"]`); await shot('hard-4');
        is('hard: the key has the plain colour', (await text(p, '#kinds')).includes('Kind not known')); await p.click('[data-k="0"]'); await p.click('[data-b=nums]'); await p.click('#lines [data-e="t12"]'); const door = await text(p, '#card'); is('hard: a door has one height', /Height\s*2\.00 m/.test(door) && !door.includes('not known'), door); await p.fill('#find', 'studio'); await p.click('#lines [data-e]'); const c = await text(p, '#card'); is('hard: the answer stands on the card', c.includes('You said: one room'), c); await shot('hard-5');
      });
    },
    async none() { await open(b, 'viewer-newer', 0, async (p, shot) => { await shot('newer'); is('newer: says so', (await text(p, 'body')).includes('newer version of the tool')); is('newer: draws nothing', !(await p.$('canvas'))); }); await open(b, 'viewer-none', 0, async (p) => is('none: says so', (await text(p, 'body')).includes('No house'))); },
    async phone() { await open(b, 'viewer-hard', 1, async (p, shot) => { await shot('phone-hard-1'); await p.tap('[data-k="1"]'); await shot('phone-hard-2'); }); await open(b, 'viewer-house', 1, async (p, shot) => { await p.tap('[data-k="1"]'); await shot('phone-house'); }); },
  };
  await Promise.all((process.argv.length > 2 ? process.argv.slice(2) : Object.keys(jobs)).map((j) => jobs[j]())); await b.close(); console.log(`${good} checks held, ${bad} did not`); process.exit(bad ? 1 : 0);
})();
