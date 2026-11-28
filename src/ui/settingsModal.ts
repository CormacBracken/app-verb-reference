export type SettingsModalAction = 'open' | 'done' | 'outside' | 'back';

export function settingsModalVisibility(_visible: boolean, action: SettingsModalAction): boolean {
  return action === 'open';
}
