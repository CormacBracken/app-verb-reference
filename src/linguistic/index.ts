import type { BuildDefinition, CatalogueEntry, Id, LinguisticData } from './contracts.ts';
import { decodeCompactEntry, type CompactChunk } from './compact.ts';

export interface CorpusSource {
  readonly build: BuildDefinition;
  readonly catalogue: readonly CatalogueEntry[];
  readonly chunkIndex: Readonly<Record<string, number>>;
  readChunk(index: number): Promise<CompactChunk>;
}

const CHUNK_CACHE_LIMIT = 4;

/** Assemble the async offline lookup contract from compact bundled chunks. */
export function createLinguisticData(source: CorpusSource): LinguisticData {
  const chunks = new Map<number, Promise<CompactChunk>>();
  return {
    build: source.build,
    catalogue: source.catalogue,
    async loadEntry(entryId: Id, userLanguage: string) {
      const index = source.chunkIndex[entryId];
      if (index === undefined || userLanguage !== 'en') {
        throw new Error('Bundled entry or language unavailable');
      }
      let pending = chunks.get(index);
      if (pending) {
        chunks.delete(index);
      } else {
        pending = source.readChunk(index);
        pending.catch(() => { if (chunks.get(index) === pending) chunks.delete(index); });
      }
      chunks.set(index, pending);
      while (chunks.size > CHUNK_CACHE_LIMIT) {
        const oldest = chunks.keys().next().value;
        if (oldest === undefined || oldest === index) break;
        chunks.delete(oldest);
      }
      const chunk = await pending;
      const compact = chunk.entries[entryId];
      if (!compact) throw new Error('Bundled entry unavailable');
      return decodeCompactEntry(entryId, compact, source.build);
    },
  };
}
