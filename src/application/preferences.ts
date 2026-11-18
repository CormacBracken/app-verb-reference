import type { BuildDefinition, Id } from '../linguistic/contracts.ts';
import type { TextKey } from '../text/index.ts';
export interface Preferences {
  version: 1;
  targetLanguage: string;
  profileId?: Id;
  categoryIds: readonly Id[];
  showGlosses: boolean;
  userLanguageMode: { kind: 'device' } | { kind: 'explicit'; locale: string };
}
export interface DeviceAdapter {
  readPreferences(key: string): Promise<string | null>;
  writePreferences(key: string, value: string): Promise<void>;
  locales(): readonly string[];
}
export function defaults(build: BuildDefinition): Preferences {
  return { version: 1, targetLanguage: build.targetLanguage, profileId: build.defaults.profileId,
    categoryIds: [...build.defaults.categoryIds], showGlosses: true, userLanguageMode: { kind: 'device' } };
}
export function resolveLanguage(prefs: Preferences, build: BuildDefinition, locales: readonly string[]): string {
  if (prefs.userLanguageMode.kind === 'explicit') return prefs.userLanguageMode.locale;
  for (const locale of locales) {
    const exact = build.availableUserLanguages.find(l => l.toLowerCase() === locale.toLowerCase());
    if (exact) return exact;
    const generic = build.availableUserLanguages.find(l => l === locale.split(/[-_]/)[0]?.toLowerCase());
    if (generic) return generic;
  }
  return build.defaults.userLanguage;
}
/** v1 is the first supported format; future supported migrations enter here. */
export function recoverPreferences(raw: string | null, build: BuildDefinition): { preferences: Preferences; notice?: TextKey } {
  if (raw === null) return { preferences: defaults(build) };
  try {
    const p: unknown = JSON.parse(raw);
    if (!p || typeof p !== 'object' || !('version' in p) || p.version !== 1 ||
      !('targetLanguage' in p) || p.targetLanguage !== build.targetLanguage ||
      !('categoryIds' in p) || !Array.isArray(p.categoryIds) || !p.categoryIds.every(c => typeof c === 'string') ||
      !('showGlosses' in p) || typeof p.showGlosses !== 'boolean' ||
      !('userLanguageMode' in p) || !p.userLanguageMode || typeof p.userLanguageMode !== 'object') throw new Error('Unreadable preferences');
    const categoryIds = p.categoryIds;
    const mode = p.userLanguageMode;
    if (!('kind' in mode) || (mode.kind !== 'device' && mode.kind !== 'explicit') ||
      (mode.kind === 'explicit' && (!('locale' in mode) || typeof mode.locale !== 'string'))) throw new Error('Unreadable language mode');
    let userLanguageMode: Preferences['userLanguageMode'] = { kind: 'device' };
    let unavailable = false;
    if (mode.kind === 'explicit' && 'locale' in mode && typeof mode.locale === 'string') {
      unavailable = !build.availableUserLanguages.includes(mode.locale);
      userLanguageMode = { kind: 'explicit', locale: unavailable ? 'en' : mode.locale };
    }
    const profile = 'profileId' in p ? p.profileId : undefined;
    return { preferences: { ...defaults(build),
      profileId: build.profiles.find(v => v.id === profile)?.id ?? build.defaults.profileId,
      categoryIds: build.categories.filter(c => categoryIds.includes(c.id)).map(c => c.id),
      showGlosses: p.showGlosses,
      userLanguageMode,
    }, notice: unavailable ? 'languageReset' : undefined };
  } catch { return { preferences: defaults(build), notice: 'preferencesReset' }; }
}
