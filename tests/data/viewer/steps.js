// What the test does on the page, as a person would: every row of the numbers, every stop of the tour. What it read stands in #said, for the test to hold against the file.
(() => {
'use strict';
const said = { errors: [], stopped: [], pictures: [] }, $ = (s) => document.querySelector(s), flat = (x) => x.innerText.replace(/\s+/g, ' ').trim();
addEventListener('error', (e) => said.errors.push(e.message)); addEventListener('unhandledrejection', (e) => said.errors.push(String(e.reason)));
addEventListener('securitypolicyviolation', (e) => said.stopped.push(e.blockedURI));
const src = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src'); // each picture that the page sets out to show
Object.defineProperty(HTMLImageElement.prototype, 'src', { ...src, set(v) { said.pictures.push(String(v)); src.set.call(this, v); } });
// the browser runs by a clock of its own here, and under it no frame comes: a frame is a timer, so the picture is the same each time
window.requestAnimationFrame = (f) => setTimeout(() => f(performance.now()), 1);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
addEventListener('load', async () => {
  await wait(50);
  try {
    said.title = document.title; said.body = flat(document.body);
    if ($('#lines')) {
      $('[data-b=nums]').click();
      said.rows = [...document.querySelectorAll('#lines .l')].map((r) => [r.dataset.e || '', flat(r)]);
      said.cards = {}; for (const r of document.querySelectorAll('#lines .l')) { r.click(); if (r.dataset.e) said.cards[r.dataset.e] = $('#card').hidden ? '' : flat($('#card')); }
      said.wide = {}; said.asks = {}; said.rest = {}; for (const id of Object.keys(said.cards)) { // from a card on to its floor, and from there to each question
        const back = () => [...document.querySelectorAll('#lines .l')].find((r) => r.dataset.e === id).click(); back(); const f = $('#card [data-floor]'), d = $('#card details'); if (d) { d.open = true; said.rest[id] = flat(d); } if (!f || said.wide[f.dataset.floor]) continue;
        const k = f.dataset.floor; f.click(); said.wide[k] = flat($('#card'));
        for (const q of [...document.querySelectorAll('#card [data-q]')].map((b) => b.dataset.q)) { back(); $('#card [data-floor]').click(); $(`#card [data-q="${q}"]`).click(); said.asks[q] = flat($('#card')); } }
      said.found = {}; for (const q of ["children's", ' KITCHEN & d', '38', '39']) { const f = $('#find'); f.value = q; f.dispatchEvent(new Event('input')); said.found[q] = [...document.querySelectorAll('#lines [data-e]')].map((r) => r.dataset.e); }
      $('#find').value = ''; $('#find').dispatchEvent(new Event('input'));
      $('[data-b=tour]').click();
      said.tour = []; said.kindsAt = []; for (let i = 0; i < document.querySelectorAll('#track button').length; i++) { $(`[data-k="${i}"]`).click(); said.tour.push(flat($('#tour'))); said.kindsAt.push($('#kinds').hidden ? '' : flat($('#kinds'))); }
      said.drawn = []; $('[data-m=top]').click(); // from above, what colours the picture has, for each floor that has its walls-and-rooms stop
      const colours = () => { const c = $('#v canvas'), k = document.createElement('canvas'); k.width = c.width; k.height = c.height; const x = k.getContext('2d'); x.drawImage(c, 0, 0); const d = x.getImageData(0, 0, k.width, k.height).data, n = {};
        for (let i = 0; i < d.length; i += 4) { const q = [0, 1, 2].map((j) => Math.round(d[i + j] / 8) * 8).join(); n[q] = (n[q] || 0) + 1; } return { colours: n, of: d.length / 4 }; };
      const settled = async () => { let was = ''; for (let n = 0; n < 60; n++) { await wait(60); const now = colours(), key = JSON.stringify(now.colours); if (key === was && n > 3) return now; was = key; } throw new Error('the picture does not come to rest'); };
      for (let i = 0; i < said.tour.length; i++) if (/: the rooms/.test(said.tour[i])) { $(`[data-k="${i}"]`).click(); const all = await settled(); $('#draw').click(); said.drawn.push({ all, bare: await settled() }); $('#draw').click(); }
      said.tags = [...document.querySelectorAll('.tags>div')].map((d) => d.textContent);
      { $('[data-m=top]').click(); $('[data-k="1"]').click(); const c = await settled(); said.blue = Object.entries(c.colours).filter(([q]) => { const [r, g, b] = q.split(',').map(Number); return b > 180 && r < 90 && g < 170; }).reduce((n, [, k]) => n + k, 0) / c.of; }
      said.walled = []; for (let i = 0; i < said.tour.length; i++) if (/: walls and doors/.test(said.tour[i])) { $(`[data-k="${i}"]`).click(); said.walled.push(await settled()); }
    }
    if (window.FILE && $('#lines')) { const d = VIEWER.read(window.FILE), box = document.createElement('div'); document.body.append(box); said.walls = {}; // the card of each wall, which no list leads to
      for (const e of Object.values(d.things)) if (e.parts.length) { box.innerHTML = VIEWER.card(e); said.walls[e.id] = flat(box); } box.remove(); }
    said.kinds = $('#kinds') ? flat($('#kinds')) : '';
    said.layers = [...document.querySelectorAll('[data-l]')].map((i) => flat(i.parentElement));
    said.asked = performance.getEntriesByType('resource').map((e) => e.name).filter((n) => !/^(file|data):/.test(n)); said.before = said.stopped.length; said.shown = [...said.pictures];
    said.key = Object.keys(VIEWER.safe({ '<u>"': 1 }))[0];
    new Image().src = 'http://example.invalid/asked.png'; await wait(50);      // the page's own line must stop this one
    said.ran = !!window.ran; said.tagsMade = ['img', 'iframe', 'object', 'u'].filter((t) => document.querySelector(t)); said.scripts = [...document.scripts].map((s) => s.getAttribute('src'));
  } catch (x) { said.errors.push(String(x.stack)); }
  const p = document.createElement('pre'); p.id = 'said'; p.textContent = JSON.stringify(said); document.body.append(p);
});
})();
