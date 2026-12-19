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
  assert.deepEqual(shared?.glossesByCell['es:hablar-3'], ['he speaks', 'she speaks']);
  assert.deepEqual(shared?.glossesByCell['es:hablar-4'], ['you speak']);
  assert.ok(app.snapshot().groups.some(g => g.cells[0]?.subjectId === undefined));
  app.setQuery('habl');
  assert.equal(app.snapshot().expandedId, 'es:hablar');
  await app.toggleEntry('es:hablar');
  assert.equal(app.snapshot().expandedId, undefined);
});
test('search ignores surrounding whitespace and keeps a matching expansion', async () => {
  const app = await createApplication(fixtureData, memoryDevice(), localizedText);
  app.setQuery('hablar ');
  assert.deepEqual(app.snapshot().entries.map(e => e.id), ['es:hablar']);
  await app.toggleEntry('es:hablar');
  app.setQuery('  HÁBLAR  ');
  assert.equal(app.snapshot().expandedId, 'es:hablar');
  assert.equal(app.snapshot().query, '  HÁBLAR  ');
  app.setQuery('   ');
  assert.equal(app.snapshot().entries.length, fixtureData.catalogue.length);
});
test('opening another visible entry replaces the expansion and a second tap collapses it', async () => {
  const app = await createApplication(fixtureData, memoryDevice(), localizedText);
  await app.toggleEntry('es:hablar');
  assert.equal(app.snapshot().expandedId, 'es:hablar');
  assert.ok(app.snapshot().groups.some(group => group.alternatives.includes('hablo')));
  await app.toggleEntry('es:llover');
  assert.equal(app.snapshot().expandedId, 'es:llover');
  assert.ok(app.snapshot().groups.some(group => group.alternatives.includes('llueve')));
  assert.ok(!app.snapshot().groups.some(group => group.alternatives.includes('hablo')));
  await app.toggleEntry('es:llover');
  assert.equal(app.snapshot().expandedId, undefined);
  assert.deepEqual(app.snapshot().groups, []);
  app.setQuery('no-such-verb');
  assert.deepEqual(app.snapshot().entries, []);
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
test('partial forms stay visible without glosses while unavailable cells and empty categories are omitted', async () => {
  const { detail, content } = await fixtureData.loadEntry('es:hablar', 'en');
  const base = detail.cells[0]!;
  const cells = [
    { ...base, id: 'es:partial-visible', realization: { kind: 'forms', alternatives: ['hablo', ' '] } },
    { ...base, id: 'es:partial-unavailable', realization: { kind: 'forms', alternatives: ['', '   '] } },
    { ...base, id: 'es:partial-unselected', categoryId: 'es:imperfect-subjunctive', realization: { kind: 'forms', alternatives: ['hablara'] } },
  ] as const;
  const groups = groupCells(cells, { ...content, cells: {
    'es:partial-visible': { glosses: [] },
    'es:partial-unavailable': { glosses: ['not displayable'] },
    'es:partial-unselected': { glosses: ['not selected'] },
  } }, { ...defaults(fixtureData.build), categoryIds: ['es:present'] });
  assert.equal(groups.length, 1);
  assert.deepEqual(groups[0]?.alternatives, ['hablo']);
  assert.deepEqual(groups[0]?.glossesByCell['es:partial-visible'], []);
  assert.deepEqual(groups[0]?.cells.map(cell => cell.id), ['es:partial-visible']);
});
test('grouped alternatives keep each subject’s own glosses, including missing glosses', async () => {
  const { detail, content } = await fixtureData.loadEntry('es:hablar', 'en');
  const base = detail.cells.find(cell => cell.categoryId === 'es:present' && cell.subjectId === 'es:el')!;
  const cells = [
    { ...base, id: 'es:group-el', useId: 'es:group-use-el' },
    { ...base, id: 'es:group-usted', useId: 'es:group-use-usted', subjectId: 'es:usted' },
    { ...base, id: 'es:group-missing', useId: 'es:group-use-missing', subjectId: 'es:tu' },
  ] as const;
  const groups = groupCells(cells, { ...content, cells: {
    'es:group-el': { glosses: ['he speaks'] },
    'es:group-usted': { glosses: ['you speak (formal)'] },
    'es:group-missing': { glosses: [] },
  } }, defaults(fixtureData.build));
  assert.equal(groups.length, 1);
  assert.deepEqual(groups[0]?.cells.map(cell => cell.subjectId), ['es:el', 'es:usted', 'es:tu']);
  assert.deepEqual(groups[0]?.glossesByCell, {
    'es:group-el': ['he speaks'],
    'es:group-usted': ['you speak (formal)'],
    'es:group-missing': [],
  });
});
test('established absence suppresses only forms for the same use identity', async () => {
  const { detail, content } = await fixtureData.loadEntry('es:llover', 'en');
  const absence = detail.cells.find(cell => cell.realization.kind === 'absence' && cell.subjectId === 'es:yo')!;
  const conflictByUse = { ...absence, id: 'es:conflict-use', realization: { kind: 'forms', alternatives: ['lluevo'] } } as const;
  const sameSlotDifferentUse = { ...absence, id: 'es:same-slot-different-use', useId: 'es:generated-yo', realization: { kind: 'forms', alternatives: ['lluevo'] } } as const;
  const distinctSense = { ...absence, id: 'es:distinct-sense', useId: 'es:distinct-sense-use', subjectId: 'es:tu', realization: { kind: 'forms', alternatives: ['llueves'] } } as const;
  const groups = groupCells([absence, conflictByUse, sameSlotDifferentUse, distinctSense], { ...content, cells: {
    ...content.cells,
    'es:conflict-use': { glosses: ['I rain (generated)'] },
    'es:same-slot-different-use': { glosses: ['I rain (generated)'] },
    'es:distinct-sense': { glosses: ['you rain (generated)'] },
  } }, defaults(fixtureData.build));
  assert.equal(groups.filter(group => group.absenceExplanation).length, 1);
  assert.ok(!groups.some(group => group.cells.some(cell => cell.id === conflictByUse.id)));
  assert.deepEqual(groups.find(group => group.cells.some(cell => cell.id === sameSlotDifferentUse.id))?.alternatives, ['lluevo']);
  assert.deepEqual(groups.find(group => group.alternatives.includes('llueves'))?.cells.map(cell => cell.subjectId), ['es:tu']);
});
test('regional profile filtering applies to both forms and established absences', async () => {
  const { detail, content } = await fixtureData.loadEntry('es:llover', 'en');
  const absence = detail.cells.find(cell => cell.realization.kind === 'absence' && cell.subjectId === 'es:yo')!;
  const europeanAbsence = { ...absence, profileId: 'es:european' } as const;
  const europeanConflict = { ...absence, id: 'es:european-conflict', profileId: 'es:european', realization: { kind: 'forms', alternatives: ['lluevo'] } } as const;
  const latinForm = { ...absence, id: 'es:latin-form', profileId: 'es:latin-american', realization: { kind: 'forms', alternatives: ['lluevo'] } } as const;
  const regionalContent = { ...content, cells: {
    ...content.cells,
    'es:european-conflict': { glosses: ['I rain (generated)'] },
    'es:latin-form': { glosses: ['I rain'] },
  } };
  const european = groupCells([europeanAbsence, europeanConflict, latinForm], regionalContent,
    { ...defaults(fixtureData.build), profileId: 'es:european' });
  assert.ok(european.some(group => group.absenceExplanation));
  assert.ok(!european.some(group => group.alternatives.includes('lluevo')));
  const latinAmerican = groupCells([europeanAbsence, europeanConflict, latinForm], regionalContent,
    { ...defaults(fixtureData.build), profileId: 'es:latin-american' });
  assert.ok(latinAmerican.some(group => group.alternatives.includes('lluevo')));
  assert.ok(!latinAmerican.some(group => group.absenceExplanation));
});
test('explicit absence stays distinct from missing content and async failure', async () => {
  const app = await createApplication(fixtureData, memoryDevice(), localizedText);
  await app.toggleEntry('es:llover');
  assert.ok(app.snapshot().groups.some(g => g.absenceExplanation && g.alternatives.length === 0));
  await app.toggleEntry('es:missing');
  assert.equal(app.snapshot().status, 'error');
  const { detail, content } = await fixtureData.loadEntry('es:llover', 'en');
  const groups = groupCells(detail.cells, { ...content, cells: {} }, defaults(fixtureData.build));
  assert.ok(groups.some(group => group.alternatives.includes('llueve')));
  assert.ok(groups.some(group => group.alternatives.includes('llover')));
  assert.ok(!groups.some(group => group.absenceExplanation));
  assert.ok(groups.every(group => Object.values(group.glossesByCell).every(glosses => glosses.length === 0)));
});
test('empty selections expose an explanatory message distinct from missing forms', () => {
  assert.equal(localizedText.get('noFormsSelected', 'en'), 'No verb forms selected');
  assert.equal(localizedText.get('noFormsSelectedHint', 'en'),
    'Choose at least one tense in settings to see verb forms.');
  assert.equal(localizedText.get('chooseTenses', 'en'), 'Choose tenses');
  assert.equal(localizedText.get('noForms', 'en'), 'No forms available for this selection');
  assert.notEqual(localizedText.get('noFormsSelected', 'en'), localizedText.get('noForms', 'en'));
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
test('preference read failures use the existing reset handling', async () => {
  const device = memoryDevice(); device.readPreferences = async () => { throw new Error('permission denied'); };
  const app = await createApplication(fixtureData, device, localizedText);
  assert.deepEqual(app.snapshot().preferences, defaults(fixtureData.build));
  assert.equal(app.snapshot().notice, localizedText.get('preferencesReset', 'en'));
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
