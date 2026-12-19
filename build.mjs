// Собирает игру в один файл ForestMail.html
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
const r = await build({ entryPoints: ['src/main.js'], bundle: true, minify: true, write: false, format: 'iife', target: 'es2022', loader: { '.glb': 'binary', '.ogg': 'binary' } });
const js = r.outputFiles[0].text.replaceAll('</script', '<\\/script');
const out = readFileSync('src/index.html', 'utf8').replace('/*BUNDLE*/', () => js);
writeFileSync('ForestMail.html', out);
console.log((out.length / 1e6).toFixed(1) + ' MB');
