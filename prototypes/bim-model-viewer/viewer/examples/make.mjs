// Makes the made-up houses in the contract's form (ticket #549). Nothing in them is real.
// Run: node viewer/examples/make.mjs
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib';
const here = import.meta.dirname, load = (f) => JSON.parse(fs.readFileSync(path.join(here, '../../data', f), 'utf8'));
const r3 = (x) => Math.round(x * 1000) / 1000, save = (name, d) => fs.writeFileSync(path.join(here, name), JSON.stringify(d).replace(/\{"id"/g, '\n{"id"') + '\n');
const SCALED = 'scaled off the drawing', FLOOR = { m: 0, from: 'the floor' };
const head = (run, number) => ({ contract: '1.0', made_by: '0000000', job: 'A made-up house', run, edition: { number, at: '2027-01-01T14:05' } });
const thing = (o) => ({ id: o.id, floor: o.floor, kind: o.kind, name: null, use: null, held: 'counted', sure: 'no doubt found', outline: null, at: null, no_place: null, foot: FLOOR, top: null, sizes: [], first_seen: null, why: null, questions: [], ...o });

// 1. The house of the prototype "Take me round", y turned round: up the sheet. house.json is read wrong on purpose, in five
// places; whole.json is the same house read right, and is the one for the product's tests
for (const [from, to] of [['house-3.json', 'house.json'], ['house-0.json', 'whole.json']]) {
  const old = load(from), plans = load('plans.json'), TOP = 12, pt = ([x, y]) => [r3(x), r3(TOP - y)], ring = (p) => p.map(pt);
  const KIND = { room: 'room', out: 'outside wall', in: 'inside wall', door: 'inside door', stairs: 'stairs', nc: 'space' }, SURE = { ok: 'no doubt found', doubt: 'in doubt', answer: 'by your answer', eye: 'read by eye' };
  const all = old.floors.flatMap((f) => f.els), texts = [...new Set([...all.filter((e) => e.rank).sort((a, b) => a.rank - b.rank), ...all].map((e) => e.ask).filter(Boolean))];
  const questions = texts.map((text, i) => ({ id: `q${i + 1}`, text, answer: null })), q = (e) => (e.ask ? [`q${texts.indexOf(e.ask) + 1}`] : []);
  const d = { ...head('made-up-1', 3), floors: [], things: [], questions, gaps: [], why_no_gaps: null, lines: [], changed: [], not_measured: old.notMeasured.map(([what, why]) => ({ what, why })) };
  let n = 0; const line = (o) => d.lines.push({ id: `l${++n}`, no_place: null, ...o });
  old.floors.forEach((f, i) => {
    const order = f.order + 1; // from the lowest floor up, as the contract counts: the cellar is 0
    const id = `f${order}`, [a, b, c, e] = f.box;
    d.floors.push({ id, name: f.name, order, measured: !f.notMeasured, why_not: f.notMeasured || null, drawing: { picture: 'data:image/svg+xml;base64,' + Buffer.from(plans[i]).toString('base64'), box: [a, r3(TOP - e), c, r3(TOP - b)] }, over: f.order === 1 ? [0, 0] : null, why_beside: f.beside || (f.order === 0 ? 'The cellar below it was not measured.' : null) });
    let wall = null, k = 0;
    for (const e2 of f.els) {
      const base = { id: e2.id, floor: id, sure: SURE[e2.sure] || null, questions: q(e2) };
      if (e2.kind === 'gap') { d.gaps.push({ floor: id, outline: e2.poly.map(ring) }); continue; }
      if (e2.kind === 'room') d.things.push(thing({ ...base, kind: 'room', name: e2.name, use: e2.type === 'circ' ? 'hall' : e2.type, main_line: null, outline: [ring(e2.poly)], top: e2.h ? { m: e2.h, from: 'you typed it' } : null }));
      else if (e2.kind === 'in' || e2.kind === 'out') {
        const mid = e2.kind === 'out' ? e2.line : [0, 1].map((j) => [(e2.foot[j][0] + e2.foot[3 - j][0]) / 2, (e2.foot[j][1] + e2.foot[3 - j][1]) / 2]);
        wall = e2; k = 0; d.things.push(thing({ ...base, kind: KIND[e2.kind], outline: [ring(e2.foot)], middle: mid.map(pt), top: e2.h ? { m: e2.h, from: 'you typed it' } : null, sizes: [{ what: 'length along the middle', number: e2.len, unit: 'm', from: SCALED }, { what: 'thickness', number: e2.t, unit: 'm', from: SCALED }] }));
      } else if (e2.kind === 'door') {
        const along = wall && wall.doors && wall.doors[k++]; let o = e2.poly, w = null; // a door that stands askew is in no wall, and stays as it was read
        if (along) { w = wall.id; const [p] = [[(wall.foot[0][0] + wall.foot[3][0]) / 2, (wall.foot[0][1] + wall.foot[3][1]) / 2]], v = Math.abs(wall.foot[1][1] - wall.foot[0][1]) > Math.abs(wall.foot[1][0] - wall.foot[0][0]), t = wall.t / 2; o = v ? [[p[0] - t, p[1] + along[0]], [p[0] + t, p[1] + along[0]], [p[0] + t, p[1] + along[1]], [p[0] - t, p[1] + along[1]]] : [[p[0] + along[0], p[1] - t], [p[0] + along[1], p[1] - t], [p[0] + along[1], p[1] + t], [p[0] + along[0], p[1] + t]]; }
        d.things.push(thing({ ...base, kind: 'inside door', outline: [ring(o)], in_wall: w, along: along || null, sizes: [{ what: 'width', number: e2.w, unit: 'm', from: SCALED }] }));
      } else if (e2.kind === 'stairs') d.things.push(thing({ ...base, kind: 'stairs', held: 'not counted', sure: null, outline: [ring(e2.poly)], why: e2.why, sizes: [{ what: 'width', number: e2.width, unit: 'm', from: SCALED }, { what: 'length', number: e2.run, unit: 'm', from: SCALED }] }));
      else if (e2.kind === 'nc') d.things.push(thing({ ...base, kind: 'space', name: e2.name === 'Space with no name' ? null : e2.name, held: 'not counted', sure: null, outline: e2.poly ? [ring(e2.poly)] : null, at: e2.pin ? pt(e2.pin) : null, why: e2.why, sizes: [{ what: 'area, not in the draft', number: e2.area ?? null, unit: 'm2', from: e2.area ? SCALED : 'It has no walls round it.' }] }));
      else d.things.push(thing({ ...base, kind: e2.name === 'Wall' ? 'inside wall' : e2.name === 'Door' ? 'inside door' : 'room', name: e2.flat ? 'Store' : null, held: 'thrown out', sure: null, outline: [ring(e2.poly)], why: e2.why }));
    }
    if (f.notMeasured) d.not_measured.unshift({ what: f.lines[0].text, why: f.notMeasured });
    else for (const l of f.lines) if (l.n == null) d.not_measured.push({ what: `${l.text}, ${f.name}`, why: 'The height is not known.' }); else line({ floor: id, item: l.text, text: 'the whole floor', of: null, number: l.text === 'Inside walls, area of one face' ? Math.round(f.lines.find((x) => x.text === 'Inside walls, length').n * f.h * 10) / 10 : l.n, unit: l.unit === 'm²' ? 'm2' : l.unit, how: l.how, sure: 'in doubt', things: l.els });
    for (const r of f.els.filter((x) => x.kind === 'room')) for (const [item, v, unit, how] of [['Floor area', r.area, 'm2', 'inside the walls'], ['Ceiling area', r.ceil, 'm2', 'taken the same as the floor'], ['Skirting', r.skirt, 'm', 'round the room, less the doors']]) line({ floor: id, item, text: r.name, of: r.id, number: v, unit, how, sure: SURE[r.sure], things: [r.id] });
  });
  for (const f of d.floors) f.main_line = (d.lines.find((l) => l.floor === f.id && l.of === null && l.item === 'Floor area') || { id: null }).id;
  for (const t of d.things) if (t.kind === 'room') t.main_line = (d.lines.find((l) => l.of === t.id && l.item === 'Floor area') || { id: null }).id;
  save(to, d);
}

// 2. The hard cases, small. A drawing as a PNG, as a run would give it. It says 1.1, as a later version may: a use
// that is on no list of 1.0 ("studio"), a kind ("ramp") and a thing on no floor; the page must go on all the same
{
  const png = (w, h, bars) => { // white, with black bars [x0, y0, x1, y1]
    const px = Buffer.alloc((w + 1) * h, 255), T = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
    for (let y = 0; y < h; y++) px[y * (w + 1)] = 0; for (const [a, b, c, e] of bars) for (let y = b; y < e; y++) for (let x = a; x < c; x++) px[y * (w + 1) + 1 + x] = 20;
    const part = (t, body) => { const z = Buffer.concat([Buffer.from(t), body]); let c = 0xffffffff; for (const x of z) c = T[(c ^ x) & 255] ^ (c >>> 8); const o = Buffer.alloc(body.length + 12); o.writeUInt32BE(body.length); z.copy(o, 4); o.writeUInt32BE((c ^ 0xffffffff) >>> 0, body.length + 8); return o; };
    const H = Buffer.alloc(13); H.writeUInt32BE(w); H.writeUInt32BE(h, 4); H[8] = 8; return 'data:image/png;base64,' + Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), part('IHDR', H), part('IDAT', zlib.deflateSync(px, { level: 9 })), part('IEND', Buffer.alloc(0))]).toString('base64');
  };
  const box = (a, b, c, e) => [[[a, b], [c, b], [c, e], [a, e]]], S = 100, B = [-1, -1, 10, 8], bar = (a, b, c, e) => [(a - B[0]) * S, (B[3] - e) * S, (c - B[0]) * S, (B[3] - b) * S].map(Math.round);
  const W = [[0, 0, 9, .3], [0, 5.7, 9, 6], [0, 0, .3, 6], [8.7, 0, 9, 6], [4, .3, 4.1, 5.7], [4.1, 3, 8.7, 3.1], [6.4, 3.1, 6.5, 5.7]], plan = png(1100, 900, [...W, [9, 3.5, 9.8, 3.7], [9.6, 3.5, 9.8, 5.5], [9, 5.3, 9.8, 5.5]].map((w) => bar(...w)));
  const typed = { m: 2.4, from: 'you typed it' }, sz = (len, t) => [{ what: 'length along the middle', number: len, unit: 'm', from: SCALED }, { what: 'thickness', number: t, unit: 'm', from: SCALED }];
  const wall = (id, i, kind, mid, o = {}) => thing({ id, floor: 'f0', kind, outline: box(...W[i]), middle: mid, in_wall: undefined, sizes: sz(r3(Math.hypot(mid[1][0] - mid[0][0], mid[1][1] - mid[0][1])), kind === 'outside wall' ? .3 : .1), ...o });
  const d = {
    ...head('made-up-2', 1), contract: '1.1',
    floors: [
      { id: 'f0', name: 'Ground', order: 0, measured: true, why_not: null, drawing: { picture: plan, box: B }, over: null, why_beside: null },
      { id: 'f1', name: 'First', order: 1, measured: true, why_not: null, drawing: { picture: png(700, 500, [[50, 50, 650, 80], [50, 420, 650, 450], [50, 50, 80, 450], [620, 50, 650, 450]]), box: [-.5, -.5, 6.5, 4.5] }, over: [1.5, 1], why_beside: null },
      { id: 'f2', name: 'Loft', order: 2, measured: false, why_not: 'The drawing is too faint to read.', drawing: null, over: null, why_beside: null },
    ],
    things: [
      thing({ id: 't1', floor: 'f0', kind: 'room', name: 'Kitchen', use: 'kitchen', sure: 'in doubt', outline: box(.3, .3, 4, 5.7), top: typed, questions: ['q1'] }),
      thing({ id: 't2', floor: 'f0', kind: 'room', name: 'Bedroom / Store', use: null, sure: 'read by eye', outline: box(4.1, .3, 8.7, 3) }),
      thing({ id: 't3', floor: 'f0', kind: 'room', name: null, use: null, sure: 'in doubt', outline: box(4.1, 3.1, 6.4, 5.7), questions: ['q2', 'q4'] }),
      thing({ id: 't4', floor: 'f0', kind: 'room', name: 'WC & <b>bath</b>', use: 'wet', sure: 'waits for an answer', outline: [...box(6.5, 3.1, 8.7, 5.7), ...box(7.2, 4, 7.7, 4.5)], questions: ['q2'] }),
      wall('t5', 0, 'outside wall', [[0, .15], [9, .15]]), wall('t6', 1, 'outside wall', [[0, 5.85], [9, 5.85]]), wall('t7', 2, 'outside wall', [[.15, 0], [.15, 6]]), wall('t8', 3, 'outside wall', [[8.85, 0], [8.85, 6]]),
      wall('t9', 4, 'inside wall', [[4.05, .3], [4.05, 5.7]], { top: typed }), wall('t10', 5, 'inside wall', [[4.1, 3.05], [8.7, 3.05]], { first_seen: box(4.1, 3, 8.5, 3.1), why: 'Run on by 0.20 m to meet the next wall.' }),
      wall('t11', 6, 'inside wall', [[6.45, 3.1], [6.45, 5.7]], { top: { m: 2.1, from: 'printed on the section' } }),
      thing({ id: 't12', floor: 'f0', kind: 'inside door', name: 'D1', outline: box(4, 1, 4.1, 1.8), in_wall: 't9', along: [.7, 1.5], top: { m: 2, from: 'printed in the door schedule' }, sizes: [{ what: 'width', number: .8, unit: 'm', from: 'printed in the door schedule' }, { what: 'height', number: 2, unit: 'm', from: 'printed in the door schedule' }] }),
      thing({ id: 't13', floor: 'f0', kind: 'inside door', name: 'D2', outline: box(5, 3, 5.8, 3.1), in_wall: 't10', along: [.9, 1.7], sizes: [{ what: 'width', number: .8, unit: 'm', from: SCALED }] }),
      thing({ id: 't14', floor: 'f0', kind: 'inside door', name: 'D3', held: 'thrown out', sure: null, at: [6.45, 5.6], in_wall: null, along: null, foot: null, why: 'It runs past the end of its wall.' }),
      thing({ id: 't15', floor: 'f0', kind: 'inside wall', held: 'thrown out', sure: null, foot: null, no_place: 'The run did not keep where it stood.', why: 'It touched no other wall.' }),
      thing({ id: 't16', floor: 'f0', kind: 'room', name: 'Larder', use: 'storage', sure: 'in doubt', no_place: 'Its name stands in the list of rooms, and on no drawing.', questions: ['q3'] }),
      thing({ id: 't19', floor: null, kind: 'inside door', name: 'D9', outline: box(1, 1, 2, 2), in_wall: null, along: null }),
      thing({ id: 't17', floor: 'f0', kind: 'ramp', name: null, outline: box(-.9, 2, 0, 3) }),
      thing({ id: 't18', floor: 'f1', kind: 'room', name: 'Studio', use: 'studio', outline: box(.3, .3, 5.7, 3.7), sure: 'by your answer', questions: ['q5'], top: { m: 2.3, from: 'you typed it' } }),
    ],
    questions: [
      { id: 'q1', text: 'One side of this room is a line our code drew. What stands there?', answer: null }, { id: 'q2', text: 'Is the floor in these two rooms tiled?', answer: null }, { id: 'q3', text: 'Is there a larder at all?', answer: null },
      { id: 'q4', text: 'What is this room?', answer: null }, { id: 'q5', text: 'Is the studio one room or two?', answer: 'one room' }, { id: 'q6', text: 'Is the house new, or is it there already?', answer: null }],
    gaps: null, why_no_gaps: 'Not worked out yet.',
    lines: [['Floor area', 'the whole floor', null, 46.5, 'm2', ['t1', 't2', 't3', 't4']], ['Floor area', 'Kitchen', 't1', 20, 'm2', ['t1']], ['Skirting', 'Kitchen', 't1', 17.4, 'm', ['t1']], ['Floor area', 'Bedroom / Store', 't2', 12.4, 'm2', ['t2']], ['Floor area', 'a room with no name', 't3', 6, 'm2', ['t3']], ['Inside door', 'its frame', 't12', 1, 'nr', ['t12']], ['Inside wall, one face', 'between the kitchen and the bedroom', 't9', 13, 'm2', ['t9']], ['Inside doors', 'the whole floor', null, 2, 'nr', ['t12', 't13']]]
      .map(([item, text, of, number, unit, things], i) => ({ id: `l${i + 1}`, floor: 'f0', item, text, of, number, unit, how: i ? 'Area inside the walls, scaled.' : 'The rooms added up, each inside its walls, with the floor in the doorways in no room and in no total, as which finish runs through is not known. From a made-up sheet, page 1.', sure: 'in doubt', things, no_place: null }))
      .concat([{ id: 'l20', floor: 'f0', item: 'Wall shared with a neighbour', text: 'length', of: null, number: 6, unit: 'm', how: 'By your answer.', sure: 'by your answer', things: [], no_place: 'You gave its length, and not which wall it is.' }, { id: 'l21', floor: 'f1', item: 'Floor area', text: 'Studio', of: 't18', number: 18.4, unit: 'm2', how: 'Area inside the walls, scaled.', sure: 'by your answer', things: ['t18'], no_place: null }]),
    changed: [], not_measured: [{ what: 'Windows', why: 'We do not read them yet.' }, { what: 'Roof', why: 'We do not read it yet.' }],
  };
  for (const f of d.floors) f.main_line = (d.lines.find((l) => l.floor === f.id && l.of === null && l.item === 'Floor area') || { id: null }).id;
  for (const t of d.things) if (t.kind === 'room') t.main_line = (d.lines.find((l) => l.of === t.id && l.item === 'Floor area') || { id: null }).id;
  save('hard.json', d);
}
// 3. From a newer version of the tool: must not be opened half
save('newer.json', { contract: '2.0', storeys: [] });
