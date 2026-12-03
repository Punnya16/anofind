import type { Config } from 'tailwindcss';
const config: Config = { content: ['./app/**/*.{ts,tsx}', './components/**/*.{ts,tsx}'], theme: { extend: { colors: { ink: '#0c1424', panel: '#111c2f', accent: '#668cff' } } }, plugins: [] };
export default config;
