import { documentDirectory, getInfoAsync, readAsStringAsync, writeAsStringAsync } from 'expo-file-system/legacy';
import type { DeviceAdapter } from '../application/preferences.ts';

function preferencesPath(key: string) {
  if (!documentDirectory) throw new Error('Persistent storage is unavailable');
  const name = key.replace(/[^a-z0-9]+/gi, '-');
  return documentDirectory + name + '.json';
}

export const sessionDevice: DeviceAdapter = {
  async readPreferences(key) {
    const path = preferencesPath(key);
    if (!(await getInfoAsync(path)).exists) return null;
    return await readAsStringAsync(path);
  },
  async writePreferences(key, value) {
    await writeAsStringAsync(preferencesPath(key), value);
  },
  locales() {
    return [Intl.DateTimeFormat().resolvedOptions().locale];
  },
};
