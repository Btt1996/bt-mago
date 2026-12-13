/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./app/**/*.{ts,tsx}'],
  theme: { extend: {
    colors: {
      mago: {
        obsidian: 'var(--obsidian)', tyrian: 'var(--tyrian)', burgundy: 'var(--burgundy)',
        gold: 'var(--gold)', mediterranean: 'var(--mediterranean)', ivory: 'var(--text)',
      },
    },
  } },
  plugins: [],
};
