import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fixtureData } from '../src/linguistic/fixture/index.ts';
import { groupCells, type DisplayGroup } from '../src/application/index.ts';
import { defaults } from '../src/application/preferences.ts';
import { categoryTint, groupPresentation } from '../src/ui/presentation.ts';
test('absence details retain their subject label and omit it when subjectless', async () => {
  const { detail, content } = await fixtureData.loadEntry('es:llover', 'en');
  const groups = groupCells(detail.cells, content, {
    ...defaults(fixtureData.build),
    categoryIds: ['es:present'],
  });
  const absence = groups.find(group => group.absenceExplanation && group.cells[0]?.subjectId === 'es:yo');
  assert.ok(absence);
  assert.deepEqual(groupPresentation(absence, fixtureData.build.subjects), { subject: 'yo', details: [
    { key: 'es:llover-1', text: 'Not used in this impersonal weather sense.' },
  ] });

  const subjectless: DisplayGroup = {
    ...absence,
    cells: [{ ...absence.cells[0]!, subjectId: undefined }],
  };
  assert.deepEqual(groupPresentation(subjectless, fixtureData.build.subjects), { subject: '', details: [
    { key: 'es:llover-1', text: 'Not used in this impersonal weather sense.' },
  ] });
});
test('shared forms keep subject-specific glosses and use the tense palette', async () => {
  const { detail, content } = await fixtureData.loadEntry('es:hablar', 'en');
  const groups = groupCells(detail.cells, content, defaults(fixtureData.build));
  const shared = groups.find(group => group.alternatives[0] === 'habla');
  assert.ok(shared);
  assert.deepEqual(groupPresentation(shared, fixtureData.build.subjects), {
    subject: 'él / ella · usted · formal singular', details: [
      { key: 'es:hablar-3', text: 'he speaks · she speaks' },
      { key: 'es:hablar-4', text: 'you speak' },
    ],
  });
  const partial = { ...shared, glossesByCell: { [shared.cells[0]!.id]: ['he speaks'] } };
  assert.deepEqual(groupPresentation(partial, fixtureData.build.subjects).details,
    [{ key: shared.cells[0]!.id, text: 'él / ella: he speaks' }]);
  assert.deepEqual(categoryTint('present'), ['#eef5e8', '#52793b']);
  assert.deepEqual(categoryTint('preterite'), ['#fbe9e6', '#ac4843']);
});
