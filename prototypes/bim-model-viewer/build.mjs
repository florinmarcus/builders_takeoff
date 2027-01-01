// Makes each page as one file, with the library and its licence inside. Run: npm ci && node build.mjs
// The library's version is fixed in package.json and its hash in package-lock.json; npm ci refuses any other.
import fs from 'node:fs'; import path from 'node:path'; import { build } from 'esbuild';
const here = import.meta.dirname, out = path.join(here, 'build'), at = (...p) => path.join(here, ...p);
const licence = fs.readFileSync(at('node_modules/three/LICENSE'), 'utf8').trim(), css = fs.readFileSync(at('src/base.css'), 'utf8');
fs.mkdirSync(out, { recursive: true });
const NAMES = { 1: '1-turn-it', 2: '2-over-the-drawing', 3: '3-take-me-round' };
for (const [n, name] of Object.entries(NAMES)) {
  if (process.env.ONLY && process.env.ONLY !== n) continue;
  if (!fs.existsSync(at(`src/${n}.html`))) continue;
  const src = fs.readFileSync(at(`src/${n}.html`), 'utf8'), [, code] = src.match(/<script type="module">([\s\S]*)<\/script>/);
  const other = process.env.HOUSE, data = other ? path.join(other, 'house.json') : at(`data/house-${n}.json`), plans = other ? path.join(other, 'plans.json') : at('data/plans.json');
  const js = (await build({ stdin: { contents: code, resolveDir: at('src'), loader: 'js' }, bundle: true, write: false, minify: true, format: 'iife', target: 'es2022', legalComments: 'none', alias: { '@data': data, '@plans': plans } })).outputFiles[0].text.replaceAll('</script', '<\\/script');
  const [, title, style, body] = src.match(/<title>([\s\S]*?)<\/title>\s*<style>([\s\S]*?)<\/style>([\s\S]*?)<script type="module">/);
  const page = `<!DOCTYPE html>\n<html lang="en-GB"><head><meta charset="utf-8"><title>${title}</title><meta name="claude:search" content="A made-up house in 3D and from above, for an estimator to see what was read from the drawings and what was missed. Prototype ${n} of 3."><meta name="viewport" content="width=device-width,initial-scale=1"><style>${css}${style}</style></head><body>${body}\n<!--\nthree.js 0.188.0\n\n${licence}\n-->\n<script>${js}</script></body></html>\n`;
  fs.writeFileSync(path.join(out, `${name}.html`), page); console.log(name, Math.round(page.length / 1024), 'KB');
}
if (fs.existsSync(at('src/progress.html'))) fs.copyFileSync(at('src/progress.html'), path.join(out, 'progress.html'));
// The viewer itself (#549) needs no build: a folder of plain files. Only the library is made here, once, from its fixed version.
import crypto from 'node:crypto';
const V = at('viewer'), NAMES3 = [...new Set([...fs.readFileSync(path.join(V, 'draw.js'), 'utf8').matchAll(/\bT\.([A-Z]\w+)/g), ...fs.readFileSync(path.join(V, 'page.js'), 'utf8').matchAll(/\bT\.([A-Z]\w+)/g)].map((m) => m[1]))].filter((n) => n !== 'OrbitControls').sort();
const lib = (await build({ stdin: { contents: `export { ${NAMES3.join(', ')} } from 'three'; export { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';`, resolveDir: here }, bundle: true, write: false, minify: true, format: 'iife', globalName: 'THREE', target: 'es2022', legalComments: 'none' })).outputFiles[0].text;
const three = `/*\nthree.js 0.188.0, only what the viewer needs\n\n${licence}\n*/\n${lib}`; console.log('three.js', three.length, 'bytes, sha256', crypto.createHash('sha256').update(three).digest('hex'));
const FILES = ['index.html', 'viewer.css', 'read.js', 'palettes.js', 'draw.js', 'ui.js', 'page.js'], call = (json) => (json == null ? '' : `house(${json.replaceAll('<', '\\u003c').trim()})\n`);
const houses = { house: at('viewer/examples/house.json'), whole: at('viewer/examples/whole.json'), hard: at('viewer/examples/hard.json'), newer: at('viewer/examples/newer.json'), none: null, ...(process.env.HOUSEFILE ? { mine: process.env.HOUSEFILE } : {}) };
for (const [n, file] of Object.entries(houses)) {
  const dir = path.join(out, `viewer-${n}`), json = file && fs.readFileSync(file, 'utf8'); fs.mkdirSync(dir, { recursive: true }); // as a run would leave it: a folder
  for (const f of FILES) fs.copyFileSync(path.join(V, f), path.join(dir, f)); fs.writeFileSync(path.join(dir, 'three.js'), three); fs.writeFileSync(path.join(dir, 'the-house.js'), call(json));
  const one = fs.readFileSync(path.join(V, 'index.html'), 'utf8').replace('<link rel="stylesheet" href="viewer.css">', () => `<style>${fs.readFileSync(path.join(V, 'viewer.css'), 'utf8')}</style>`) // and as one file, for a private link
    .replace(/<script src="([\w-]+\.js)"><\/script>/g, (_, f) => `<script>${fs.readFileSync(path.join(dir, f), 'utf8').replaceAll('</script', '<\\/script')}</script>`);
  fs.writeFileSync(path.join(out, `viewer-${n}.html`), one); console.log(`viewer-${n}`, Math.round(one.length / 1024), 'KB');
}
