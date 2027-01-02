// The house on the screen. It only draws what the data says, and works nothing out.
(() => {
'use strict';
const T = window.THREE, { WALLS } = window.VIEWER;

const COL = { foot: '#c9cccb', gap: '#e0122f', pick: '#16191b', ceil: '#fff6d8', other: '#a9a9a4', hole: '#7d8890' };
// what can be shown: layer, words, and where its colour comes from
const LAYERS = [
  ['floor', 'Floor areas', (p) => p.floors[0]], ['room', 'Rooms', (p) => p.living], ['out', 'Outside walls', (p) => p.out], ['in', 'Inside walls', (p) => p.in],
  ['door', 'Inside doors', (p) => p.door], ['stairs', 'Stairs', (p) => p.stairs], ['hole', 'Holes in floors and ceilings', () => COL.hole], ['nc', 'Not counted', 'stripes'], ['no', 'Thrown out by checks', 'crosses'], ['other', 'Other things', () => COL.other], ['ceil', 'Ceilings', () => COL.ceil],
];
const LOW = 1, pale = (c) => '#' + new T.Color(c).lerp(new T.Color('#ffffff'), .1).getHexString(); // metres: how high a wall is drawn when its height is not known
const CALM = ['no doubt found', 'by your answer', 'read by eye']; // any other state, one we do not know too, gets the "?"
const ease = (k) => (k < .5 ? 2 * k * k : 1 - 2 * (1 - k) * (1 - k));
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

function solid(poly, y0, y1) {
  const rings = poly;
  const sh = new T.Shape(rings[0].map((p) => new T.Vector2(...p)));
  rings.slice(1).forEach((h) => sh.holes.push(new T.Path(h.map((p) => new T.Vector2(...p)))));
  const made = new T.ExtrudeGeometry(sh, { depth: y1 - y0, bevelEnabled: false }), g = made.index ? made.toNonIndexed() : made;
  const p = g.attributes.position, uv = g.attributes.uv, a = p.array, u = uv.array;
  for (let i = 0; i < p.count; i++) { const y = a[i * 3 + 1]; a[i * 3 + 1] = y0 + a[i * 3 + 2]; a[i * 3 + 2] = y; }
  for (let i = 0; i < p.count; i += 3) {
    for (let k = 0; k < 3; k++) { const s = i * 3 + 3 + k, t = i * 3 + 6 + k; [a[s], a[t]] = [a[t], a[s]]; }
    for (let k = 0; k < 2; k++) { const s = i * 2 + 2 + k, t = i * 2 + 4 + k; [u[s], u[t]] = [u[t], u[s]]; }
  }
  g.computeVertexNormals(); g.computeBoundingSphere();
  return g;
}
function stripes() {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const x = c.getContext('2d'); x.fillStyle = '#ffd21f'; x.fillRect(0, 0, 64, 64); x.fillStyle = '#1b1b1b';
  for (const o of [-64, 0, 64]) { x.beginPath(); x.moveTo(o, 64); x.lineTo(o + 32, 64); x.lineTo(o + 96, 0); x.lineTo(o + 64, 0); x.fill(); }
  const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(1.6, 1.6); t.colorSpace = T.SRGBColorSpace; return t;
}
function crosses() { // what our checks threw out: pale, with small crosses
  const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 64, 64); x.strokeStyle = '#16191b'; x.lineWidth = 5;
  x.beginPath(); x.moveTo(14, 14); x.lineTo(50, 50); x.moveTo(50, 14); x.lineTo(14, 50); x.stroke();
  const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(4, 4); t.colorSpace = T.SRGBColorSpace; return t;
}
const middle = (poly) => { // a spot well inside, for the label; the first ring is the outer one
  const r = poly[0], xs = r.map((p) => p[0]), ys = r.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  let best = [(x0 + x1) / 2, (y0 + y1) / 2], far = -1;
  for (let i = 1; i < 24; i++) for (let j = 1; j < 24; j++) {
    const x = x0 + (x1 - x0) * i / 24, y = y0 + (y1 - y0) * j / 24; let inn = false, d = 1e9;
    for (let a = 0, b = r.length - 1; a < r.length; b = a++) {
      const [ax, ay] = r[a], [bx, by] = r[b];
      if ((ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) inn = !inn;
      const l = (bx - ax) ** 2 + (by - ay) ** 2, t = l ? Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / l)) : 0;
      d = Math.min(d, Math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)));
    }
    d -= .12 * Math.hypot(x - (x0 + x1) / 2, y - (y0 + y1) / 2);
    if (inn && d > far) { far = d; best = [x, y]; }
  }
  return best;
};

