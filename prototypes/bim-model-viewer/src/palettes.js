// Three palettes. Checked by sums for three kinds of colour blindness; red is kept for the gaps.
export const PALETTES = [
  { name: 'Paintbox', back: '#cfeaf7', living: '#fc9531', sleeping: '#0089ff', wet: '#92fcfb', circ: '#f0e684', storage: '#beabfc', stairs: '#7a1fa8', out: '#15235e', in: '#847ab2', door: '#307d63', floors: ['#fc9531', '#0089ff', '#beabfc'], dark: false },
  { name: 'Garden', back: '#dcefc4', living: '#96ea22', sleeping: '#6442e4', wet: '#37c5fc', circ: '#f9d9f5', storage: '#f4b695', stairs: '#321162', out: '#0b4f45', in: '#329d9d', door: '#e38700', floors: ['#96ea22', '#37c5fc', '#f4b695'], dark: false },
  { name: 'Night', back: '#121c44', living: '#f0d43b', sleeping: '#2483ff', wet: '#70d3ad', circ: '#c3e2fe', storage: '#c2a0ff', stairs: '#721cc4', out: '#35297e', in: '#a080b5', door: '#277e66', floors: ['#f0d43b', '#2483ff', '#c2a0ff'], dark: true },
];
export const KINDS = [['living', 'Living'], ['sleeping', 'Sleeping'], ['wet', 'Wet rooms'], ['circ', 'Halls'], ['storage', 'Storage']];
