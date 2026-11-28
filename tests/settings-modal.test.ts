import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createApplication } from '../src/application/index.ts';
import { customTensePresetId, defaults, deriveTensePresetId, recoverPreferences,
  type DeviceAdapter, type Preferences } from '../src/application/preferences.ts';
import { fixtureData } from '../src/linguistic/fixture/index.ts';
import type { Cell, ContentPack, LinguisticData, VerbDetail } from '../src/linguistic/contracts.ts';
import { localizedText } from '../src/text/index.ts';
import { groupDetailLines } from '../src/ui/presentation.ts';
import { settingsModalVisibility } from '../src/ui/settingsModal.ts';

function memoryDevice(raw: string | null = null): DeviceAdapter & { saved: string | null } {
  return { saved: raw, async readPreferences() { return this.saved; }, async writePreferences(_key, value) { this.saved = value; }, locales: () => ['en-GB'] };
}

test('settings modal opens and every acceptance dismissal closes it', () => {
  assert.equal(settingsModalVisibility(false, 'open'), true);
  for (const dismiss of ['done', 'outside', 'back'] as const) {
    assert.equal(settingsModalVisibility(true, dismiss), false);
    assert.equal(settingsModalVisibility(false, dismiss), false);
  }
});

test('settings labels identify the opener, dialog action and dismissal', () => {
  assert.equal(localizedText.get('openSettings', 'en'), 'Open settings');
  assert.equal(localizedText.get('settings', 'en'), 'Display settings');
  assert.equal(localizedText.get('done', 'en'), 'Done');
  assert.equal(localizedText.get('commonTenses', 'en'), 'Common learner');
  assert.equal(localizedText.get('allTenses', 'en'), 'All modern');
  assert.equal(localizedText.get('customTenses', 'en'), 'Custom');
  assert.equal(localizedText.get('showGlosses', 'en'), 'Show English glosses');
  assert.match(localizedText.get('latinAmerican', 'en'), /Rioplatense/);
});

test('profile, tense selection and gloss visibility persist across relaunch', async () => {
  const device = memoryDevice();
  const app = await createApplication(fixtureData, device, localizedText);
  const preferred: Preferences = {
    ...defaults(fixtureData.build),
    profileId: 'es:latin-american',
    categoryIds: ['es:imperfect-subjunctive'],
    showGlosses: false,
  };

  await app.savePreferences(preferred);
  app.setQuery('hab');
  await app.toggleEntry('es:hablar');
  const relaunched = await createApplication(fixtureData, device, localizedText);

  assert.deepEqual(relaunched.snapshot().preferences, preferred);
  assert.equal(relaunched.snapshot().query, '');
  assert.equal(relaunched.snapshot().expandedId, undefined);
});

test('preset state derives from the exact category selection', async () => {
  const build = fixtureData.build;
  const customId = customTensePresetId(build);
  assert.equal(customId, 'es:custom');
  assert.equal(deriveTensePresetId(build, [...build.defaults.categoryIds]), 'es:common');
  assert.equal(deriveTensePresetId(build, ['es:infinitive', 'es:present']), 'es:common');
  assert.equal(deriveTensePresetId(build, build.presets.find(preset => preset.id === 'es:all')!.categoryIds), 'es:all');
  assert.equal(deriveTensePresetId(build, ['es:present']), customId);
  assert.equal(deriveTensePresetId(build, []), customId);

  const device = memoryDevice();
  const app = await createApplication(fixtureData, device, localizedText);
  const single: Preferences = { ...defaults(build), categoryIds: ['es:imperfect-subjunctive'], showGlosses: false };
  await app.savePreferences(single);
  assert.deepEqual((await createApplication(fixtureData, device, localizedText)).snapshot().preferences, single);

  await app.toggleEntry('es:hablar');
  await app.savePreferences({ ...single, categoryIds: [] });
  assert.equal(app.snapshot().expandedId, 'es:hablar');
  assert.equal(app.snapshot().status, 'ready');
  assert.deepEqual(app.snapshot().groups, []);
  assert.equal(localizedText.get('noCategories', 'en'), 'No categories selected');
  assert.equal(localizedText.get('noForms', 'en'), 'No forms available for this selection');
  const relaunched = await createApplication(fixtureData, device, localizedText);
  assert.deepEqual(relaunched.snapshot().preferences.categoryIds, []);
});

