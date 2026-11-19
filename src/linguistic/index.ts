import type { BuildDefinition, CatalogueEntry, ContentPack, LinguisticData, VerbDetail } from './contracts.ts';
import productionBuild from './production/build.json' with { type: 'json' };
import productionCatalogue from './production/catalogue.json' with { type: 'json' };
import { loaders as productionLoaders } from './production/loaders.ts';

/** Partial development corpus, bundled offline from reviewed production inputs. */
export const bundledData: LinguisticData = {
  build: productionBuild as BuildDefinition,
  catalogue: productionCatalogue as CatalogueEntry[],
  async loadEntry(entryId, userLanguage) {
    const load = productionLoaders[entryId as keyof typeof productionLoaders];
    if (!load || userLanguage !== 'en') throw new Error('Bundled entry or language unavailable');
    const { default: entry } = await load();
    return { detail: entry.detail as VerbDetail, content: entry.content as ContentPack };
  },
};
