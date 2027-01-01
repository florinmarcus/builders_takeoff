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
// The viewer itself (#549): the page, then one call of house({...}) with the file. HOUSEFILE: any file of the contract
const shell = async () => {
  const src = fs.readFileSync(at('viewer/page.html'), 'utf8'), [, title, style, body, code] = src.match(/<title>([\s\S]*?)<\/title>\s*<style>([\s\S]*?)<\/style>([\s\S]*?)<script type="module">([\s\S]*)<\/script>/);
  const js = (await build({ stdin: { contents: code, resolveDir: at('viewer'), loader: 'js' }, bundle: true, write: false, minify: true, format: 'iife', target: 'es2022', legalComments: 'none' })).outputFiles[0].text.replaceAll('</script', '<\\/script');
  return (json, note) => `<!DOCTYPE html>\n<html lang="en-GB"><head><meta charset="utf-8"><title>${title}</title><meta name="claude:search" content="A house in 3D and from above, stop by stop, for an estimator to see what was read from the drawings, what was not counted and what is in doubt."><meta name="viewport" content="width=device-width,initial-scale=1"><style>${fs.readFileSync(at('viewer/base.css'), 'utf8')}${style}</style></head><body>${body}\n<!--\nthree.js 0.188.0\n\n${licence}\n-->\n<script>window.NOTE=${JSON.stringify(note)}</script>\n<script>${js}</script>\n<script>${json == null ? '' : `house(${json.replaceAll('<', '\\u003c').trim()})`}</script></body></html>\n`;
};
const page = await shell(), put = (name, file, note) => { const t = page(file && fs.readFileSync(file, 'utf8'), note); fs.writeFileSync(path.join(out, name), t); console.log(name, Math.round(t.length / 1024), 'KB'); };
for (const n of ['house', 'hard', 'newer']) put(`viewer-${n}.html`, at(`viewer/examples/${n}.json`), 'A made-up house, to try the page');
put('viewer-none.html', null, '');
if (process.env.HOUSEFILE) put('viewer.html', process.env.HOUSEFILE, '');
