const english = {
  title: 'Verb Reference', fixture: 'Development fixture · illustrative, unverified content',
  corpus: 'Offline development corpus · broad coverage, not exhaustive linguistic review',
  settings: 'Display settings', profile: 'Spanish variety', tenses: 'Tense filter',
  settingsButton: 'Settings', openSettings: 'Open settings', done: 'Done',
  commonTenses: 'Common learner', allTenses: 'All modern', customTenses: 'Custom',
  individualTenses: 'Individual tenses',
  glosses: 'English glosses',
  showGlosses: 'Show English glosses',
  search: 'Search Spanish verbs', empty: 'No matching verbs', loading: 'Loading…',
  loadError: 'Could not load this entry. Tap to close and try again.',
  present: 'Present indicative', preterite: 'Preterite', imperfect: 'Imperfect',
  future: 'Future', conditional: 'Conditional',
  'present-perfect': 'Present perfect', pluperfect: 'Pluperfect',
  'future-perfect': 'Future perfect', 'conditional-perfect': 'Conditional perfect',
  'preterite-anterior': 'Preterite anterior',
  'present-subjunctive': 'Present subjunctive',
  'imperfect-subjunctive': 'Imperfect subjunctive',
  'present-perfect-subjunctive': 'Present perfect subjunctive',
  'pluperfect-subjunctive': 'Pluperfect subjunctive',
  'future-subjunctive': 'Future subjunctive',
  'future-perfect-subjunctive': 'Future perfect subjunctive',
  'affirmative-command': 'Affirmative command', 'negative-command': 'Negative command',
  infinitive: 'Infinitive', gerund: 'Gerund', participle: 'Participle',
  'compound-infinitive': 'Compound infinitive', 'compound-gerund': 'Compound gerund',
  european: 'European Spanish', latinAmerican: 'Latin American Spanish · Rioplatense',
  latinAmericanNote: 'Latin American here uses vos, Rioplatense commands and tuteante present subjunctive; it does not represent every Latin American variety.',
  noCategories: 'No categories selected',
  noFormsSelected: 'No verb forms selected',
  noFormsSelectedHint: 'Choose at least one tense in settings to see verb forms.',
  chooseTenses: 'Choose tenses',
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
