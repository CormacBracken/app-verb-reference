const english = {
  title: 'Verb Reference', fixture: 'Development fixture · illustrative, unverified content',
  search: 'Search Spanish verbs', empty: 'No matching verbs', loading: 'Loading…',
  loadError: 'Could not load this entry. Tap to close and try again.',
  present: 'Present indicative', imperfectSubjunctive: 'Imperfect subjunctive',
  infinitive: 'Infinitive', european: 'European Spanish', latinAmerican: 'Latin American Spanish',
  noCategories: 'No categories selected',
  noForms: 'No forms available for this selection',
  preferencesReset: 'Settings could not be read and were reset.',
  languageReset: 'Your saved language is unavailable. English is now selected.',
  saveFailed: 'Settings apply for this session but may not survive relaunch.',
};
export type TextKey = keyof typeof english;
export interface LocalizedText { get(key: TextKey, userLanguage: string): string }
export const localizedText: LocalizedText = {
  get(key, userLanguage) {
    if (userLanguage !== 'en') throw new Error('Unavailable UI language');
    return english[key];
  },
};
