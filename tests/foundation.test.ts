import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fixtureData } from '../src/linguistic/fixture/index.ts';
import type { LinguisticData } from '../src/linguistic/contracts.ts';
import { createApplication, groupCells } from '../src/application/index.ts';
import { defaults, recoverPreferences, resolveLanguage, type DeviceAdapter } from '../src/application/preferences.ts';
import { localizedText } from '../src/text/index.ts';
function memoryDevice(raw: string | null = null): DeviceAdapter & { saved: string | null } {
  return { saved: raw, async readPreferences() { return this.saved; }, async writePreferences(_key, value) { this.saved = value; }, locales: () => ['en-GB'] };
}
test('bundled lookup assembles forms and independent English content; unknown entry rejects', async () => {
  const entry = await fixtureData.loadEntry('es:hablar', 'en');
  assert.equal(entry.detail.entryId, entry.content.entryId);
  for (const use of fixtureData.build.requiredUses) assert.ok(entry.detail.cells.some(cell => cell.useId === use.useId));
  for (const cell of entry.detail.cells) assert.ok(entry.content.cells[cell.id]);
  await assert.rejects(fixtureData.loadEntry('es:missing', 'en'));
  await assert.rejects(fixtureData.loadEntry('es:hablar', 'fr'));
});
test('composition filters in catalogue order and derives groups preserving subject and meanings', async () => {
  const app = await createApplication(fixtureData, memoryDevice(), localizedText);
  assert.deepEqual(app.snapshot().entries.map(e => e.infinitive), ['hablar', 'llover']);
  app.setQuery('HÁB');
  assert.deepEqual(app.snapshot().entries.map(e => e.id), ['es:hablar']);
  await app.toggleEntry('es:hablar');
  const shared = app.snapshot().groups.find(g => g.alternatives[0] === 'habla');
  assert.deepEqual(shared?.cells.map(c => c.subjectId), ['es:el', 'es:usted']);
  assert.deepEqual(shared?.glosses, ['he speaks', 'she speaks', 'you speak']);
  assert.ok(app.snapshot().groups.some(g => g.cells[0]?.subjectId === undefined));
  app.setQuery('habl');
  assert.equal(app.snapshot().expandedId, 'es:hablar');
  await app.toggleEntry('es:hablar');
  assert.equal(app.snapshot().expandedId, undefined);
});
test('grouping retains complete alternatives and never merges partial overlaps or folded forms', async () => {
  const { detail, content } = await fixtureData.loadEntry('es:hablar', 'en');
  const cell = detail.cells[4]!;
  const prefs = { ...defaults(fixtureData.build), categoryIds: ['es:imperfect-subjunctive'] as const };
  const groups = groupCells([cell, { ...cell, id: 'es:copy', realization: { kind: 'forms', alternatives: ['hablara'] } }, { ...cell, id: 'es:accent', realization: { kind: 'forms', alternatives: ['hablára', 'hablase'] } }],
    { ...content, cells: { ...content.cells, 'es:copy': { glosses: ['other meaning'] }, 'es:accent': { glosses: ['accent meaning'] } } }, prefs);
  assert.equal(groups.length, 3);
  assert.deepEqual(groups[0]?.alternatives, ['hablara', 'hablase']);
});
test('explicit absence stays distinct from missing content and async failure', async () => {
  const app = await createApplication(fixtureData, memoryDevice(), localizedText);
  await app.toggleEntry('es:llover');
  assert.ok(app.snapshot().groups.some(g => g.absenceExplanation && g.alternatives.length === 0));
  await app.toggleEntry('es:missing');
  assert.equal(app.snapshot().status, 'error');
  const { detail, content } = await fixtureData.loadEntry('es:llover', 'en');
  assert.throws(() => groupCells(detail.cells, { ...content, cells: {} }, defaults(fixtureData.build)), /Missing cell content/);
});
test('saved empty selections survive relaunch; query and expansion reset', async () => {
  const device = memoryDevice();
  const app = await createApplication(fixtureData, device, localizedText);
  await app.savePreferences({ ...app.snapshot().preferences, categoryIds: [], showGlosses: false });
  app.setQuery('hab'); await app.toggleEntry('es:hablar');
  assert.deepEqual(app.snapshot().groups, []);
  const relaunched = await createApplication(fixtureData, device, localizedText);
  assert.deepEqual(relaunched.snapshot().preferences.categoryIds, []);
  assert.equal(relaunched.snapshot().query, ''); assert.equal(relaunched.snapshot().expandedId, undefined);
});
test('preference recovery prunes stale IDs, resets invalid records and persists unavailable language fallback', async () => {
  const prefs = { ...defaults(fixtureData.build), categoryIds: ['es:retired', 'es:present'], profileId: 'es:retired', userLanguageMode: { kind: 'explicit', locale: 'fr' } };
  const device = memoryDevice(JSON.stringify(prefs));
  const app = await createApplication(fixtureData, device, localizedText);
  assert.deepEqual(app.snapshot().preferences.categoryIds, ['es:present']);
  assert.equal(app.snapshot().preferences.profileId, 'es:european');
  assert.deepEqual(app.snapshot().preferences.userLanguageMode, { kind: 'explicit', locale: 'en' });
  assert.match(app.snapshot().notice!, /English/);
  const relaunched = await createApplication(fixtureData, device, localizedText);
  assert.equal(relaunched.snapshot().notice, undefined);
  for (const raw of ['{', '{"version":99}', 'null']) assert.equal(recoverPreferences(raw, fixtureData.build).notice, 'preferencesReset');
});
test('device locale resolution selects exact, then generic, then English; explicit choice is fixed', () => {
  const build = { ...fixtureData.build, availableUserLanguages: ['en', 'fr', 'fr-CA'] };
  const prefs = defaults(build);
  assert.equal(resolveLanguage(prefs, build, ['fr-CA']), 'fr-CA');
  assert.equal(resolveLanguage(prefs, build, ['fr-BE']), 'fr');
  assert.equal(resolveLanguage(prefs, build, ['ja']), 'en');
  assert.equal(resolveLanguage({ ...prefs, userLanguageMode: { kind: 'explicit', locale: 'en' } }, build, ['fr']), 'en');
});
test('storage failures retain session settings with notice', async () => {
  const device = memoryDevice(); device.writePreferences = async () => { throw new Error('disk full'); };
  const app = await createApplication(fixtureData, device, localizedText);
  await app.savePreferences({ ...app.snapshot().preferences, categoryIds: [] });
  assert.deepEqual(app.snapshot().preferences.categoryIds, []);
  assert.match(app.snapshot().notice!, /session/);
});
test('late lookup cannot replace a newer query or selection', async () => {
  let finish!: (value: Awaited<ReturnType<LinguisticData['loadEntry']>>) => void;
  const data: LinguisticData = { ...fixtureData, loadEntry: () => new Promise(resolve => { finish = resolve; }) };
  const app = await createApplication(data, memoryDevice(), localizedText);
  const pending = app.toggleEntry('es:hablar'); app.setQuery('llover');
  finish(await fixtureData.loadEntry('es:hablar', 'en')); await pending;
  assert.equal(app.snapshot().expandedId, undefined); assert.equal(app.snapshot().status, 'idle');
});

test('search folds ñ without changing entry identity; settings retain and refresh the expanded entry', async () => {
  const data: LinguisticData = { ...fixtureData, catalogue: [{ id: 'es:fixture-enar', infinitive: 'eñar', source: { snapshot: 'test', lemma: 'eñar' } }, ...fixtureData.catalogue] };
  const app = await createApplication(data, memoryDevice(), localizedText);
  app.setQuery('EN'); assert.equal(app.snapshot().entries[0]?.id, 'es:fixture-enar');
  app.setQuery(''); await app.toggleEntry('es:hablar');
  await app.savePreferences({ ...app.snapshot().preferences, categoryIds: [] });
  assert.equal(app.snapshot().expandedId, 'es:hablar'); assert.deepEqual(app.snapshot().groups, []);
});
