import { Asset } from 'expo-asset';
import { readAsStringAsync } from 'expo-file-system/legacy';
import { createLinguisticData } from '../linguistic/index.ts';
import type { CompactChunk } from '../linguistic/compact.ts';
import { build, catalogue } from '../linguistic/production/metadata.js';
import { chunkModules } from '../linguistic/production/chunkModules.js';
import chunkIndex from '../linguistic/production/chunkIndex.json' with { type: 'json' };

async function readChunk(index: number): Promise<CompactChunk> {
  const moduleId = chunkModules[index];
  if (moduleId === undefined) throw new Error('Bundled corpus chunk is missing');
  const asset = Asset.fromModule(moduleId);
  await asset.downloadAsync();
  const uri = asset.localUri ?? asset.uri;
  if (!uri) throw new Error('Bundled corpus chunk has no local URI');
  return JSON.parse(await readAsStringAsync(uri)) as CompactChunk;
}

/** Full-inventory offline corpus packaged as compact on-demand assets. */
export const bundledData = createLinguisticData({
  build,
  catalogue,
  chunkIndex,
  readChunk,
});
