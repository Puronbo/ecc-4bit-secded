import { readFileSync, writeFileSync } from 'node:fs';

const src = readFileSync('ecc.js', 'utf8');
let out = src
  .replace(/^export const /gm, 'const ')
  .replace(/^export function /gm, 'function ')
  .replace(/^export declare /gm, '');

const names = [];
const re = /^export (?:const|function)\s+([A-Za-z_][A-Za-z0-9_]*)/gm;
let m;
while ((m = re.exec(src)) !== null) names.push(m[1]);

out += '\nmodule.exports = { ' + [...new Set(names)].join(', ') + ' };\n';
writeFileSync('ecc.cjs', out);
console.log('wrote ecc.cjs');
