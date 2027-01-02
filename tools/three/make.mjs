// Makes bim/viewer/page/three.js: three.js from the npm registry, only what the page uses, in one file with its licence on top (design: architecture/design/viewer.md).
//   cd tools/three && npm ci && npm run make
// npm ci takes the very versions and hashes of package-lock.json and refuses any other. Made again, the file is the same to the byte; its hash stands in tests/test_viewer_page.py.
import crypto from 'node:crypto'; import fs from 'node:fs'; import path from 'node:path'; import { build } from 'esbuild';
const here = import.meta.dirname, page = path.join(here, '../../bim/viewer/page'), read = (f) => fs.readFileSync(f, 'utf8');
const used = [...new Set(['draw.js', 'page.js'].flatMap((f) => [...read(path.join(page, f)).matchAll(/\bT\.([A-Z]\w+)/g)].map((m) => m[1])))].filter((n) => n !== 'OrbitControls').sort();
const contents = `export { ${used.join(', ')} } from 'three'; export { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';`;
const made = await build({ stdin: { contents, resolveDir: here }, bundle: true, write: false, minify: true, format: 'iife', globalName: 'THREE', target: 'es2022', legalComments: 'none' });
const text = `/*\nthree.js 0.188.0, only what the viewer needs\n\n${read(path.join(here, 'node_modules/three/LICENSE')).trim()}\n*/\n${made.outputFiles[0].text}`;
fs.writeFileSync(path.join(page, 'three.js'), text); console.log(Buffer.byteLength(text), 'bytes, sha256', crypto.createHash('sha256').update(text).digest('hex'));
