import { readdir, readFile } from 'node:fs/promises';
import { resolve, relative, dirname } from 'node:path';
const root = resolve('src');
const allowed = { linguistic: ['linguistic'], application: ['application', 'linguistic', 'text'], text: ['text'], ui: ['ui', 'application', 'linguistic', 'text'], device: ['device', 'application', 'linguistic'] };
let failures = 0;
async function walk(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const file = resolve(directory, entry.name);
    if (entry.isDirectory()) { await walk(file); continue; }
    if (!/\.[jt]sx?$/.test(file)) continue;
    const owner = relative(root, file).split('/')[0];
    const source = await readFile(file, 'utf8');
    for (const match of source.matchAll(/(?:from\s*|import\s*\()\s*['"]([^'"]+)['"]/g)) {
      const specifier = match[1];
      const dependency = specifier.startsWith('.') ? relative(root, resolve(dirname(file), specifier)).split('/')[0] : undefined;
      if ((dependency && !allowed[owner]?.includes(dependency)) || (!dependency && ['application', 'linguistic', 'text'].includes(owner))) {
        console.error(`${relative(root, file)}: forbidden import ${specifier}`); failures++;
      }
    }
  }
}
await walk(root);
if (failures) process.exitCode = 1;
else console.log('Module import checks passed; pure modules have no platform or tooling imports.');
