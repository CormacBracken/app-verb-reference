import type {
  BuildDefinition,
  Cell,
  ContentPack,
  EntryProvenance,
  Id,
  LoadedVerbRecord,
} from './contracts.ts';

/** Build-time compact record; shared strings stay in one chunk asset. */
export interface CompactEntry {
  f?: Readonly<Record<string, readonly string[]>>;
  a?: readonly number[];
  g?: Readonly<Record<string, readonly string[]>>;
  e?: Readonly<Record<string, string>>;
  p?: EntryProvenance;
}

export interface CompactChunk {
  entries: Readonly<Record<string, CompactEntry>>;
}

export function decodeCompactEntry(
  identity: Id,
  compact: CompactEntry,
  build: BuildDefinition,
): LoadedVerbRecord {
  const forms = compact.f ?? {};
  const glosses = compact.g ?? {};
  const explanations = compact.e ?? {};
  const absences = new Set(compact.a ?? []);
  const cells: Cell[] = [];
  const contentCells: Record<Id, ContentPack['cells'][Id]> = {};
  build.requiredUses.forEach((use, position) => {
    const key = String(position);
    const alternatives = forms[key];
    if (!alternatives && !absences.has(position)) return;
    const cellId = `${identity}-cell-${use.useId.split('-').pop()}` as Id;
    const cell: Cell = {
      ...use,
      id: cellId,
      realization: alternatives
        ? { kind: 'forms', alternatives }
        : { kind: 'absence' },
    };
    const meaning: { glosses: readonly string[]; absenceExplanation?: string } = {
      glosses: glosses[key] ?? [],
    };
    const explanation = explanations[key];
    if (explanation) meaning.absenceExplanation = explanation;
    cells.push(cell);
    contentCells[cellId] = meaning;
  });
  return {
    detail: { schemaVersion: 1, entryId: identity, cells },
    content: { schemaVersion: 1, entryId: identity, userLanguage: 'en', cells: contentCells },
    provenance: compact.p,
  };
}
