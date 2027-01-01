// The parts all three pages share: the card of one thing, and the box that says what to show.
import { LAYERS } from './house.js';
const key = { out: 'out', in: 'in', door: 'door', stairs: 'stairs' };
export const $ = (s, r = document) => r.querySelector(s);
const SURE = { ok: ['ok', 'No doubt found'], doubt: ['q', 'In doubt'], answer: ['ok', 'By your answer'], eye: ['q', 'Read by eye'] };
const m = (v, d = 1) => v.toFixed(d);
const row = (a, b) => `<tr><td>${a}<td>${b}`;

function front(e) { // one wall, seen from the front
  const W = 300, k = (W - 20) / Math.max(e.len, 2.5), h = e.h || 1, H = (e.h ? h : 2.2) * k, x = (v) => 10 + v * k, y0 = H + 16;
  const H2 = Math.min(H, 190), ky = H2 / (e.h ? h : 2.2), Y = (v) => H2 + 16 - v * ky;
  const doors = (e.doors || []).map(([a, b]) => `<rect x="${x(a)}" y="${Y(e.h ? Math.min(2, h) : 1)}" width="${(b - a) * k}" height="${(e.h ? Math.min(2, h) : 1) * ky}" style="fill:var(--door,#8a5a2b)"/><text x="${x((a + b) / 2)}" y="${Y(.35)}" fill="#fff" text-anchor="middle">${m(b - a, 2)}</text>`).join('');
  return `<figure><svg viewBox="0 0 ${W} ${H2 + 42}" role="img" aria-label="This wall from the front">${e.h
    ? `<rect x="10" y="${Y(h)}" width="${e.len * k}" height="${h * ky}" fill="#aab2b6" stroke="#20262a"/>`
    : `<rect x="10" y="${Y(1)}" width="${e.len * k}" height="${ky}" fill="#d4d8d8"/><path d="M10 ${Y(1)}V${Y(0)}H${x(e.len)}V${Y(1)}" fill="none" stroke="#20262a"/><path d="M10 ${Y(1)}V${Y(2.1)}H${x(e.len)}V${Y(1)}" fill="none" stroke="#20262a" stroke-dasharray="5 5"/><text x="${e.len * k > 120 ? x(e.len / 2) : x(e.len) + 8}" y="${Y(1.5)}" text-anchor="${e.len * k > 120 ? 'middle' : 'start'}">height not known</text>`}
    ${doors}<path d="M10 ${H2 + 24}H${x(e.len)}M10 ${H2 + 20}v8M${x(e.len)} ${H2 + 20}v8" stroke="#20262a"/><text x="${x(e.len / 2)}" y="${H2 + 39}" text-anchor="middle">${m(e.len, 2)} m</text></svg><figcaption>${e.line && e.line.length > 2 ? 'This wall from the front, rolled out flat' : 'This wall from the front'}${e.doors && e.doors.length ? '. Coloured: doors; how high they are is not known' : e.kind === 'out' ? '. Windows and outside doors are not measured' : ''}</figcaption></figure>`;
}
function stair(e) { // the staircase from above: the place is all we hold
  const k = 34, w = e.width * k, r = e.run * k;
  return `<figure><svg viewBox="0 0 300 ${w + 44}" role="img" aria-label="The staircase from above"><rect x="60" y="8" width="${r}" height="${w}" fill="#b5a9da" stroke="#20262a"/><text x="${60 + r / 2}" y="${w + 30}" text-anchor="middle">${m(e.run, 2)} m</text><text x="54" y="${w / 2 + 13}" text-anchor="end">${m(e.width, 2)} m</text></svg><figcaption>The staircase from above. We hold only its place</figcaption></figure>`;
}
export function card(e) {
  const fl = `<p class="where">${e.f.name}</p>`, st = e.sure ? `<p class="sure ${SURE[e.sure][0]}"><b>${SURE[e.sure][1]}.</b> ${e.ask || (e.sure === 'eye' ? 'Too small or too crowded to measure by its lines alone.' : '')}</p>` : '';
  if (e.kind === 'room') return `${fl}<h2>${e.name}</h2><p class="num">${m(e.area)} <small>m² floor</small></p><table>${row('Ceiling', m(e.ceil) + ' m²')}${row('Skirting', m(e.skirt) + ' m')}${row('Ceiling height', e.h ? m(e.h, 2) + ' m, you typed it' : 'not known')}</table>${st}`;
  if (e.kind === 'nc') return `${fl}<h2>${e.name}</h2><p class="why"><b>Not counted.</b> ${e.why}</p><table>${row('Size', e.area ? m(e.area) + ' m²' : 'not known')}${row('In the numbers', 'no')}</table>`;
  if (e.kind === 'no') return `${fl}<h2>${e.name}</h2><p class="why"><b>Thrown out by our checks.</b> ${e.why}</p><table>${row('In the numbers', 'no')}</table><p>Were we wrong? Look at the drawing under it.</p><button class="see" data-see>Show the drawing under it</button>`;
  if (e.kind === 'gap') return `${fl}<h2>Nothing here</h2><p class="gone">We have no room, no wall and no stairs at this spot. It is in none of the numbers.</p><p>Look at the drawing under it: what should be here?</p><button class="see" data-see>Show the drawing under it</button>`;
  if (e.kind === 'stairs') return `${fl}<h2>Stairs</h2>${stair(e)}<table>${row('In the floor area', 'no')}${row('Steps', 'not measured')}${row('Height', 'not known')}</table><p>${e.why}</p>`;
  if (e.kind === 'door') return `${fl}<h2>${e.name}</h2><p class="num">${m(e.w, 2)} <small>m wide</small></p><table>${row('Height', 'not known')}</table>${st}`;
  return `${fl}<h2>${e.name}</h2>${front(e)}<table>${row('Length', m(e.len, 2) + ' m')}${row('Thickness', m(e.t, 2) + ' m')}${row('Height', e.h ? m(e.h, 2) + ' m, you typed it' : 'not known, so drawn 1 m high')}${e.area ? row('One face', m(e.area) + ' m²') : ''}</table>${st}`;
}
export function floorCard(f) {
  return `<h2>${f.name}</h2>${f.notMeasured ? `<p class="why"><b>Not measured.</b> ${f.notMeasured} You see the drawing alone.</p>` : ''}${f.beside ? `<p>Stands beside the house. ${f.beside}</p>` : ''}${f.notMeasured ? '' : `<p>${f.h ? `Inside walls are ${m(f.h, 2)} m high, as you typed. Outside walls: height not known, drawn 1 m high.` : 'No height is known on this floor. All its walls are drawn 1 m high.'}</p><table>${f.lines.map((l) => row(l.text, l.n == null ? 'not known' : (l.unit === 'doors' ? l.n : m(l.n) + ' ' + l.unit))).join('')}</table>`}`;
}
// what to show: floors, ticks, what is not measured. Lives in the page that mounts it
export function showBox(el, v, { floors = true, after = () => {} } = {}) {
  const sw = (c) => `<span class="sw${c === 'stripes' ? ' hz' : c === 'crosses' ? ' cr' : ''}" style="background-color:${c}"></span>`, tint = (k, c) => (!v.pal || c.length < 8 && !c.startsWith("#") ? c : key[k] ? v.pal[key[k]] : k === "floor" ? v.pal.floors[0] : k === "room" ? v.pal.living : c);
  const order = v.floors.map((f, i) => [f, i]).sort((a, b) => b[0].order - a[0].order);
  el.innerHTML = `${floors ? `<fieldset class="fls"><legend>Floors</legend>${order.map(([f, i]) => `<label><input type="checkbox" data-f="${i}"> ${f.name}${f.notMeasured ? '<em>not measured</em>' : f.beside ? '<em>beside</em>' : ''}</label>`).join('')}<label class="sl">Lift apart <input type="range" data-gap min="2.8" max="14" step=".1" value="${v.gap}" aria-label="Lift the floors apart"></label></fieldset>` : ''}
  <fieldset><legend>Show</legend><p class="red">${sw('#e0122f')}Red: we have nothing here</p>${LAYERS.map(([k, t, c]) => `<label><input type="checkbox" data-l="${k}"> ${sw(tint(k, c))}${t}</label>`).join('')}<p class="two"><button data-all>All</button><button data-none>None</button></p></fieldset>
  <fieldset class="off"><legend>Not measured</legend>${v.data.notMeasured.map(([t]) => `<label><input type="checkbox" disabled> ${t}</label>`).join('')}</fieldset>
  <label class="sl">Fade our colours <input type="range" data-ours min=".12" max="1" step=".01" aria-label="Fade our colours to see the drawing"><span class="ends"><small>drawing</small><small>solid</small></span></label>
`;
  const sync = () => { if (v.pal) el.querySelectorAll('[data-l]').forEach((i) => { const k = i.dataset.l, c = LAYERS.find((l) => l[0] === k)[2]; if (c.startsWith('#')) i.nextElementSibling.style.backgroundColor = tint(k, c); }); el.querySelectorAll('[data-l]').forEach((i) => { i.checked = v.show[i.dataset.l]; }); el.querySelectorAll('[data-f]').forEach((i) => { i.checked = v.on[i.dataset.f]; }); $('[data-ours]', el).value = v.ours; const g = $('[data-gap]', el); if (g) g.value = v.gap; };
  el.addEventListener('input', (e) => {
    const t = e.target, d = t.dataset;
    if (d.l) { v.show[d.l] = t.checked; v.paint(); } else if (d.f) { v.on[d.f] = t.checked; v.paint(); } else if ('gap' in d) v.setGap(+t.value); else if ('ours' in d) { v.ours = +t.value; v.paint(); }
    after(d);
  });
  el.addEventListener('click', (e) => { const d = e.target.dataset; if ('all' in d || 'none' in d) { for (const [k] of LAYERS) v.show[k] = 'all' in d && k !== 'ceil'; v.paint(); sync(); after(d); } });
  sync(); return sync;
}
export const inOrder = (v) => v.floors.flatMap((f) => f.els);
export const doubts = (v) => inOrder(v).filter((e) => e.rank).sort((a, b) => a.rank - b.rank);
