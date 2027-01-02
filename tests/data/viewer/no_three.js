// A stand-in for three.js, for the tests of all that needs no 3D. Whatever is asked of it is again this nothing, and as a number it is 0.
// It goes out with the PR that brings the library, when the drawing itself is tested.
(() => {
'use strict';
const nothing = new Proxy(function () {}, {
  get: (t, k) => (k === Symbol.toPrimitive ? () => 0 : k === Symbol.iterator ? undefined : k in t && typeof k === 'string' && k.startsWith('_') ? t[k] : nothing),
  set: () => true, apply: () => nothing, construct: () => nothing,
});
class WebGLRenderer { constructor() { this.domElement = document.createElement('canvas'); return new Proxy(this, { get: (t, k) => (k === 'domElement' ? t[k] : nothing), set: () => true }); } }
window.THREE = new Proxy({}, { get: (_, k) => (k === 'WebGLRenderer' ? WebGLRenderer : nothing) });
})();