test('expanded forms refresh immediately for gloss, profile and category changes', async () => {
  const presentEuropean: Cell = { id: 'es:test-present-european', useId: 'es:use-present-european',
    categoryId: 'es:present', profileId: 'es:european', subjectId: 'es:yo',
    realization: { kind: 'forms', alternatives: ['hablo'] } };
  const presentLatinAmerican: Cell = { ...presentEuropean, id: 'es:test-present-latin-american',
    profileId: 'es:latin-american', realization: { kind: 'forms', alternatives: ['hablás'] } };
  const infinitive: Cell = { id: 'es:test-infinitive', useId: 'es:use-infinitive',
    categoryId: 'es:infinitive', realization: { kind: 'forms', alternatives: ['hablar'] } };
  const detail: VerbDetail = { schemaVersion: 1, entryId: 'es:hablar',
    cells: [presentEuropean, presentLatinAmerican, infinitive] };
  const content: ContentPack = { schemaVersion: 1, entryId: 'es:hablar', userLanguage: 'en', cells: {
    [presentEuropean.id]: { glosses: ['I speak'] },
    [presentLatinAmerican.id]: { glosses: ['I speak'] },
    [infinitive.id]: { glosses: ['to speak'] },
  } };
  const data: LinguisticData = { ...fixtureData, async loadEntry() { return { detail, content }; } };
  const app = await createApplication(data, memoryDevice(), localizedText);
  app.setQuery('hablar');
  await app.toggleEntry('es:hablar');

  let state = app.snapshot();
  let present = state.groups.find(group => group.alternatives[0] === 'hablo');
  assert.ok(present);
  assert.deepEqual(groupDetailLines(present, data.build.subjects, state.preferences.showGlosses),
    [{ key: presentEuropean.id, text: 'yo: I speak' }]);

  await app.savePreferences({ ...state.preferences, showGlosses: false });
  state = app.snapshot();
  present = state.groups.find(group => group.alternatives[0] === 'hablo');
  assert.ok(present);
  assert.deepEqual(groupDetailLines(present, data.build.subjects, state.preferences.showGlosses),
    [{ key: presentEuropean.id, text: 'yo' }]);

  await app.savePreferences({ ...state.preferences, profileId: 'es:latin-american' });
  assert.ok(app.snapshot().groups.some(group => group.alternatives[0] === 'hablás'));
  assert.ok(!app.snapshot().groups.some(group => group.alternatives[0] === 'hablo'));

  await app.savePreferences({ ...app.snapshot().preferences, categoryIds: ['es:infinitive'] });
  assert.deepEqual(app.snapshot().groups.map(group => group.alternatives[0]), ['hablar']);
});

test('stored preset fields are ignored and categories remain authoritative', () => {
  const build = fixtureData.build;
  const legacy = { ...defaults(build), categoryIds: [...build.defaults.categoryIds], presetId: 'es:all' };
  assert.equal(deriveTensePresetId(build, recoverPreferences(JSON.stringify(legacy), build).preferences.categoryIds), 'es:common');

  legacy.categoryIds = ['es:imperfect-subjunctive'];
  const recovered = recoverPreferences(JSON.stringify(legacy), build).preferences;
  assert.equal(deriveTensePresetId(build, recovered.categoryIds), customTensePresetId(build));
  assert.deepEqual(recovered.categoryIds, ['es:imperfect-subjunctive']);
  assert.ok(!('presetId' in recovered));
});
