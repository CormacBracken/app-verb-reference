/** Stable opaque IDs: callers must never derive identity from labels or forms. */
export type Id = `${string}:${string}`;
export interface BuildDefinition {
  schemaVersion: 1;
  contentVersion: string;
  targetLanguage: string;
  fixture: boolean;
  categories: readonly { id: Id; headingKey: string }[];
  subjects: readonly { id: Id; label: string }[];
  profiles: readonly { id: Id; headingKey: string }[];
  /** Required uses are independent of whichever cells happen to be present. */
  requiredUses: readonly { categoryId: Id; profileId?: Id; subjectId?: Id; useId: Id }[];
  presets: readonly { id: Id; categoryIds: readonly Id[] }[];
  availableUserLanguages: readonly string[];
  defaults: { profileId?: Id; categoryIds: readonly Id[]; userLanguage: string };
}
export interface CatalogueEntry {
  id: Id;
  infinitive: string;
  /** Optional short learner meaning; never a verification status. */
  shortMeaning?: string;
  /** Catalogue order is authoritative; fixture ranks are illustrative. */
  source: { snapshot: string; lemma: string };
}
export interface Cell {
  id: Id;
  useId: Id;
  categoryId: Id;
  profileId?: Id;
  subjectId?: Id;
  realization: { kind: 'forms'; alternatives: readonly string[] } | { kind: 'absence' };
}
export interface VerbDetail { schemaVersion: 1; entryId: Id; cells: readonly Cell[] }
export interface ContentPack {
  schemaVersion: 1;
  entryId: Id;
  userLanguage: string;
  cells: Readonly<Record<Id, { glosses: readonly string[]; absenceExplanation?: string }>>;
}
/** Internal marker only; never a learner-facing verification label. */
export interface EntryProvenance {
  kind: string;
  origin: 'source' | 'generated';
  inferred: boolean;
  preserved: boolean;
  sourceId?: string;
  sourceVersion?: string;
}
/** Build-validated offline record shared by every loader. */
export interface LoadedVerbRecord { detail: VerbDetail; content: ContentPack; provenance?: EntryProvenance }
export interface LinguisticData {
  readonly build: BuildDefinition;
  readonly catalogue: readonly CatalogueEntry[];
  /** Offline async lookup. Missing IDs/loading failures reject, never mean absence. */
  loadEntry(entryId: Id, userLanguage: string): Promise<LoadedVerbRecord>;
}
