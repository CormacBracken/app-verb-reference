import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bundledData } from '../src/linguistic/index.ts';
import { groupCells } from '../src/application/index.ts';
import { defaults } from '../src/application/preferences.ts';

test('production bundle loads complete imported tables in source frequency order offline', async () => {
  assert.deepEqual(bundledData.catalogue.map(e => e.infinitive), ['tener', 'hacer', 'hablar', 'vivir', 'comer']);
  assert.equal(bundledData.build.requiredUses.length, 279);
  for (const item of bundledData.catalogue) {
    const { detail, content } = await bundledData.loadEntry(item.id, 'en');
    assert.equal(detail.entryId, item.id);
    assert.equal(content.entryId, item.id);
    assert.equal(detail.cells.length, 279);
    for (const use of bundledData.build.requiredUses) {
      const cell = detail.cells.find(c => c.useId === use.useId);
      assert.ok(cell);
      const meaning = content.cells[cell.id];
      assert.ok(meaning);
      if (cell.realization.kind === 'forms') assert.ok(meaning.glosses.length);
      else assert.ok(meaning.absenceExplanation);
    }
  }
  await assert.rejects(bundledData.loadEntry('es:missing', 'en'));
  await assert.rejects(bundledData.loadEntry('es:entry-09734', 'fr'));
});

test('bundled irregular forms, regional commands, alternatives and rare categories retain English meanings', async () => {
  const { detail, content } = await bundledData.loadEntry('es:entry-09734', 'en');
  function check(category: string, subject: string, forms: string[], gloss: string) {
    const cell = detail.cells.find(c => c.categoryId === category && c.subjectId === subject);
    assert.ok(cell);
    assert.deepEqual(cell.realization, { kind: 'forms', alternatives: forms });
    assert.ok(content.cells[cell.id]?.glosses.some(g => g.includes(gloss)));
  }
  check('es:present', 'es:yo', ['tengo'], 'I have');
  check('es:present', 'es:vos', ['tenés'], 'have');
  check('es:affirmative-command', 'es:vos', ['tené'], 'have');
  check('es:imperfect-subjunctive', 'es:nosotros', ['tuviéramos', 'tuviésemos'], 'had');
  check('es:future-subjunctive', 'es:yo', ['tuviere'], 'rare');
  const european = groupCells(detail.cells, content, { ...defaults(bundledData.build), categoryIds: ['es:present'], profileId: 'es:european' });
  const american = groupCells(detail.cells, content, { ...defaults(bundledData.build), categoryIds: ['es:present'], profileId: 'es:latin-american' });
  assert.ok(european.some(g => g.alternatives.includes('tenéis')));
  assert.ok(american.some(g => g.alternatives.includes('tenés')));
  assert.ok(!american.some(g => g.cells.some(c => c.subjectId === 'es:vosotros')));
});

test('bundled glosses retain hortatives, stative possession and genuine impersonal weather usage', async () => {
  for (const item of bundledData.catalogue) {
    const { detail, content } = await bundledData.loadEntry(item.id, 'en');
    for (const cell of detail.cells.filter(c => c.subjectId === 'es:nosotros' && c.categoryId === 'es:negative-command')) {
      assert.ok(content.cells[cell.id]?.glosses[0]?.startsWith('let us not '));
    }
  }
  const tener = await bundledData.loadEntry('es:entry-09734', 'en');
  const habitual = tener.detail.cells.find(c => c.categoryId === 'es:imperfect' && c.subjectId === 'es:yo');
  assert.ok(habitual);
  assert.deepEqual(tener.content.cells[habitual.id]?.glosses, ['I used to have']);
  const hacer = await bundledData.loadEntry('es:entry-05700', 'en');
  const weather = hacer.detail.cells.find(c => c.categoryId === 'es:present' && c.subjectId === undefined);
  assert.ok(weather);
  assert.deepEqual(weather.realization, { kind: 'forms', alternatives: ['hace'] });
  assert.deepEqual(hacer.content.cells[weather.id]?.glosses, ['it is … (weather)']);
});

test('bundled subjectless hacer glosses identify weather usage without inventing a complement', async () => {
  const { detail, content } = await bundledData.loadEntry('es:entry-05700', 'en');
  const weather = detail.cells.filter(c => !c.subjectId && !['es:infinitive', 'es:gerund', 'es:participle', 'es:compound-infinitive', 'es:compound-gerund'].includes(c.categoryId));
  assert.equal(weather.length, 16);
  for (const cell of weather) {
    assert.equal(cell.realization.kind, 'forms');
    for (const gloss of content.cells[cell.id]!.glosses) assert.ok(gloss.includes('(weather)'));
  }
});
