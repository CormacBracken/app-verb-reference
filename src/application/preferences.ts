import type { BuildDefinition, Id } from '../linguistic/contracts.ts';
import type { TextKey } from '../text/index.ts';
export interface Preferences {
  version: 1;
  targetLanguage: string;
  profileId?: Id;
  categoryIds: readonly Id[];
  presetId: Id;
  showGlosses: boolean;
  userLanguageMode: { kind: 'device' } | { kind: 'explicit'; locale: string };
}
export interface DeviceAdapter {
  readPreferences(key: string): Promise<string | null>;
  writePreferences(key: string, value: string): Promise<void>;
  locales(): readonly string[];
}
const sameIds = (left: readonly Id[], right: readonly Id[]) =>
  left.length === right.length && left.every(id => right.includes(id));
export function customTensePresetId(build: BuildDefinition): Id {
  return `${build.targetLanguage}:custom` as Id;
}
export function deriveTensePresetId(build: BuildDefinition, categoryIds: readonly Id[]): Id {
  return build.presets.find(preset => sameIds(preset.categoryIds, categoryIds))?.id ?? customTensePresetId(build);
}
export function selectedTensePresetId(preferences: Preferences): Id {
  return preferences.presetId;
}
export function defaults(build: BuildDefinition): Preferences {
  const categoryIds = [...build.defaults.categoryIds];
  return { version: 1, targetLanguage: build.targetLanguage, profileId: build.defaults.profileId,
    categoryIds, presetId: deriveTensePresetId(build, categoryIds), showGlosses: true, userLanguageMode: { kind: 'device' } };
}
export function chooseTensePreset(preferences: Preferences, preset: BuildDefinition['presets'][number]): Preferences {
  return { ...preferences, categoryIds: [...preset.categoryIds], presetId: preset.id };
}
export function chooseCustomTensePreset(build: BuildDefinition, preferences: Preferences): Preferences {
  return { ...preferences, presetId: customTensePresetId(build) };
}
export function toggleTenseCategory(build: BuildDefinition, preferences: Preferences, categoryId: Id): Preferences {
  const selected = new Set(preferences.categoryIds);
  if (selected.has(categoryId)) selected.delete(categoryId);
  else selected.add(categoryId);
  return { ...preferences, presetId: customTensePresetId(build),
    categoryIds: build.categories.filter(category => selected.has(category.id)).map(category => category.id) };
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
    const storedCategoryIds = p.categoryIds;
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
    const categoryIds = build.categories.filter(category => storedCategoryIds.includes(category.id)).map(category => category.id);
    const customPresetId = customTensePresetId(build);
    const storedPresetId = 'presetId' in p && typeof p.presetId === 'string' ? p.presetId : undefined;
    const storedPreset = build.presets.find(preset => preset.id === storedPresetId);
    let presetId = deriveTensePresetId(build, categoryIds);
    if (storedPresetId === customPresetId) presetId = customPresetId;
    else if (storedPreset) presetId = sameIds(storedPreset.categoryIds, categoryIds) ? storedPreset.id : customPresetId;
    return { preferences: { ...defaults(build),
      profileId: build.profiles.find(v => v.id === profile)?.id ?? build.defaults.profileId,
      categoryIds,
      presetId,
      showGlosses: p.showGlosses,
      userLanguageMode,
    }, notice: unavailable ? 'languageReset' : undefined };
  } catch { return { preferences: defaults(build), notice: 'preferencesReset' }; }
}
