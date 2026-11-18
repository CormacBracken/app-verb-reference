import build from './fixture/build.json' with { type: 'json' };
import catalogue from './fixture/catalogue.json' with { type: 'json' };
import type { BuildDefinition, CatalogueEntry, ContentPack, LinguisticData, VerbDetail } from './contracts.ts';
// These assertions cross the packaged-JSON seam. Validation belongs to build tooling.
const loaders = {
  'es:hablar': () => import('./fixture/hablar.ts'),
  'es:llover': () => import('./fixture/llover.ts'),
};
export const fixtureData: LinguisticData = {
  build: build as BuildDefinition,
  catalogue: catalogue as CatalogueEntry[],
  async loadEntry(entryId, userLanguage) {
    const load = loaders[entryId as keyof typeof loaders];
    if (!load || userLanguage !== 'en') throw new Error('Bundled entry or language unavailable');
    const { default: entry } = await load();
    return { detail: entry.detail as VerbDetail, content: entry.content as ContentPack };
  },
};
