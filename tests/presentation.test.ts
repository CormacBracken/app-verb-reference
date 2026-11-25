import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fixtureData } from '../src/linguistic/fixture/index.ts';
import { groupCells, type DisplayGroup } from '../src/application/index.ts';
import { defaults } from '../src/application/preferences.ts';
import { groupDetailLines } from '../src/ui/presentation.ts';
test('absence details retain their subject label and omit it when subjectless', async () => {
  const { detail, content } = await fixtureData.loadEntry('es:llover', 'en');
  const groups = groupCells(detail.cells, content, {
    ...defaults(fixtureData.build),
    categoryIds: ['es:present'],
  });
  const absence = groups.find(group => group.absenceExplanation && group.cells[0]?.subjectId === 'es:yo');
  assert.ok(absence);
  assert.deepEqual(groupDetailLines(absence, fixtureData.build.subjects, false), [
    { key: 'es:llover-1', text: 'yo: Not used in this impersonal weather sense.' },
  ]);

  const subjectless: DisplayGroup = {
    ...absence,
    cells: [{ ...absence.cells[0]!, subjectId: undefined }],
  };
  assert.deepEqual(groupDetailLines(subjectless, fixtureData.build.subjects, false), [
    { key: 'es:llover-1', text: 'Not used in this impersonal weather sense.' },
  ]);
});
