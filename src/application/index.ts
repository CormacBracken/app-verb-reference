import type { Cell, ContentPack, Id, LinguisticData } from '../linguistic/contracts.ts';
import type { LocalizedText, TextKey } from '../text/index.ts';
import { recoverPreferences, resolveLanguage } from './preferences.ts';
import type { DeviceAdapter, Preferences } from './preferences.ts';
export type { DeviceAdapter, Preferences } from './preferences.ts';
export interface DisplayGroup {
  categoryId: Id;
  cells: readonly Cell[];
  alternatives: readonly string[];
  glossesByCell: Readonly<Record<Id, readonly string[]>>;
  absenceExplanation?: string;
}
const sameAlternatives = (left: readonly string[], right: readonly string[]) =>
  left.length === right.length && left.every((alternative, index) => alternative === right[index]);
const sameUse = (left: Cell, right: Cell) => left.useId === right.useId;
export function groupCells(cells: readonly Cell[], content: ContentPack, preferences: Preferences): DisplayGroup[] {
  const selected = cells.filter(cell =>
    preferences.categoryIds.includes(cell.categoryId) && (!cell.profileId || cell.profileId === preferences.profileId));
  const absences = selected.filter(cell => cell.realization.kind === 'absence' &&
    Boolean(content.cells[cell.id]?.absenceExplanation?.trim()));
  const groups: DisplayGroup[] = [];
  for (const cell of selected) {
    const meanings = content.cells[cell.id];
    if (cell.realization.kind === 'absence') {
      const absenceExplanation = meanings?.absenceExplanation?.trim();
      if (absenceExplanation) groups.push({ categoryId: cell.categoryId, cells: [cell], alternatives: [], glossesByCell: {}, absenceExplanation });
      continue;
    }
    if (absences.some(absence => sameUse(cell, absence))) continue;
    const alternatives = cell.realization.alternatives.filter(alternative => alternative.trim().length > 0);
    if (alternatives.length === 0) continue;
    const glosses = meanings?.glosses.filter(gloss => gloss.trim().length > 0) ?? [];
    const group = groups.find(g => !g.absenceExplanation && g.categoryId === cell.categoryId && sameAlternatives(g.alternatives, alternatives));
    if (group) {
      group.cells = [...group.cells, cell];
      group.glossesByCell = { ...group.glossesByCell, [cell.id]: glosses };
    } else groups.push({ categoryId: cell.categoryId, cells: [cell], alternatives, glossesByCell: { [cell.id]: glosses } });
  }
  return groups;
}
const fold = (value: string) => value.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
export async function createApplication(data: LinguisticData, device: DeviceAdapter, text: LocalizedText) {
  const key = `verb-reference:${data.build.targetLanguage}:preferences`;
  let raw: string | null;
  try { raw = await device.readPreferences(key); } catch { raw = ''; }
  const recovered = recoverPreferences(raw, data.build);
  let preferences = recovered.preferences;
  let notice: TextKey | undefined = recovered.notice;
  let query = '';
  let expandedId: Id | undefined;
  let revision = 0;
  let groups: DisplayGroup[] = [];
  let status: 'idle' | 'loading' | 'ready' | 'error' = 'idle';
  const listeners = new Set<() => void>();
  const emit = () => listeners.forEach(listener => listener());
  const language = () => resolveLanguage(preferences, data.build, device.locales());
  let writes = Promise.resolve();
  function persist() {
    const value = JSON.stringify(preferences);
    writes = writes.then(() => device.writePreferences(key, value)).catch(() => { notice = 'saveFailed'; emit(); });
    return writes;
  }
  if (recovered.notice) await persist();
  return {
    snapshot: () => ({ preferences, query, expandedId, groups, status, userLanguage: language(),
      notice: notice ? text.get(notice, language()) : undefined,
      entries: data.catalogue.filter(entry => fold(entry.infinitive).includes(fold(query.trim()))) }),
    subscribe(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener); }; },
    setQuery(value: string) {
      query = value;
      const current = data.catalogue.find(entry => entry.id === expandedId);
      if (!current || !fold(current.infinitive).includes(fold(query.trim()))) {
        expandedId = undefined; revision++; groups = []; status = 'idle';
      }
      emit();
    },
    async toggleEntry(entryId: Id) {
      const request = ++revision;
      groups = [];
      if (expandedId === entryId) { expandedId = undefined; status = 'idle'; emit(); return; }
      expandedId = entryId; status = 'loading'; emit();
      try {
        const entry = await data.loadEntry(entryId, language());
        if (request !== revision) return;
        groups = groupCells(entry.detail.cells, entry.content, preferences); status = 'ready';
      } catch { if (request !== revision) return; status = 'error'; }
      emit();
    },
    async savePreferences(next: Preferences) {
      const result = recoverPreferences(JSON.stringify(next), data.build);
      preferences = result.preferences; notice = result.notice;
      const current = expandedId;
      const request = ++revision; groups = []; status = current ? 'loading' : 'idle'; emit();
      const saved = persist();
      if (current) {
        try {
          const entry = await data.loadEntry(current, language());
          if (request === revision) { groups = groupCells(entry.detail.cells, entry.content, preferences); status = 'ready'; emit(); }
        } catch { if (request === revision) { status = 'error'; emit(); } }
      }
      await saved;
    },
  };
}
export type Application = Awaited<ReturnType<typeof createApplication>>;