class House {
  constructor(box, data, { onPick = () => {}, onView = () => {}, palette } = {}) {
    this.pal = palette; Object.assign(this, { box, data, onPick, onView, mode: '3d', gap: 8, ours: 1, pad: { t: 64, b: 8, r: 0 }, wipe: null, picked: null, lit: null });
    this.floors = data.floors; this.show = { floor: true, room: true, out: true, in: true, door: true, stairs: true, hole: true, nc: true, no: true, other: true, ceil: false };
    this.on = this.floors.map(() => true); this.top = 0;
    this.byId = {}; this.meshes = [];
    const r = this.r = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.setClearColor(palette.back); r.domElement.style.cssText = 'display:block;touch-action:none;outline:none';
    box.append(r.domElement); this.tags = Object.assign(document.createElement('div'), { className: 'tags' }); box.append(this.tags);
    const sc = this.sc = new T.Scene(), hemi = new T.HemisphereLight('#ffffff', '#c9c9c4', 2.1), sun = new T.DirectionalLight('#ffffff', 1.5);
    sun.position.set(-5, 14, 9); sc.add(hemi, sun); [hemi, sun].forEach((l) => l.layers.enableAll());
    this.p = new T.PerspectiveCamera(32, 1, .5, 400); this.o = new T.OrthographicCamera(-1, 1, 1, -1, .1, 400); this.o.up.set(0, 0, -1);
    this.p.position.set(-16, 20, 32); this.o.position.set(6, 100, 8);
    this.pc = new T.OrbitControls(this.p, r.domElement); this.oc = new T.OrbitControls(this.o, r.domElement);
    this.pc.maxPolarAngle = 1.5; this.pc.minDistance = 4; this.pc.maxDistance = 150; this.pc.zoomToCursor = this.oc.zoomToCursor = true;
    this.oc.enableRotate = false; this.oc.mouseButtons.LEFT = T.MOUSE.PAN; this.oc.touches.ONE = T.TOUCH.PAN; this.oc.screenSpacePanning = true; this.oc.enabled = false;
    this.oc.minZoom = .12; this.oc.maxZoom = 12;
    for (const c of [this.pc, this.oc]) { c.enableDamping = false; c.addEventListener('change', () => this.draw()); c.addEventListener('start', () => { this.fly = null; }); }
    this.hatch = stripes(); this.cross = crosses(); this.floors.forEach((f, i) => this.build(f, i)); this.place();
    this.pointer(); new ResizeObserver(() => this.size()).observe(box); this.size(); this.paint(); this.home(0);
  }
  build(f, i) {
    const g = f.g = new T.Group(); this.sc.add(g); f.i = i;
    if (!f.box) { // no drawing: as large as what stands on it
      const q = f.els.flatMap((e) => (e.poly ? e.poly.flat(2) : [e.pin])), xs = q.map((p) => p[0]), ys = q.map((p) => p[1]);
      f.box = q.length ? [Math.min(...xs) - 1, Math.min(...ys) - 1, Math.max(...xs) + 1, Math.max(...ys) + 1] : [0, 0, 8, 6];
    }
    const [x0, y0, x1, y1] = f.box;
    const sheet = f.sheet = new T.Mesh(new T.PlaneGeometry(x1 - x0, y1 - y0), new T.MeshBasicMaterial({ color: '#fff', transparent: true }));
    sheet.rotation.x = -Math.PI / 2; sheet.position.set((x0 + x1) / 2, -.03, (y0 + y1) / 2); g.add(sheet);
    if (typeof f.picture === 'string' && f.picture.startsWith('data:image/')) {
      const img = new Image(); img.onload = () => {
        const most = Math.min(this.r.capabilities.maxTextureSize, matchMedia('(max-width:700px)').matches ? 2048 : 4096), W = f.picture.startsWith('data:image/svg') ? most : Math.min(most, img.naturalWidth), c = document.createElement('canvas');
        c.width = W; c.height = Math.round(W * (y1 - y0) / (x1 - x0)); c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
        const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; sheet.material.map = t; sheet.material.needsUpdate = true; f.drawn = true; this.draw();
      }; img.src = f.picture;
    }
    const add = (e, layer, geo, o = {}) => {
      const m = new T.Mesh(geo, new T.MeshLambertMaterial({ map: o.map || null, transparent: true, polygonOffset: !!o.front, polygonOffsetFactor: o.front ? -2 : 0, polygonOffsetUnits: o.front ? -2 : 0 }));
      m.userData = { e, layer, op: o.op ?? 1, map: o.map, state: o.state }; m.layers.set(1);
      const l = new T.LineSegments(new T.EdgesGeometry(geo, 30), new T.LineBasicMaterial({ transparent: true })); l.layers.set(1); m.add(l); m.userData.line = l;
      g.add(m); this.meshes.push(m);
    };
    for (const e of f.els) {
      this.byId[e.id] = e; const k = e.kind, map = k === 'nc' ? this.hatch : k === 'no' ? this.cross : null, y = e.y0, top = e.h ?? y + LOW;
      if (!e.poly) { // a place alone: a pin
        e.at = e.pin;
        if (k === 'nc' && e.line && e.line.length > 1) { // a glass screen: a line with no thickness, drawn thin and low, as no height of it is read
          const [a, b] = e.line, n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, x = (b[1] - a[1]) / n * .03, z = (b[0] - a[0]) / n * .03;
          add(e, k, solid([[[a[0] - x, a[1] + z], [b[0] - x, b[1] + z], [b[0] + x, b[1] - z], [a[0] + x, a[1] - z]]], y, y + LOW), { state: 'screen', front: true }); continue;
        }
        const s = new T.CylinderGeometry(.16, .16, .9, 20).toNonIndexed(); s.translate(e.pin[0], y + .5, e.pin[1]); add(e, k, s, { map: k === 'no' ? map : null }); continue;
      }
      e.at = middle(e.poly[0]); { const q = e.poly[0][0], w = (k) => Math.max(...q.map((p) => p[k])) - Math.min(...q.map((p) => p[k])); e.thin = Math.min(w(0), w(1)) < .5; } // too thin for a label
      for (const p of e.poly) {
        if (k === 'room') { add(e, 'room', solid(p, y, y + .06)); add(e, 'floor', solid(p, y, y + .06)); if (e.h != null) add(e, 'ceil', solid(p, e.h, e.h + .03), { op: .5 }); }
        else if (k === 'gap') add(e, 'gap', solid(p, 0, .09));
        else if (k === 'out' || k === 'in') { add(e, 'foot', solid(p, y, y + .05)); if (!this.data.tells || !e.parts.length) add(e, k, solid(p, y + .05, top)); }
        else if (k === 'door') add(e, 'door', solid(p, y + .04, top + .03), { front: true });
        else if (k === 'no') add(e, k, solid(p, y + .07, e.flat ? y + .16 : top + .02), { map, front: true });
        else add(e, k, solid(p, y, e.flat ? y + .07 : top), { map }); // stairs, holes, not counted, and a kind we do not know
      }
    }
    if (this.data.tells) for (const e of f.els) if (e.kind === 'out' || e.kind === 'in') for (const s of e.parts) for (const p of s.poly) add(e, e.kind, solid(p, e.y0 + .05, e.h ?? e.y0 + LOW), { state: s.state });
    f.tag = [x0 + .2, y1]; // where the floor's own name stands
  }
  place() { // the house, and beside it what could not be laid over it; on a tall screen, in front
    const tall = this.w < this.h, top = this.mode === 'top'; let H = null, a = 0;
    for (const p of this.data.piles) {
      let x = 0, z = 0; const B = [1e9, 1e9, -1e9, -1e9]; // the ground that this pile covers
      for (const f of p) { if (f.over && f !== p[0]) { x += f.over[0]; z -= f.over[1]; } f.sx = x; f.sz = z; B[0] = Math.min(B[0], f.box[0] + x); B[1] = Math.min(B[1], f.box[1] + z); B[2] = Math.max(B[2], f.box[2] + x); B[3] = Math.max(B[3], f.box[3] + z); }
      let dx = 0, dz = 0; if (!H) { H = B; a = tall ? B[0] : B[1] - 1.5; } else { dx = tall ? a - B[0] : H[2] + .8 - B[0]; dz = tall ? H[3] + .8 - B[1] : a - B[1]; a += (tall ? B[2] - B[0] : B[3] - B[1]) + .8; }
      p.forEach((f, i) => { f.up = i; f.g.position.set(f.sx + dx, top ? 0 : i * this.gap, f.sz + dz); });
    }
  }
  paint() { // what is seen, and in which colour
    const s = this.show, top = this.mode === 'top', pile = this.floors.some((f, i) => this.on[i] && f.pile.some((q) => q !== f && this.on[q.i]));
    this.floors.forEach((f, i) => { f.g.visible = top ? i === this.top : this.on[i]; f.sheet.material.opacity = top || !pile || !f.up ? 1 : .6; });
    for (const m of this.meshes) {
      const u = m.userData, l = u.layer, e = u.e;
      m.visible = l === 'foot' || l === 'gap' ? true : l === 'floor' ? s.floor && !s.room : s[l];
      const on = this.picked === e.id, lit = this.lit && this.lit.has(e.id), dim = this.lit && !lit && !on && l !== 'gap';
      const col = on && l !== 'gap' && l !== 'foot' && !u.map ? COL.pick : dim ? '#e9e9e6' : this.tone(u);
      m.material.color.set(col); const map = dim ? null : u.map || null; if (m.material.map !== map) { m.material.map = map; m.material.needsUpdate = true; }
      m.material.opacity = u.op * this.ours; m.material.depthWrite = m.material.opacity > .95;
      if (u.line) { u.line.material.color.set('#20262a'); u.line.material.opacity = (dim ? .5 : 1) * Math.max(.25, this.ours); }
    }
    this.label(); this.draw();
  }
  setPalette(p) { this.pal = p; this.r.setClearColor(p.back); this.paint(); }
  tone(u) { // the colour of a thing, by the palette
    const p = this.pal, e = u.e, l = u.layer; if (u.map) return '#ffffff'; if (u.state) return WALLS[u.state] || COL.other;
    return l === 'nc' ? '#ffd21f' : l === 'room' ? p[e.type] || p.plain : l === 'floor' ? p.floors[e.f.i % p.floors.length] : l === 'out' || l === 'in' ? (e.h != null ? p[l] : pale(p[l])) : l === 'door' || l === 'stairs' ? p[l] : COL[l] || COL.other;
  }
  marked(e) { return !CALM.includes(e.sure) && !e.alone; } // whether a room has the "?"
  label() {
    const L = []; const s = this.show;
    this.floors.forEach((f) => { L.push({ f, p: f.tag, y: 0, cls: 'fl', html: `<b>${f.name}</b>${f.marked ? '<i>?</i>' : ''}${f.notMeasured ? ' not measured' : this.data.gaps ? `${f.beside ? ' stands beside' : ''}<br>gaps not worked out` : f.beside ? ' stands beside' : ''}`, rank: 0, floor: true }); });
    for (const e of Object.values(this.byId)) {
      const on = this.picked === e.id; let cls, html, rank;
      if (e.kind === 'room' && (s.room || on)) { cls = e.rank ? 'rm big' : 'rm'; const n = e.main && e.main.n; html = `${e.name}<br><b>${n == null ? 'no number' : `${n.toFixed(2)} ${e.main.unit}`}</b>${this.marked(e) ? '<i>?</i>' : ''}`; rank = 50 - (n || 0) / 10 - (e.rank ? 20 : 0); }
      else if (e.kind === 'nc' && (s.nc || on)) { cls = 'nc'; html = `${e.name}<br>not counted`; rank = 10; }
      else if (e.kind === 'no' && (s.no || on)) { cls = 'no'; html = `${e.name}<br>thrown out`; rank = 20; }
      else if (e.kind === 'gap' && (on || !e.thin)) { cls = 'gp'; html = 'Nothing here'; rank = 5; }
      else if ((e.kind === 'other' || e.kind === 'hole') && (s[e.kind] || on)) { cls = 'rm'; html = e.name; rank = 15; }
      else if (e.kind === 'stairs' && (s.stairs || on)) { cls = 'st'; html = e.name; rank = 60; }
      else if (on) { cls = 'rm'; html = e.name.replace(', ', '<br>'); rank = 1; } else continue;
      if (this.lit && !this.lit.has(e.id) && !on && e.kind !== 'gap') continue;
      L.push({ e, f: e.f, p: e.at, y: on && (e.kind === 'in' || e.kind === 'out') ? (e.h ?? LOW) : .1, cls: cls + (on ? ' on' : ''), html, rank: on ? -1 : rank });
    }
    L.sort((a, b) => a.rank - b.rank); this.tags.replaceChildren(...L.map((l) => { const d = document.createElement('div'); d.className = l.cls; d.innerHTML = l.html; return (l.d = d); }));
    L.forEach((l) => { l.w = l.d.offsetWidth; l.h = l.d.offsetHeight; }); this.L = L;
  }
  tagsNow() {
    const cam = this.cam, v = new T.Vector3(), W = this.w, H = this.h, put = [], eye = cam.position, top = this.mode === 'top';
    for (const l of this.L || []) {
      const g = l.f.g; let ok = g.visible; if (top && l.floor) ok = false;
      if (ok) {
        v.set(l.p[0], l.y, l.p[1]).add(g.position); const q = v.clone(); v.project(cam);
        l.x = (v.x + 1) / 2 * W - (l.floor ? 0 : l.w / 2); l.Y = (1 - v.y) / 2 * H - (l.floor ? l.h : l.h / 2);
        if (l.cls === 'rm' || l.cls === 'st') { const px = top ? 100 * cam.zoom : H / 2 / Math.tan(cam.fov * Math.PI / 360) / q.distanceTo(eye); if (px < 15) ok = false; }
        ok &&= v.z < 1 && l.x > -l.w && l.x < W && l.Y > -l.h && l.Y < H;
        if ((l.floor || l.cls === 'nc' || l.cls === 'no') && l.x + l.w / 2 < W) l.x = Math.max(4, Math.min(W - l.w - 4, l.x));
        if (ok && this.wipe != null) { const x = this.wipe * W; if (l.x + (l.floor ? l.w : l.w / 2) < x) ok = false; else l.x = Math.max(l.x, x + 5); }
        if (ok && !top) for (const f of this.floors) if (f.g.visible && f !== l.f && f.g.position.y > q.y && eye.y > f.g.position.y) { // hidden by a floor above
          const k = (f.g.position.y - q.y) / (eye.y - q.y), x = q.x + (eye.x - q.x) * k - f.g.position.x, z = q.z + (eye.z - q.z) * k - f.g.position.z, b = f.box;
          if (x > b[0] && x < b[2] && z > b[1] && z < b[3]) { ok = false; break; }
        }
        if (ok && l.rank >= 0) { // no label over another: try a little lower and higher, else leave it out
          const m = 2, y = l.Y, free = () => put.every((r) => !(l.x < r.x + r.w + m && l.x + l.w + m > r.x && l.Y < r.Y + r.h + m && l.Y + l.h + m > r.Y));
          ok = [0, 1, -1].some((d) => { if (d && (l.floor || l.cls !== 'rm big' && l.cls !== 'rm')) return false; l.Y = y + d * (l.h + 6); return free(); });
        }
      }
      l.ok = ok; l.d.style.visibility = ok ? 'visible' : 'hidden'; if (ok) { l.d.style.transform = `translate(${Math.round(l.x)}px,${Math.round(l.Y)}px)`; put.push(l); }
    }
  }
  get cam() { return this.mode === 'top' ? this.o : this.p; }
  get con() { return this.mode === 'top' ? this.oc : this.pc; }
  size() {
    const W = this.w = this.box.clientWidth || 1, H = this.h = this.box.clientHeight || 1, was = this.p.aspect; this.r.setSize(W, H); this.p.aspect = W / H; this.p.updateProjectionMatrix();
    Object.assign(this.o, { left: -W / 200, right: W / 200, top: H / 200, bottom: -H / 200 }); this.o.updateProjectionMatrix(); this.place(); this.offset();
    if (this.ready && Math.abs(was - W / H) > .02) this.home(0); this.ready = true; this.draw();
  }
  offset() { const y = (this.pad.b - this.pad.t) / 2; for (const c of [this.p, this.o]) c.setViewOffset(this.w, this.h, this.pad.r / 2, y, this.w, this.h); }
  setPad(p) { Object.assign(this.pad, p); this.offset(); this.draw(); }
  draw() { if (!this.q) this.q = requestAnimationFrame(() => { this.q = 0; this.step(); this.frame(); }); }
  frame() {
    const r = this.r, c = this.cam; c.layers.set(0); c.layers.enable(1); c.updateMatrixWorld();
    if (this.wipe == null) { r.setScissorTest(false); r.render(this.sc, c); } else {
      const x = Math.round(this.wipe * this.w); r.setScissorTest(true);
      r.setScissor(0, 0, x, this.h); c.layers.set(0); r.render(this.sc, c);
      r.setScissor(x, 0, this.w - x, this.h); c.layers.enable(1); r.render(this.sc, c); r.setScissorTest(false);
    }
    this.tagsNow(); this.onView(this);
  }
  step() {
    const a = this.fly; if (!a) return; const k = Math.min(1, (performance.now() - a.t0) / a.ms), s = a.ms ? ease(k) : 1;
    a.go(k >= 1 || !a.ms ? 1 : s); if (k >= 1 || !a.ms) { this.fly = null; a.end?.(); } this.draw();
  }
  tween(ms, go, end) { if (still) ms = 0; this.fly = { t0: performance.now(), ms, go, end }; this.draw(); }
  // where the eye has to stand to see these corners
  seat(pts, dir) {
    const c = new T.Vector3(); const b = new T.Box3().setFromPoints(pts); b.getCenter(c); const cam = this.p.clone(); cam.clearViewOffset(); const hy = (this.h - this.pad.t - this.pad.b) / this.h * .95, hx = (this.w - this.pad.r) / this.w * .92; let lo = 2, hi = 200; cam.up.set(0, 1, 0);
    for (let n = 0; n < 4; n++) { lo = 2; hi = 200; for (let i = 0; i < 18; i++) { const d = (lo + hi) / 2; cam.position.copy(c).addScaledVector(dir, d); cam.lookAt(c); cam.updateMatrixWorld(); const ok = pts.every((p) => { const q = p.clone().project(cam); return q.z < 1 && Math.abs(q.x) < hx && Math.abs(q.y) < hy; }); ok ? hi = d : lo = d; }
      cam.position.copy(c).addScaledVector(dir, hi); cam.lookAt(c); cam.updateMatrixWorld(); // then put them in the middle
      const q = pts.map((p) => p.clone().project(cam)), mid = (k) => (Math.min(...q.map((p) => p[k])) + Math.max(...q.map((p) => p[k]))) / 2, t = Math.tan(cam.fov * Math.PI / 360) * hi;
      c.add(new T.Vector3(mid('x') * t * cam.aspect, mid('y') * t, 0).applyQuaternion(cam.quaternion)); }
    return [c.clone().addScaledVector(dir, hi), c];
  }
  corners(fs, tight) { const o = []; fs.forEach((f) => { const [a, b, c, d] = f.box, g = f.g.position, m = tight ? .4 : 0; for (const x of [a + m, c - m]) for (const z of [b + m, d - m]) for (const y of [0, 1.5]) o.push(new T.Vector3(x + g.x, y + g.y, z + g.z)); }); return o; }
  move(pos, tar, ms = 650) {
    const P = this.p.position.clone(), A = this.pc.target.clone(); this.pc.enabled = true;
    const a = new T.Spherical().setFromVector3(P.clone().sub(A)), b = new T.Spherical().setFromVector3(pos.clone().sub(tar)); let dt = b.theta - a.theta; dt = Math.atan2(Math.sin(dt), Math.cos(dt));
    this.tween(ms, (k) => { this.pc.target.lerpVectors(A, tar, k); const s = new T.Spherical(a.radius + (b.radius - a.radius) * k, a.phi + (b.phi - a.phi) * k, a.theta + dt * k); this.p.position.setFromSpherical(s).add(this.pc.target); this.p.lookAt(this.pc.target); }, () => this.pc.update());
  }
  flat(box, g, ms = 500) { // look straight down at a box
    const x = (box[0] + box[2]) / 2 + g.x, z = (box[1] + box[3]) / 2 + g.z, zoom = Math.min((this.w - this.pad.r) / 100 / (box[2] - box[0]), (this.h - this.pad.t - this.pad.b) / 100 / (box[3] - box[1])) * .96;
    const A = this.oc.target.clone(), B = new T.Vector3(x, 0, z), z0 = this.o.zoom;
    this.tween(ms, (k) => { this.oc.target.lerpVectors(A, B, k); this.o.position.set(this.oc.target.x, 100, this.oc.target.z); this.o.zoom = z0 + (zoom - z0) * k; this.o.updateProjectionMatrix(); this.o.lookAt(this.oc.target); }, () => this.oc.update());
  }
  home(ms = 650, dir = new T.Vector3(-.42, 1.05, .9).normalize()) {
    if (this.mode === 'top') return this.flat(this.floors[this.top].box, this.floors[this.top].g.position, ms);
    const fs = this.floors.filter((f, i) => this.on[i]); if (fs.length) this.move(...this.seat(this.corners(fs, true), dir), ms);
  }
  setMode(m, floor = this.top, ms = 600) {
    if (m === this.mode && floor === this.top) return this.home(ms); const was = this.mode; this.top = floor; this.mode = m; this.place(); this.pc.enabled = m === '3d'; this.oc.enabled = m === 'top'; this.paint();
    if (m === 'top') this.flat(this.floors[floor].box, this.floors[floor].g.position, 0);
    else { if (was === 'top') { const t = this.seat(this.corners(this.floors.filter((f, i) => this.on[i]), true), new T.Vector3(0, 1, .02).normalize()); this.pc.target.copy(t[1]); this.p.position.copy(t[0]); } this.home(ms); }
  }
  setGap(v) { this.gap = v; this.place(); this.draw(); }
  // light up a set of things; the rest turns pale
  light(ids) { this.lit = ids && ids.length ? new Set(ids) : null; this.paint(); }
  pick(id, go) { this.picked = id; if (id && go) this.look(id); this.paint(); }
  look(id) {
    const e = this.byId[id]; if (!e) return; const f = e.f, i = f.i; const r = e.pin ? [[e.pin[0] - 1, e.pin[1] - 1], [e.pin[0] + 1, e.pin[1] + 1]] : e.poly.flat(2);
    const xs = r.map((p) => p[0]), ys = r.map((p) => p[1]), m = 2.6, b = [Math.min(...xs) - m, Math.min(...ys) - m, Math.max(...xs) + m, Math.max(...ys) + m];
    if (this.mode === 'top') { if (this.top !== i) { this.top = i; this.place(); this.paint(); } return this.flat(b, f.g.position); }
    this.on = this.floors.map((q) => q === f); this.paint(); // this floor alone
    const g = f.g.position, o = []; for (const x of [b[0], b[2]]) for (const z of [b[1], b[3]]) for (const y of [0, 1.5]) o.push(new T.Vector3(x + g.x, y + g.y, z + g.z));
    this.move(...this.seat(o, new T.Vector3(-.28, 1, .7).normalize()));
  }
  pointer() {
    const el = this.r.domElement, ray = new T.Raycaster(); let d = null; ray.layers.set(1);
    el.addEventListener('pointerdown', (e) => { d = e.isPrimary ? [e.clientX, e.clientY] : null; });
    el.addEventListener('pointerup', (e) => {
      if (!d || Math.hypot(e.clientX - d[0], e.clientY - d[1]) > 6) return; d = null;
      const b = el.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
      const t = this.L.find((l) => l.ok && x >= l.x && x <= l.x + l.w && y >= l.Y && y <= l.Y + l.h);
      this.hitX = x; if (t) return this.onPick(t.e || null, t.floor ? t.f : null);
      if (this.wipe != null && x < this.wipe * this.w) return this.onPick(null, null);
      ray.setFromCamera(new T.Vector2(x / this.w * 2 - 1, 1 - y / this.h * 2), this.cam);
      const hit = ray.intersectObjects(this.meshes.filter((m) => m.visible && m.parent.visible), false).filter((h) => h.object.userData.layer !== 'ceil')[0];
      const e2 = hit?.object.userData.e; this.onPick(e2 || null, null);
    });
  }
}
Object.assign(window.VIEWER ||= {}, { House, LAYERS });
})();
