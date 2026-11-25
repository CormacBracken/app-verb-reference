import type { LinguisticData } from './contracts.ts';
import { build, catalogue } from './production/metadata.js';
import { loaders as productionLoaders } from './production/loaders.js';

/** Partial development corpus, bundled offline from preserved reviewed production content. */
export const bundledData: LinguisticData = {
  build,
  catalogue,
  async loadEntry(entryId, userLanguage) {
    const load = productionLoaders[entryId];
    if (!load || userLanguage !== 'en') throw new Error('Bundled entry or language unavailable');
    const { default: entry } = await load();
    return entry;
  },
};
