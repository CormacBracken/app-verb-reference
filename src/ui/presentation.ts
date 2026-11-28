import type { DisplayGroup } from '../application/index.ts';
import type { BuildDefinition, Id } from '../linguistic/contracts.ts';
export interface DetailLine {
  key: string;
  text: string;
}
export type FormsEmptyState = 'none' | 'selection-empty' | 'no-forms';
export function formsEmptyState(
  status: 'idle' | 'loading' | 'ready' | 'error',
  groupCount: number,
  categoryCount: number,
): FormsEmptyState {
  if (status !== 'ready' || groupCount > 0) return 'none';
  return categoryCount === 0 ? 'selection-empty' : 'no-forms';
}
const subjectLabel = (subjects: BuildDefinition['subjects'], subjectId: Id | undefined) =>
  subjects.find(subject => subject.id === subjectId)?.label;
const withSubject = (subject: string | undefined, detail: string) =>
  [subject, detail].filter(Boolean).join(': ');
export function groupDetailLines(group: DisplayGroup, subjects: BuildDefinition['subjects'], showGlosses: boolean): DetailLine[] {
  if (group.absenceExplanation) {
    const subject = group.cells.map(cell => subjectLabel(subjects, cell.subjectId)).filter(Boolean).join(' / ');
    return [{ key: group.cells[0]?.id ?? 'absence', text: withSubject(subject, group.absenceExplanation) }];
  }
  return group.cells.flatMap(cell => {
    const glosses = showGlosses ? group.glossesByCell[cell.id]?.join(' · ') : '';
    const text = withSubject(subjectLabel(subjects, cell.subjectId), glosses ?? '');
    return text ? [{ key: cell.id, text }] : [];
  });
}
