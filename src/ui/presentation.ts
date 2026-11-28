import type { DisplayGroup } from '../application/index.ts';
import type { BuildDefinition, Id } from '../linguistic/contracts.ts';
import { localizedText } from '../text/index.ts';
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
const displaySubject = (label: string | undefined, subjectId: Id | undefined, formalSingular: string) =>
  label && subjectId === 'es:usted' ? `${label} · ${formalSingular}` : label;
export function groupPresentation(group: DisplayGroup, subjects: BuildDefinition['subjects'],
  formalSingular = localizedText.get('formalSingular', 'en')): { subject: string; details: DetailLine[] } {
  const labels = group.cells.map(cell => displaySubject(subjectLabel(subjects, cell.subjectId), cell.subjectId, formalSingular));
  const subject = [...new Set(labels.filter((label): label is string => Boolean(label)))].join(' · ');
  if (group.absenceExplanation) {
    return { subject, details: [{ key: group.cells[0]?.id ?? 'absence', text: group.absenceExplanation }] };
  }
  const incomplete = group.cells.length > 1 && group.cells.some(cell => !group.glossesByCell[cell.id]?.length);
  const details = group.cells.flatMap((cell, index) => {
    const glosses = group.glossesByCell[cell.id]?.join(' · ');
    const text = glosses && incomplete && labels[index] ? `${labels[index]}: ${glosses}` : glosses ?? '';
    return text ? [{ key: cell.id, text }] : [];
  });
  return { subject, details };
}

const tints: Record<string, readonly [string, string]> = {
  present: ['#eef5e8', '#52793b'], preterite: ['#fbe9e6', '#ac4843'],
  imperfect: ['#f9eded', '#a85a66'], future: ['#e8f1fc', '#376aa0'],
  conditional: ['#edf0fa', '#586da3'], 'present-perfect': ['#f8ebe2', '#a45f36'],
  pluperfect: ['#f4e7e2', '#96544b'], 'future-perfect': ['#e4f0f6', '#33768c'],
  'conditional-perfect': ['#ebedf8', '#6269a2'], 'preterite-anterior': ['#f7e3e0', '#a43d38'],
  'present-subjunctive': ['#e8f4ed', '#3e7b62'], 'imperfect-subjunctive': ['#f5e7ed', '#a34b70'],
  'present-perfect-subjunctive': ['#f6e8df', '#a56543'], 'pluperfect-subjunctive': ['#f3e5e9', '#9b5262'],
  'future-subjunctive': ['#e5eef9', '#47749b'], 'future-perfect-subjunctive': ['#e5eaf7', '#5467a0'],
  'affirmative-command': ['#f7f0db', '#9c7622'], 'negative-command': ['#f7f0db', '#9c7622'],
  infinitive: ['#f1edf7', '#7a6197'], gerund: ['#f1edf7', '#7a6197'], participle: ['#f1edf7', '#7a6197'],
  'compound-infinitive': ['#efebf4', '#7c6695'], 'compound-gerund': ['#efebf4', '#7c6695'],
};
export function categoryTint(headingKey: string): readonly [string, string] {
  return tints[headingKey] ?? ['#eef5e8', '#52793b'];
}
