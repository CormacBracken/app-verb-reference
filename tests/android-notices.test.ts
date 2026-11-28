import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cp, mkdir, mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { createRequire } from 'node:module';

const root = resolve(import.meta.dirname, '..');
const require = createRequire(import.meta.url);
const withCorpusNotices = require('../plugins/withCorpusNotices.cjs');
const NOTICE_FILES = [
  'ATTRIBUTION.md',
  'conjugate-esp-MIT.txt',
  'freedict-COPYING.txt',
  'freedict-tei-header.xml',
] as const;

test('app config registers the tracked corpus notice plugin', async () => {
  const config = JSON.parse(await readFile(join(root, 'app.json'), 'utf8'));
  assert.ok(config.expo.plugins.includes('./plugins/withCorpusNotices.cjs'));
  assert.deepEqual(withCorpusNotices.NOTICE_FILES, NOTICE_FILES);
  assert.deepEqual(
    (await readdir(join(root, 'corpus/production/notices'))).sort(),
    [...NOTICE_FILES].sort(),
  );
});

test('Android prebuild mod copies the required notices into app assets', async (t) => {
  const projectRoot = await mkdtemp(join(tmpdir(), 'verb-reference-notices-'));
  t.after(() => rm(projectRoot, { recursive: true, force: true }));

  const source = join(projectRoot, 'corpus/production/notices');
  await mkdir(source, { recursive: true });
  for (const file of NOTICE_FILES) {
    await cp(join(root, 'corpus/production/notices', file), join(source, file));
  }

  const destination = join(projectRoot, 'android/app/src/main/assets/notices');
  await mkdir(destination, { recursive: true });
  await writeFile(join(destination, 'ATTRIBUTION.md'), 'stale manual copy');

  const config = withCorpusNotices({ name: 'Verb Reference', slug: 'verb-reference' });
  const runAndroidDangerousMod = config.mods.android.dangerous;
  assert.equal(typeof runAndroidDangerousMod, 'function');
  await runAndroidDangerousMod({
    ...config,
    modRequest: { projectRoot, nextMod: (value: unknown) => value },
  });

  assert.deepEqual(
    (await readdir(destination)).sort(),
    [...NOTICE_FILES].sort(),
  );
  for (const file of NOTICE_FILES) {
    assert.deepEqual(
      await readFile(join(destination, file)),
      await readFile(join(root, 'corpus/production/notices', file)),
    );
  }
});
