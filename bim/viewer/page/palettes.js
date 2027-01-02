// Two pastel palettes. Checked by sums for three kinds of colour blindness; red is kept for the gaps, so no room is pink.
(() => {
'use strict';
const PALETTES = [
  { name: 'Warm pastel', back: '#fbf2da', living: '#ffd665', kitchen: '#a6e2a4', sleeping: '#d3c0ff', plain: '#d8d0c0', wet: '#a3f3fb', hall: '#fff3c6', storage: '#c495f1', stairs: '#7f4aa3', out: '#6c3f1c', in: '#c8935a', door: '#2f7d74', floors: ['#ffd665', '#a6e2a4', '#d3c0ff'] },
  { name: 'Cool pastel', back: '#e4f0fb', living: '#88e2aa', kitchen: '#f8e76f', sleeping: '#a8bdf7', plain: '#cdd3d8', wet: '#6fdde8', hall: '#ebe9fc', storage: '#c096f6', stairs: '#6a48b8', out: '#2b4a7d', in: '#6088b9', door: '#1f7a5c', floors: ['#88e2aa', '#a8bdf7', '#c096f6'] },
];
// of a wall: new, there already, and so on; the designer's, checked by sums against all the rest. The old plan that does not tell, and nobody who says it, look alike
const WALLS = { new: '#ea8a18', 'stands already': '#612c06', screen: '#2982e9', 'not clear': '#929292', 'not known': '#929292' };
const KINDS = [['living', 'Living'], ['kitchen', 'Kitchen'], ['sleeping', 'Sleeping'], ['wet', 'Wet'], ['hall', 'Halls'], ['storage', 'Storage']];
Object.assign(window.VIEWER ||= {}, { PALETTES, KINDS, WALLS });
})();
