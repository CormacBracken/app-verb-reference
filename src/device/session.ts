import type { DeviceAdapter } from '../application/preferences.ts';
/** Foundation adapter only. Persistent native settings land with the UI milestone. */
export const sessionDevice: DeviceAdapter = {
  async readPreferences() { return null; },
  async writePreferences() { throw new Error('Persistent storage not yet installed'); },
  locales() { return [Intl.DateTimeFormat().resolvedOptions().locale]; },
};
