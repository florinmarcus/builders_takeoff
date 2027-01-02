// The one door into the page: takes the contract's file (ticket #549) and lays it out for drawing.
(() => {
'use strict';
// It works nothing out: no sum, no size, no gap. It turns y round (up the sheet in the file, down on the screen),
// makes every word safe to show, and gives a thing of an unknown kind a place of its own, so that nothing is lost.
const READS = 1; // the first number of the contract that this page can read

const sign = (s) => s.replace(/[&<>"'`]/g, (c) => `&#${c.charCodeAt(0)};`);
const plain = (s) => (s || '').replace(/&#(\d+);/g, (_, n) => String.fromCharCode(n)); // and back, for the tab's title and to find a name by what a person types
const PNG = /^data:image\/png;base64,[A-Za-z0-9+/]+=*$/; // the one value that is not made safe to show, so it is this or nothing
const safe = (x) => (typeof x === 'string' ? sign(x) : Array.isArray(x) ? x.map(safe) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).map(([k, v]) => [sign(k), k === 'picture' ? (PNG.test(v) ? v : null) : safe(v)])) : x);
const turn = ([x, y]) => [x, -y];
const KINDS = { room: 'room', 'outside wall': 'out', 'inside wall': 'in', 'inside door': 'door', 'door with no wall held': 'door', stairs: 'stairs', 'hole in a floor': 'hole', 'hole in a ceiling': 'hole' };
const USES = ['living', 'kitchen', 'sleeping', 'wet', 'hall', 'storage'];
const unit = (u) => (u || '').replace(/^m2$/, 'm²');
const many = (kind) => kind.replace(/^(\w+?)(?= (with|in) |$)|(\w+)$/, '$&s'); // room: rooms; door with no wall held: doors with no wall held
const first = (s) => s.charAt(0).toUpperCase() + s.slice(1);

const inside = (r, [x, y]) => { let c = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [a, b] = r[i], [d, e] = r[j]; if ((b > y) !== (e > y) && x < (d - a) * (y - b) / (e - b) + a) c = !c; } return c; };
function pieces(rings) { // a ring inside another is a hole in it; else it is a piece of its own
  const out = [];
  for (const r of rings.map((q) => q.map(turn))) { const o = out.find((p) => p !== r && inside(p[0], r[0])); o ? o.push(r) : out.push([r]); }
  return out;
}

class NotOurs extends Error { constructor(words) { super(words); this.ours = words; } }

function read(file) {
  if (!file || typeof file !== 'object' || typeof file.contract !== 'string') throw new NotOurs('This is not a house that this page can read.');
  const version = parseInt(file.contract, 10);
  if (version > READS) throw new NotOurs('This house was made by a newer version of the tool. This page is too old for it, so it shows nothing rather than half of it.');
  if (version !== READS || !Array.isArray(file.floors) || !Array.isArray(file.things)) throw new NotOurs('This is not a house that this page can read.');
  const d = safe(file), list = (x) => x || [];
  const questions = list(d.questions).map((q, i) => ({ ...q, rank: i + 1 })), asked = Object.fromEntries(questions.map((q) => [q.id, q]));
  const open = questions.filter((q) => q.answer == null), big = new Set(open.slice(0, 5).map((q) => q.id));
  const floors = [...d.floors].sort((a, b) => a.order - b.order).map((f) => {
    const b = f.drawing && f.drawing.box;
    return { id: f.id, name: f.name, order: f.order, notMeasured: f.measured ? null : f.why_not || 'No reason is given.', beside: f.why_beside, over: f.over, picture: f.drawing && f.drawing.picture, box: b && [b[0], -b[3], b[2], -b[1]], main_line: f.main_line, els: [], lost: [], lines: [] };
  });
  // floors that lie one over the other are one pile; the largest pile is the house, the lowest if two are as large. The rest stands beside it
  const piles = []; floors.forEach((f) => { f.over && piles.length ? piles.at(-1).push(f) : piles.push([f]); });
  const size = (p) => p.filter((f) => !f.notMeasured).length, main = piles.reduce((a, b) => (size(b) > size(a) ? b : a), piles[0] || []);
  for (const p of piles) for (const f of p) { f.pile = p; f.beside = p === main ? null : p[0].beside || 'We could not tell how it stands over the floor below.'; }
  const at = Object.fromEntries(floors.map((f) => [f.id, f])), things = {};
  for (const t of d.things) {
    const known = KINDS[t.kind], held = t.held, f = at[t.floor];
    const kind = held === 'thrown out' ? 'no' : held === 'not counted' ? (known === 'stairs' ? 'stairs' : 'nc') : known || 'other';
    const what = first(t.kind), name = !t.name ? (t.kind === 'room' || t.kind === 'space' ? `${what} with no name` : what) : known === 'door' || known === 'hole' || !known && t.kind !== 'space' ? `${what} ${t.name}` : t.name;
    const e = things[t.id] = { ...t, kind, what, name, known, type: USES.includes(t.use) ? t.use : null, poly: t.outline && t.outline.length ? pieces(t.outline) : null, pin: t.at && turn(t.at),
      h: t.top && t.foot ? t.top.m : null, tall: t.top && t.foot ? t.top.m - t.foot.m : null, y0: t.foot ? t.foot.m : 0, flat: known !== 'out' && known !== 'in' && known !== 'door', line: t.middle && t.middle.map(turn), asks: list(t.questions).map((q) => asked[q]).filter(Boolean), own: [], sizes: list(t.sizes).map((s) => ({ ...s, n: s.number, unit: unit(s.unit) })) };
    // its own doubts, each with its one line; and the questions of its whole floor. A file of contract 1.0 does not part them
    e.mine = t.doubts ? t.doubts.map((a) => asked[a.question] && { q: asked[a.question], line: a.text }).filter(Boolean) : e.asks.map((q) => ({ q, line: q.text }));
    e.wide = e.asks.filter((q) => !e.mine.some((a) => a.q === q)); e.alone = t.floor_only === true;
    e.parts = list(t.parts).map((p) => ({ ...p, poly: pieces(p.outline) }));
    e.rank = e.mine.some((a) => big.has(a.q.id));
    if (f) { e.f = f; (e.poly || e.pin ? f.els : f.lost).push(e); } else { e.poly = e.pin = null; e.no_place ||= 'The file does not say on which floor it is.'; } // on no floor: no place to show
  }
  for (const f of floors) f.wide = questions.map((q) => ({ q, kinds: list(q.whole).filter((w) => w.floor === f.id).map((w) => `${many(w.kind)}${w.text ? ` (${w.text})` : ''}`), names: [...new Set(list(q.whole).filter((w) => w.floor === f.id).map((w) => many(w.kind)))] })).filter((w) => w.kinds.length);
  for (const f of floors) f.marked = f.els.some((e) => e.alone) || f.wide.some((w) => w.q.answer == null);
  for (const e of Object.values(things)) if (e.in_wall && things[e.in_wall]) (things[e.in_wall].doors ||= []).push(e);
  const rest = []; // the draft's lines of no one floor
  for (const l of list(d.lines)) {
    const row = { ...l, n: l.number, unit: unit(l.unit), els: list(l.things).filter((id) => things[id] && (things[id].poly || things[id].pin)) };
    if (l.of && things[l.of]) things[l.of].own.push(row); else (at[l.floor] ? at[l.floor].lines : rest).push(row);
  }
  // the doors that the draft counts on a floor: its own lines, as two doors may stand in one place, and the page adds up nothing
  for (const f of floors) f.doors = f.lines.filter((l) => !/^m/.test(l.unit) && list(l.things).some((id) => things[id] && things[id].known === 'door'));
  for (const f of floors) f.main = (f.main_line && f.lines.find((l) => l.id === f.main_line)) || null;
  // the number that stands on a room: the line that the file names
  for (const e of Object.values(things)) e.main = (e.main_line && e.own.find((l) => l.id === e.main_line)) || null;
  if (d.gaps) d.gaps.forEach((g, i) => { const f = at[g.floor]; if (f) { const e = { id: `gap ${i}`, kind: 'gap', name: 'Nothing here', poly: pieces(g.outline), f, asks: [], mine: [], wide: [], own: [], sizes: [] }; f.els.push(e); things[e.id] = e; } });
  const states = new Set(Object.values(things).flatMap((e) => e.parts || []).map((p) => p.state)), tells = [...states].some((s) => s !== 'not known'); // does the house say of any wall whether it is new?
  return { states, tells, floors, piles: [main, ...piles.filter((p) => p !== main).reverse()], things, questions, open, rest, gaps: d.gaps ? null : d.why_no_gaps || 'No reason is given.', job: d.job, notMeasured: list(d.not_measured).map((x) => [x.what, x.why]), edition: d.edition };
}
Object.assign(window.VIEWER ||= {}, { read, safe, plain, sign });
})();
