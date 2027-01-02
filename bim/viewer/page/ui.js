// The card of one thing, the card of a floor, and the box that says what to show.
(() => {
'use strict';
const { LAYERS, plain, sign } = window.VIEWER;
const $ = (s, r = document) => r.querySelector(s);
const m = (v) => v.toFixed(2) /* as the draft's own cells show it */, row = (a, b) => `<tr><td>${a}<td>${b}`;
const from = (x) => (x.from ? `<small>${x.from}</small>` : '');
const num = (l) => (l.n == null ? 'not known' : `${Number.isInteger(l.n) && !/^m[²\d]?$/.test(l.unit) ? l.n : m(l.n)} ${l.unit}`.trim());
const size = (e, what) => { const s = e.sizes.find((q) => q.what.includes(what) && q.unit === 'm'); return s ? s.n : null; };
// a height is from foot to top: where the foot is not known, only how high the top is can be said
const height = (e) => (e.tall != null ? `${m(e.tall)} m${from(e.top)}` : e.top ? `not known. Its top is ${m(e.top.m)} m above the floor${from(e.top)}` : 'not known');

function front(e) { // one wall, seen from the front: its middle line rolled out flat, and its doors where they stand along it
  const len = size(e, 'length'); if (len == null) return '';
  const known = e.h != null, h = known ? e.h - e.y0 : 1, full = known ? h : 2.2, W = 300, k = (W - 20) / Math.max(len, 2.5), H = Math.min(full * k, 190), ky = H / full, x = (v) => 10 + v * k, Y = (v) => H + 16 - v * ky, wide = len * k > 120;
  const ds = (e.doors || []).filter((d) => d.along && d.held === 'counted');
  const doors = ds.map((d) => { const [a, b] = d.along, t = d.h != null ? d.h - d.y0 : Math.min(h, 1); return `<rect x="${x(a)}" y="${Y(t)}" width="${(b - a) * k}" height="${t * ky}" style="fill:var(--door)"/>`; }).join('');
  return `<figure><svg viewBox="0 0 ${W} ${H + 42}" role="img" aria-label="This wall from the front">${known
    ? `<rect x="10" y="${Y(h)}" width="${len * k}" height="${h * ky}" fill="#cdbba6" stroke="#20262a"/>`
    : `<rect x="10" y="${Y(1)}" width="${len * k}" height="${ky}" fill="#e6ddd0"/><path d="M10 ${Y(1)}V${Y(0)}H${x(len)}V${Y(1)}" fill="none" stroke="#20262a"/><path d="M10 ${Y(1)}V${Y(2.1)}H${x(len)}V${Y(1)}" fill="none" stroke="#20262a" stroke-dasharray="5 5"/><text x="${wide ? x(len / 2) : x(len) + 8}" y="${Y(1.5)}" text-anchor="${wide ? 'middle' : 'start'}">height not known</text>`}
    ${doors}<path d="M10 ${H + 24}H${x(len)}M10 ${H + 20}v8M${x(len)} ${H + 20}v8" stroke="#20262a"/><text x="${x(len / 2)}" y="${H + 39}" text-anchor="middle">${m(len)} m</text></svg><figcaption>${e.line && e.line.length > 2 ? 'This wall from the front, rolled out flat' : 'This wall from the front'}${ds.length ? `. Coloured: ${ds.length === 1 ? 'its door' : 'its doors'}${ds.some((d) => d.h == null) ? '; drawn low, the height is not known' : ''}` : ''}${e.kind === 'out' ? '. Windows and outside doors are not measured' : ''}</figcaption></figure>`;
}
function stair(e) { // the staircase from above: its place is all we hold
  const a = size(e, 'width'), b = size(e, 'length'); if (a == null || b == null) return ''; const k = Math.min(34, 200 / b), w = a * k, r = b * k;
  return `<figure><svg viewBox="0 0 300 ${w + 44}" role="img" aria-label="The staircase from above"><rect x="60" y="8" width="${r}" height="${w}" fill="#b18bc9" stroke="#20262a"/><text x="${60 + r / 2}" y="${w + 30}" text-anchor="middle">${m(b)} m</text><text x="54" y="${w / 2 + 13}" text-anchor="end">${m(a)} m</text></svg><figcaption>The staircase from above. We hold only its place</figcaption></figure>`;
}
const MOST = 6, LINE = 120, cut = (s) => { const w = plain(s); if (w.length <= LINE) return s; return `${sign(w.slice(0, w.lastIndexOf(' ', LINE - 1) || LINE))} …`; };
const first = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const row1 = (q, line) => `<button class="l" data-q="${q.id}"><span>${first(cut(line))}${q.answer == null ? '' : ` <b>You said: ${q.answer}</b>`}</span></button>`;
function sure(e) { // how sure, and each doubt of its own in one line; those of the whole floor are told once, on the floor's card
  if (!e.sure && !e.asks.length) return ''; const calm = e.sure === 'no doubt found' || e.sure === 'by your answer', n = e.wide.length;
  const word = e.alone ? 'In doubt only as its whole floor is.' : e.sure ? `${e.sure.charAt(0).toUpperCase() + e.sure.slice(1)}.` : e.mine.length ? 'We ask you:' : '';
  const floor = n ? `<button class="l" data-floor="${e.f ? e.f.id : ''}"><span>${n === 1 ? 'One question is' : `${n} questions are`} about the whole floor, and so about this too</span></button>` : '';
  const rows = (of) => of.slice(0, MOST).map((a) => row1(a.q, a.line)).join('') + (of.length > MOST ? `<details><summary>And ${of.length - MOST} more</summary>${of.slice(MOST).map((a) => row1(a.q, a.line)).join('')}</details>` : '');
  const open = e.mine.filter((a) => a.q.answer == null), said = e.mine.filter((a) => a.q.answer != null), yours = e.sure === 'by your answer'; // what a person said, and what is still open, never under one word
  const [one, two, then] = yours ? [said, open, 'Still asked:'] : [open, said, 'By your answer:'];
  // a question that makes it no less sure is a remark, under a word of its own
  if (e.alone || e.sure === 'no doubt found') return `<div class="sure ${calm ? 'ok' : 'q'}"><b>${word}</b>${floor}${open.length ? `<b>To note:</b>${rows(open)}` : ''}${said.length ? `<b>By your answer:</b>${rows(said)}` : ''}</div>`;
  return `<div class="sure ${calm ? 'ok' : 'q'}">${word ? `<b>${word}</b>` : ''}${rows(one)}${two.length ? `<b>${then}</b>${rows(two)}` : ''}${floor}</div>`;
}
const btn = (e, t) => `<button class="l" data-go="${e.id}"><span><b>${e.name}</b>${e.f ? `, ${e.f.name}` : ''}<small>${t}</small></span></button>`;
function about(q, v) { // what a question is about: whole floors, once each, then the single things
  const wide = v.data.floors.flatMap((f) => f.wide.filter((w) => w.q === q).map((w) => `<li><span><b>${f.name}</b>, the ${w.kinds.join(', ')}</span></li>`)), on = Object.values(v.data.things).filter((e) => e.mine.some((a) => a.q === q));
  const list = on.map((e) => btn(e, e.mine.find((a) => a.q === q).line)).join('');
  return `${wide.length ? `<p>It is about the whole floor:</p><ul>${wide.join('')}</ul>` : ''}${on.length ? `<p>It is about ${on.length === 1 ? 'this' : `these ${on.length}`}:</p>${on.length > 12 ? `<details><summary>Show all ${on.length}</summary>${list}</details>` : list}` : wide.length ? '' : '<p class="made">It points to no one thing in the house.</p>'}`;
}
const askCard = (q, v, back) => `${back ? `<button class="back" ${back.kind ? 'data-go' : 'data-floor'}="${back.id}">Back to ${back.name}</button>` : ''}<h2>Question ${q.rank}</h2><p class="big">${q.text}</p>${q.answer == null ? '' : `<p><b>You said: ${q.answer}</b></p>`}${about(q, v)}`;
const SEE = '<button class="see" data-see>Show the drawing under it</button>';
const isNew = (e) => { // new, or there already: one line, and where the wall changes on its way one for each part
  const P = e.parts || [], by = (p) => (p.by ? `<small>${p.by}</small>` : ''), up = (s) => s.charAt(0).toUpperCase() + s.slice(1);
  return P.length ? P.map((p, i) => row(i ? '' : 'New, or there already', `${P.length > 1 ? `${m(p.from)} to ${m(p.to)} m: ${p.state}` : up(p.state)}${by(p)}`)).join('') : '';
};
function card(e) {
  const where = `<p class="where">${e.f ? e.f.name : ''}${e.kind !== 'gap' && e.what.toLowerCase() !== e.name.toLowerCase() ? `${e.f ? ', ' : ''}${e.what.toLowerCase()}` : ''}</p><h2>${e.name}</h2>`;
  if (e.kind === 'gap') return `${where}<p class="gone">We have no room, no wall and no stairs at this spot. It is in none of the numbers.</p><p>Look at the drawing under it: what should be here?</p>${SEE}`;
  const big = e.main ? `<p class="num">${e.main.n == null ? 'not known' : m(e.main.n)} <small>${e.main.n == null ? '' : e.main.unit} floor</small></p>` : e.known === 'door' && size(e, 'width') != null ? `<p class="num">${m(size(e, 'width'))} <small>m wide</small></p>` : '';
  const mine = e.own.filter((l) => l !== e.main).map((l) => row(l.item, num(l))).join(''), sizes = e.sizes.map((s) => row(`${s.what.charAt(0).toUpperCase() + s.what.slice(1)}`, s.n == null ? `not known${from(s)}` : `${m(s.n)} ${s.unit}${from(s)}`)).join('');
  const tall = size(e, 'height') != null ? '' : e.known === 'room' ? row('Ceiling height', height(e)) : e.held === 'thrown out' || e.kind === 'nc' || e.known === 'hole' && !e.top ? '' : row('Height', e.top ? height(e) : e.known === 'out' || e.known === 'in' ? 'not known, so drawn 1 m high' : 'not known');
  const lost = e.poly || e.pin ? '' : `<p class="why"><b>No place to show.</b> ${e.no_place || 'No reason is given.'}</p>`;
  const state = e.held === 'not counted' ? `<p class="why"><b>Not counted.</b> ${e.why || 'No reason is given.'}</p>` : e.held === 'thrown out' ? `<p class="why"><b>Thrown out by our checks.</b> ${e.why || 'No reason is given.'}</p>` : '';
  const none = e.held === 'counted' ? '' : row('In the numbers', 'no');
  return `${where}${state}${lost}${big}${e.known === 'out' || e.known === 'in' ? front(e) : ''}${e.known === 'stairs' ? stair(e) : ''}<table>${isNew(e)}${mine}${tall}${none}</table>${sizes ? `<table class="sz"><tr><th colspan="2">Size of this one</th>${sizes}</table>` : ''}${e.held === 'counted' && e.why ? `<p>${e.why}</p>` : ''}${sure(e)}${e.held === 'thrown out' && !lost ? `<p>Were we wrong? Look at the drawing under it.</p>${SEE}` : ''}`;
}
const asked = (f) => (f.wide.length ? `<div class="sure q"><b>Asked about the whole floor:</b>${f.wide.map((w) => `<button class="l" data-q="${w.q.id}"><span>${w.q.text.split('\n')[0]}${w.q.answer == null ? '' : ` <b>You said: ${w.q.answer}</b>`}<small>About the ${w.names.join(', ')}</small></span></button>`).join('')}</div>` : '');
// what is known of the heights of one floor, in words
function heights(f) {
  const say = (k, name) => {
    const w = f.els.filter((e) => e.kind === k); if (!w.length) return ''; const known = w.filter((e) => e.tall != null), tall = (e) => m(e.tall), one = new Set(known.map(tall)), src = [...new Set(known.map((e) => e.top.from).filter(Boolean))].join('; ');
    if (!known.length) return `${name}: height not known, so drawn 1 m high.`;
    if (known.length === w.length && one.size === 1) return `${name}: ${tall(known[0])} m high${src ? ` (${src})` : ''}.`;
    if (known.length === w.length) return `${name}: each height is known, and they are not all the same. Click a wall to see its own.`;
    return `${name}: some heights are known, some not. One that is not known is drawn 1 m high.`;
  };
  return [say('in', 'Inside walls'), say('out', 'Outside walls')].filter(Boolean).join(' ');
}
const noGaps = (v) => `<p class="nogap"><b>We have not worked out what is missing.</b> So there is no red here, and no red does not mean that all is there. ${v.data.gaps}</p>`;
function floorCard(f, v) {
  return `<h2>${f.name}</h2>${f.notMeasured ? `<p class="why"><b>Not measured.</b> ${f.notMeasured} You see the drawing alone.</p>` : ''}${f.beside ? `<p>Stands beside the house. ${f.beside}</p>` : ''}${f.notMeasured ? '' : `${v.data.gaps ? noGaps(v) : ''}<p>${heights(f)}</p><table>${f.lines.map((l) => row(`${l.item}<small>${l.text}</small>`, num(l))).join('')}</table>${asked(f)}`}`;
}
// what to show: floors, ticks, what is not measured
function showBox(el, v, after = () => {}) {
  const sw = (c) => c === null ? '<span class="sw" style="visibility:hidden"></span>' : `<span class="sw${c === 'stripes' ? ' hz' : c === 'crosses' ? ' cr' : ''}" style="background-color:${c}"></span>`, tint = (c, k) => (v.data.tells && (k === 'out' || k === 'in') ? null : typeof c === 'string' ? c : c(v.pal)); // walls have the colours of the key then
  const has = new Set(v.floors.flatMap((f) => f.els.map((e) => e.kind))), layers = LAYERS.filter(([k]) => (k !== 'other' && k !== 'hole') || has.has(k)), order = v.floors.map((f, i) => [f, i]).reverse();
  el.innerHTML = `<fieldset class="fls"><legend>Floors</legend>${order.map(([f, i]) => `<label><input type="checkbox" data-f="${i}"> ${f.name}${f.notMeasured ? '<em>not measured</em>' : f.beside ? '<em>beside</em>' : ''}</label>`).join('')}<label class="sl">Lift apart <input type="range" data-gap min="2.8" max="14" step=".1" aria-label="Lift the floors apart"></label></fieldset>
  <fieldset><legend>Show</legend>${v.data.gaps ? '<p class="nogap"><b>No red:</b> we have not worked out what is missing</p>' : `<p class="red">${sw('#e0122f')}Red: we have nothing here</p>`}${layers.map(([k, t]) => `<label><input type="checkbox" data-l="${k}"> ${sw('')}${t}</label>`).join('')}<p class="two"><button data-all>All</button><button data-none>None</button></p></fieldset>
  <fieldset class="off"><legend>Not measured</legend>${v.data.notMeasured.map(([t]) => `<label><input type="checkbox" disabled> ${t}</label>`).join('')}</fieldset>
  <label class="sl">Fade our colours <input type="range" data-ours min=".12" max="1" step=".01" aria-label="Fade our colours to see the drawing"><span class="ends"><small>drawing</small><small>solid</small></span></label>`;
  const sync = () => {
    el.querySelectorAll('[data-l]').forEach((i) => { const k = i.dataset.l, c = tint(LAYERS.find((l) => l[0] === k)[2], k); i.checked = v.show[k]; i.nextElementSibling.outerHTML = sw(c); });
    el.querySelectorAll('[data-f]').forEach((i) => { i.checked = v.on[i.dataset.f]; }); $('[data-ours]', el).value = v.ours; $('[data-gap]', el).value = v.gap;
  };
  el.addEventListener('input', (e) => {
    const t = e.target, d = t.dataset;
    if (d.l) { v.show[d.l] = t.checked; v.paint(); } else if (d.f) { v.on[d.f] = t.checked; v.paint(); } else if ('gap' in d) v.setGap(+t.value); else if ('ours' in d) { v.ours = +t.value; v.paint(); }
    after(d);
  });
  el.addEventListener('click', (e) => { const d = e.target.dataset; if ('all' in d || 'none' in d) { for (const [k] of LAYERS) v.show[k] = 'all' in d && k !== 'ceil'; v.paint(); sync(); after(d); } });
  sync(); return sync;
}
Object.assign(window.VIEWER ||= {}, { $, card, floorCard, askCard, asked, about, btn, showBox, num, heights, noGaps });
})();
