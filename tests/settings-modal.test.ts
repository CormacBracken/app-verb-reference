import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createApplication } from '../src/application/index.ts';
import { defaults, type DeviceAdapter, type Preferences } from '../src/application/preferences.ts';
import { fixtureData } from '../src/linguistic/fixture/index.ts';
import { localizedText } from '../src/text/index.ts';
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
  const relaunched = await createApplication(fixtureData, device, localizedText);

  assert.deepEqual(relaunched.snapshot().preferences, preferred);
});
