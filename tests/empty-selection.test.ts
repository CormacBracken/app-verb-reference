import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createApplication } from '../src/application/index.ts';
import { chooseTensePreset, type DeviceAdapter } from '../src/application/preferences.ts';
import { fixtureData } from '../src/linguistic/fixture/index.ts';
import { localizedText } from '../src/text/index.ts';
import { formsEmptyState } from '../src/ui/presentation.ts';

function memoryDevice(): DeviceAdapter & { saved: string | null } {
  return { saved: null, async readPreferences() { return this.saved; },
    async writePreferences(_key, value) { this.saved = value; }, locales: () => ['en-GB'] };
}

test('only zero selected categories produce the explanatory selection-empty state', () => {
  assert.equal(formsEmptyState('ready', 0, 0), 'selection-empty');
  assert.equal(formsEmptyState('ready', 0, 1), 'no-forms');
  assert.equal(formsEmptyState('ready', 1, 0), 'none');
  assert.equal(formsEmptyState('loading', 0, 0), 'none');
  assert.equal(formsEmptyState('error', 0, 0), 'none');
  assert.notEqual(localizedText.get('noFormsSelected', 'en'), localizedText.get('noForms', 'en'));
});

test('empty selection retains search and expansion, then restores forms from a preset', async () => {
  const app = await createApplication(fixtureData, memoryDevice(), localizedText);
  app.setQuery('hab');
  assert.deepEqual(app.snapshot().entries.map(entry => entry.id), ['es:hablar']);
  await app.toggleEntry('es:hablar');
  assert.ok(app.snapshot().groups.some(group => group.alternatives.includes('hablo')));

  await app.savePreferences({ ...app.snapshot().preferences, categoryIds: [] });
  const empty = app.snapshot();
  assert.deepEqual(empty.preferences.categoryIds, []);
  assert.deepEqual(empty.groups, []);
  assert.equal(empty.query, 'hab');
  assert.equal(empty.expandedId, 'es:hablar');
  assert.deepEqual(empty.entries.map(entry => entry.id), ['es:hablar']);
  assert.equal(formsEmptyState(empty.status, empty.groups.length, empty.preferences.categoryIds.length),
    'selection-empty');

  const common = fixtureData.build.presets.find(preset => preset.id === 'es:common');
  assert.ok(common);
  await app.savePreferences(chooseTensePreset(empty.preferences, common));
  const restored = app.snapshot();
  assert.ok(restored.groups.some(group => group.alternatives.includes('hablo')));
  assert.deepEqual(restored.entries.map(entry => entry.id), ['es:hablar']);
  assert.equal(restored.expandedId, 'es:hablar');
  assert.equal(formsEmptyState(restored.status, restored.groups.length, restored.preferences.categoryIds.length),
    'none');
});
