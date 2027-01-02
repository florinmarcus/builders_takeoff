// The page: the tour, the numbers, the handle to drag. It waits for one call, house({...}), and nothing else brings a house in.
(() => {
'use strict';
const T = window.THREE, { House, read, plain, $, card, floorCard, askCard, asked, about, btn, showBox, num, heights, noGaps, PALETTES, KINDS, WALLS } = window.VIEWER;

// The file calls this, and nothing else brings a house in: house({...})
let here = false;
window.house = (file) => {
  if (here) return; here = true; // one house to a page, until the page listens for the next edition (#552)
  let data; try { data = read(file); } catch (x) { return nope(x); }
  try { start(data); } catch (x) { nope(x); }
};
addEventListener('load', () => setTimeout(() => { if (!here) nope(new Error('No house came with this page.')); }, 0));
function nope(x) { // never a half house: the page says what is wrong, in plain words
  console.warn(x); document.body.className = 'nope'; document.body.innerHTML = '<div role="alert"><h2>No house to show</h2><p></p></div>';
  document.querySelector('p').textContent = x.ours || 'Something in this file could not be drawn. Please tell whoever sent it to you.';
}

function start(data) {
  const list = (x) => x || [], C = $('#card'), small = matchMedia('(max-width:760px)'), all = Object.values(data.things), some = (f) => all.filter(f);
  document.body.classList.toggle('gapless', !!data.gaps);
  if (data.job) document.title = `${plain(data.job)}, BIM model viewer`;
  const when = data.edition && /^(\d+)-(\d+)-(\d+)T(\d+:\d+)/.exec(data.edition.at || ''), MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  $('#made').textContent = ['BIM model viewer', plain(data.job), data.edition && `Edition ${data.edition.number}${when ? `, ${+when[3]} ${MON[when[2] - 1]}, ${when[4]}` : ''}`].filter(Boolean).join('. ') + '.';
  let last = null; // the card that a question is opened from: a thing, or a floor
  const v = new House($('#v'), data, { palette: PALETTES[0], onPick(e, f) { last = e || f || null; v.pick(e ? e.id : null); open(e ? card(e) : f ? floorCard(f, v) : ''); } });
  v.setPad({ t: 60, b: (small.matches ? 110 : 66) + (data.gaps ? 36 : 0) });
  const open = (h, go) => { C.hidden = !h; C.innerHTML = h ? h + '<button class="x" aria-label="Close">×</button>' : ''; C.scrollTop = 0; if (h) { $('#pop').hidden = true; $('#more').setAttribute('aria-pressed', false); } if (!h || go || v.hitX > v.w - 330) v.setPad({ r: h && !small.matches ? 322 : 0 }); };
  const ticks = showBox($('#pop'), v, (d) => { keys(); if (d.f && v.mode === '3d') v.home(); fade(); });
  const sync = () => { ticks(); keys(); };
  const ALL = { floor: true, room: true, out: true, in: true, door: true, stairs: true, hole: true, nc: true, no: true, other: true, ceil: false }, steep = new T.Vector3(-.18, 1, .5).normalize();
  const only = (i) => v.floors.map((f, k) => k === i), fade = () => $('#draw').setAttribute('aria-pressed', v.ours < .5);
  const show = (e) => (e.poly || e.pin);
  const no = some((e) => e.held === 'thrown out'), nc = some((e) => e.held === 'not counted' && e.kind !== 'stairs' && show(e)), lost = some((e) => !show(e)), homeless = [...data.floors.flatMap((f) => f.lines.map((l) => [l, f.name])), ...data.rest.map((l) => [l, 'All floors together'])].filter(([l]) => l.no_place);
  const RANK = ['Biggest doubt', 'Second biggest doubt', 'Third biggest doubt'];
  const stops = [
    { t: 'Is this the house?', go() { v.on.fill(true); }, h: `<p class="big">We found these floors on the drawings. Is one missing?</p><ul>${[...v.floors].reverse().map((f) => `<li><b>${f.name}</b><span>${f.notMeasured ? 'not measured' : f.beside ? 'measured, stands beside' : 'measured'}</span></li>`).join('')}</ul>${data.gaps ? noGaps(v) : ''}<p>The gap between the floors is only for looking. It is no height.</p>` },
    ...v.floors.flatMap((f, i) => { if (f.notMeasured) return []; const count = (k, one, many) => { const a = [...f.els, ...f.lost].filter((e) => e.known === k && e.held === 'counted').length, b = f.lost.filter((e) => e.known === k && e.held === 'counted').length; return `${a} ${a === 1 ? one : many}${b ? `, ${b} of them with no place to show` : ''}`; }; return [
      { t: `${f.name}: the rooms`, floor: i, go() { v.on = only(i); }, show: { in: false, out: false, door: false, no: false }, h: `<p class="big">Is every room here, with the right name and about the right size?</p>${data.gaps ? noGaps(v) : ''}<ul>${data.gaps ? '' : '<li><b>Red</b><span>we have nothing there</span></li>'}<li><b>Black lines outside the colours</b><span>on the drawing, missed by us</span></li></ul><p>${count('room', 'room', 'rooms')}${f.main && f.main.n != null ? `; ${num(f.main)} of floor` : ''}.</p>${asked(f)}` },
      { t: `${f.name}: walls and doors`, floor: i, go() { v.on = only(i); }, show: { room: false, floor: false, nc: false, stairs: false, no: false }, h: `<p class="big">Can you walk into every room? Is there a wall between all of them? Does anything look odd?</p><p>You see it just as we read it. We tidied nothing.</p><p>The drawing lies under it.</p><p>${heights(f)}</p><p>Doors that we counted have this colour: <span class="sw" style="background:var(--door);vertical-align:-3px"></span></p>${f.doors.length ? `<ul>${f.doors.map((l) => `<li><b>${l.item}${l.text ? `, ${l.text}` : ''}</b><span>${num(l)}</span></li>`).join('')}</ul>` : '<p>No inside door is counted on this floor.</p>'}` }]; }),
    ...v.floors.flatMap((f, i) => { const its = nc.filter((e) => e.f === f); return its.length ? [{ t: `${f.name}: not counted`, floor: i, go() { v.on = only(i); }, lit: its.map((e) => e.id), // one stop a floor, each of them in it
      h: `<p class="big">We saw ${its.length === 1 ? 'one thing' : `${its.length} things`} here and did not count ${its.length === 1 ? 'it' : 'them'}. ${its.length === 1 ? 'It is' : 'They are'} in none of the numbers. Is that right?</p>${its.map((e) => btn(e, `${e.sizes.filter((s) => s.n != null).map((s) => `${s.what}: ${s.n.toFixed(2)} ${s.unit}. `).join('')}${e.why || 'No reason is given.'}`)).join('')}` }] : []; }),
    ...(no.length ? [{ t: 'Thrown out by our checks', go() { v.on.fill(true); }, lit: no.map((e) => e.id), h: `<p class="big">We read these on the drawings, then our own checks threw them out. Were we wrong?</p>${no.map((e) => btn(e, e.why || 'No reason is given.')).join('')}` }] : []),
    ...(lost.length || homeless.length ? [{ t: 'We can not show where', go() { v.on.fill(true); }, h: `<p class="big">These have no place in the house on this page. Please look for them on the drawings.</p>${lost.map((e) => btn(e, e.no_place || 'No reason is given.')).join('')}${homeless.length ? `<ul>${homeless.map(([l, f]) => `<li><span><b>${l.item}</b>${l.text ? `, ${l.text}` : ''}, ${f}<small>${l.no_place}</small></span><b>${num(l)}</b></li>`).join('')}</ul>` : ''}` }] : []),
    ...data.open.slice(0, 3).map((q, i) => { const on = all.filter((e) => e.mine.some((a) => a.q === q)), wide = list(q.whole).length, e = on.length === 1 && !wide && show(on[0]) ? on[0] : null; return { t: `${RANK[i]}${on.length === 1 && !wide ? `: ${on[0].name}` : ''}`, e, go() { v.on.fill(true); }, lit: e ? null : all.filter((x) => x.asks.includes(q) && show(x)).map((x) => x.id), h: `<p class="big">${q.text}</p>${e && e.main ? `<p>We counted <b>${num(e.main)}</b> of floor. ${e.f ? e.f.name : ''}.</p>` : about(q, v)}` }; }),
    ...(data.open.length > 3 ? [{ t: 'The other questions', go() { v.on.fill(true); }, h: `<p class="big">${data.open.length - 3} more, the dearest first.</p>${data.open.slice(3).map((q) => { return `<div class="ask"><p>${q.text}</p>${about(q, v)}</div>`; }).join('')}` }] : []),
    { t: 'What is not in here', go() { v.on.fill(true); }, h: `<p class="big">You still have to measure these yourself.</p><ul>${v.floors.filter((f) => f.notMeasured).map((f) => `<li><b>${f.name}</b><span>${f.notMeasured}</span></li>`).join('')}${data.notMeasured.map(([a, b]) => `<li><b>${a}</b><span>${b}</span></li>`).join('')}</ul>` },
  ];
let at = 0;
const g = $('#grip'), LAY = ['Lay the drawing over it', 'Take the drawing away'];
function wipe(x) { // the drawing on the left of the handle, what we read on the right; null: no handle
  const on = x != null; g.hidden = !on; $('#draw').disabled = on; if (on) x = Math.max(.001, Math.min(.999, x)); v.wipe = on ? x : null; const px = on ? x * v.w : 0;
  if (on) { g.style.left = Math.max(22, Math.min(v.w - 22, px)) + 'px'; g.setAttribute('aria-valuenow', Math.round(x * 100)); }
  $('#sa').style.cssText = `right:${v.w - px + 30}px;visibility:${on && px > 150 ? 'visible' : 'hidden'}`; $('#sb').style.cssText = `left:${px + 30}px;visibility:${on && v.w - px > 160 ? 'visible' : 'hidden'}`; v.draw();
}
g.onpointerdown = (e) => g.setPointerCapture(e.pointerId); g.onpointermove = (e) => { if (g.hasPointerCapture(e.pointerId)) wipe((e.clientX - $('#v').getBoundingClientRect().left) / v.w); };
g.onkeydown = (e) => { const d = { ArrowLeft: -.04, ArrowRight: .04 }[e.key]; if (d) wipe(v.wipe + d); };
new ResizeObserver(() => { if (v.wipe != null) wipe(v.wipe); }).observe($('#v'));
const goto = (id) => { const e = last = data.things[id]; v.light(null); open(card(e), true); if (show(e)) { v.on.fill(true); v.pick(id, true); } else v.pick(null); sync(); };
function lay() { // from above, as a drawing is read; away again: back to the view of the stop
  const on = v.wipe == null; if (!on) return go(at);
  v.ours = 1; fade(); v.pick(null); open(''); v.setMode('top', stops[at].floor, 0); mode(); sync(); wipe(.5); $('#lay').textContent = LAY[1]; $('#lay').setAttribute('aria-pressed', true);
}
function go(i) {
  wipe(null); at = i; const s = stops[i]; v.light(null); v.picked = null; open(''); v.ours = 1; fade(); Object.assign(v.show, ALL, s.show || {}); v.on.fill(true); const was = v.mode; v.mode = '3d'; v.pc.enabled = true; v.oc.enabled = false; v.place();
  if (s.e) v.pick(s.e.id, true); else { s.go(); v.light(s.lit); v.home(650, i && i < stops.length - 1 ? steep : undefined); }
  sync(); mode(); $('#tour').innerHTML = `<p class="stop">Stop ${i + 1} of ${stops.length}</p><h2>${s.t}</h2>${s.floor == null ? '' : `<button id="lay" aria-pressed="false">${LAY[0]}</button>`}${s.h}`; $('#tour').scrollTop = 0;
  $('#back').disabled = !i; $('#next').textContent = i === stops.length - 1 ? 'Start again' : 'Next'; $('#track').innerHTML = stops.map((q, k) => `<button data-k="${k}" class="${k === i ? 'on' : ''}" title="${q.t}" aria-label="Stop ${k + 1}: ${q.t}"></button>`).join('');
}
const mode = () => document.querySelectorAll('[data-m]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.m === v.mode));
$('#next').onclick = () => go((at + 1) % stops.length); $('#back').onclick = () => go(at - 1); $('#tour').onclick = (e) => { if (e.target.id === 'lay') return lay(); const b = e.target.closest('[data-go],[data-q]'); if (b) 'go' in b.dataset ? goto(b.dataset.go) : open(askCard(data.questions.find((q) => q.id === b.dataset.q), v), true); }; $('#track').onclick = (e) => { if (e.target.dataset.k) go(+e.target.dataset.k); };
$('#mode').onclick = (e) => { const m = e.target.dataset.m; if (!m) return; const p = v.byId[v.picked]; let i = v.on.findIndex(Boolean); v.setMode(m, p ? p.f.i : Math.max(0, i), 0); mode(); };
$('#draw').onclick = () => { v.ours = v.ours < .5 ? 1 : .18; fade(); v.paint(); sync(); };
$('#more').onclick = () => { const p = $('#pop'); p.hidden = !p.hidden; $('#more').setAttribute('aria-pressed', !p.hidden); open2(p.hidden); }; const open2 = (h) => { if (!h) C.hidden = true; };
C.onclick = (e) => { const b = e.target.closest('[data-q],[data-go],[data-floor]'), to = b && b.dataset; if (to) return 'go' in to ? goto(to.go) : 'q' in to ? open(askCard(data.questions.find((q) => q.id === to.q), v, last), true) : open(floorCard(last = data.floors.find((f) => f.id === to.floor), v), true); if (e.target.closest('.x')) { v.pick(null); open(''); } if ('see' in e.target.dataset) $('#draw').click(); };
const byLine = {};
function lines(q = '') {
  q = q.trim().toLowerCase(); const hit = (...w) => !q || plain(w.join(' ')).toLowerCase().includes(q); let n = 0;
  const one = (l) => { const k = `l${n++}`; byLine[k] = l; return `<button class="l" data-l="${k}"><span>${l.item}${l.text ? `, ${l.text}` : ''}<small>${l.how || ''}</small></span><b>${num(l)}</b></button>`; };
  const thing = (e) => `<button class="l" data-e="${e.id}"><span>${e.name}${e.held === 'counted' ? '' : `<small>${e.held}</small>`}${e.main || !e.own.length ? '' : `<small>${e.own[0].item}</small>`}${show(e) ? '' : '<small>no place to show</small>'}</span><b>${e.main ? num(e.main) : e.own.length ? num(e.own[0]) : 'no number'}</b></button>`;
  $('#lines').innerHTML = [...v.floors, { name: 'All floors together', lines: data.rest, els: [], lost: some((e) => !e.f) }].map((f) => {
    const L = f.lines.filter((l) => hit(f.name, l.item, l.text)).map(one).join(''), R = [...f.els, ...f.lost].filter((e) => (e.known === 'room' || e.kind === 'nc' || e.own.length || !show(e)) && hit(e.name, ...e.own.map((l) => l.item))).map(thing).join('');
    return L || R ? `<h3>${f.name}</h3>${q ? R + L : L + (R ? `<h3>${f.name}, room by room</h3>${R}` : '')}` : '';
  }).join('') || '<p>Nothing with that name. It may be a room that we missed.</p>';
}
$('#find').oninput = (e) => lines(e.target.value);
$('#lines').onclick = (e) => {
  const b = e.target.closest('.l'); if (!b) return; document.querySelectorAll('.l.on').forEach((x) => x.classList.remove('on')); b.classList.add('on'); Object.assign(v.show, ALL);
  if (b.dataset.e) { goto(b.dataset.e); mode(); return; }
  const l = byLine[b.dataset.l], i = v.floors.findIndex((f) => f.id === l.floor); v.picked = null; i < 0 ? v.on.fill(true) : v.on = only(i);
  open(l.els.length ? '' : `<h2>${l.item}</h2><p class="why"><b>No place to show.</b> ${l.no_place || l.how || ''}</p>`); if (v.mode === 'top' && i >= 0) { v.top = i; } v.light(l.els); v.home(650, steep); sync(); mode();
};
$('#tab').onclick = (e) => { const b = e.target.dataset.b; if (b) tab(b); };
function tab(b) { document.querySelectorAll('[data-b]').forEach((x) => x.setAttribute('aria-pressed', x.dataset.b === b)); $('#tour').hidden = $('#nav').hidden = $('#track').hidden = b !== 'tour'; $('#nums').hidden = b !== 'nums'; if (b === 'tour') go(at); else { wipe(null); Object.assign(v.show, ALL); v.ours = 1; fade(); v.on.fill(true); v.pick(null); v.home(); sync(); } }
function keys() { // only what is on the picture
  const P = v.pal, one = (c, t) => `<span><span class="sw" style="background:${c}"></span>${t}</span>`, its = [];
  if (v.show.room) its.push(...[...KINDS, ...(all.some((e) => e.kind === 'room' && !KINDS.some(([k]) => k === e.use)) ? [['plain', 'Kind not known']] : [])].map(([k, t]) => one(P[k], t)));
  const grey = ['not clear', 'not known'].filter((s) => data.states.has(s)).join(' or '); // one look, one entry
  if (data.tells && (v.show.in || v.show.out)) its.push(...['new', 'stands already', 'screen'].filter((s) => data.states.has(s)).map((s) => one(WALLS[s], `Wall: ${s}`)), ...(grey ? [one(WALLS['not known'], `Wall: ${grey}`)] : []));
  if (v.show.room && v.floors.some((f, i) => v.on[i] && (f.marked || f.els.some((e) => e.kind === 'room' && v.marked(e))))) its.push('<span><i>?</i>In doubt</span>');
  $('#kinds').innerHTML = its.join(''); $('#kinds').hidden = !its.length;
}
const paints = (n) => {
  const P = PALETTES[n]; v.setPalette(P); document.body.style.setProperty('--door', P.door); sync();
  $('#pals').innerHTML = PALETTES.map((p, i) => `<button data-p="${i}" aria-pressed="${i === n}"><i>${['living', 'kitchen', 'sleeping', 'wet'].map((k) => `<b style="background:${p[k]}"></b>`).join('')}</i>${p.name}</button>`).join('');
  keys();
};
$('#pals').onclick = (e) => { const b = e.target.closest('[data-p]'); if (b) paints(+b.dataset.p); };
lines(); tab('tour'); paints(0);
}
})();
