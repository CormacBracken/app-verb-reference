import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createLinguisticData } from '../src/linguistic/index.ts';
import type { CompactChunk } from '../src/linguistic/compact.ts';
import { build, catalogue } from '../src/linguistic/production/metadata.js';
import chunkIndex from '../src/linguistic/production/chunkIndex.json' with { type: 'json' };
import { createApplication, groupCells } from '../src/application/index.ts';
import { defaults, type DeviceAdapter } from '../src/application/preferences.ts';
import { localizedText } from '../src/text/index.ts';
import { formsEmptyState, groupPresentation } from '../src/ui/presentation.ts';
import type { Id, LinguisticData, LoadedVerbRecord } from '../src/linguistic/contracts.ts';

const bundledData = createLinguisticData({
  build,
  catalogue,
  chunkIndex,
  async readChunk(index) {
    const path = new URL(
      `../src/linguistic/production/chunks/corpus-${String(index).padStart(3, '0')}.vdata`,
      import.meta.url,
    );
    return JSON.parse(readFileSync(path, 'utf8')) as CompactChunk;
  },
});

function memoryDevice(): DeviceAdapter {
  return { async readPreferences() { return null; }, async writePreferences() {}, locales: () => ['en-GB'] };
}

test('ir presents concise meanings and distinct glosses for shared forms', async () => {
  const app = await createApplication(bundledData, memoryDevice(), localizedText);
  app.setQuery('IR');
  assert.equal(app.snapshot().entries.find(entry => entry.infinitive === 'ir')?.shortMeaning, 'to go');
  await app.toggleEntry('es:entry-06269');
  const groups = app.snapshot().groups;
  const voy = groups.find(group => group.categoryId === 'es:present' && group.alternatives.includes('voy'));
  assert.ok(voy);
  assert.deepEqual(groupPresentation(voy, bundledData.build.subjects).details.map(line => line.text), ['I go']);
  const va = groups.find(group => group.categoryId === 'es:present' && group.alternatives.includes('va'));
  assert.ok(va);
  const presentation = groupPresentation(va, bundledData.build.subjects);
  assert.equal(presentation.subject, 'él / ella · usted · formal singular');
  assert.deepEqual(presentation.details.map(line => line.text), ['he/she goes', 'you go']);
});

test('haber has auxiliary glosses and removed inferred entries are absent', async () => {
  const haber = bundledData.catalogue.find(entry => entry.infinitive === 'haber');
  assert.ok(haber);
  assert.equal(haber.shortMeaning, 'to have (auxiliary)');
  const { detail, content } = await bundledData.loadEntry(haber.id, 'en');
  const present = detail.cells.find(cell => cell.categoryId === 'es:present' &&
    cell.subjectId === 'es:yo' && cell.profileId === 'es:european');
  assert.ok(present);
  assert.deepEqual(content.cells[present.id]?.glosses, ['I have']);
  for (const name of ['distrinar', 'paramitigar', 'autoheredar', 'anser']) {
    assert.ok(!bundledData.catalogue.some(entry => entry.infinitive === name));
  }
});

test('application search and selection expose preserved entries with internal provenance', async () => {
  const loaded: LoadedVerbRecord[] = [];
  const data: LinguisticData = { ...bundledData,
    async loadEntry(id, language) {
      const entry = await bundledData.loadEntry(id, language);
      loaded.push(entry);
      return entry;
    } };
  const app = await createApplication(data, memoryDevice(), localizedText);
  assert.deepEqual(app.snapshot().entries.slice(0, 5).map(entry => entry.infinitive),
    ['ser', 'tener', 'estar', 'poder', 'hacer']);
  app.setQuery('ARREPENT');
  assert.deepEqual(app.snapshot().entries.map(entry => entry.id), ['es:entry-00879']);
  await app.toggleEntry('es:entry-00879');
  const state = app.snapshot();
  assert.equal(state.status, 'ready');
  assert.equal(state.expandedId, 'es:entry-00879');
  const present = state.groups.find(group => group.alternatives.includes('me arrepiento'));
  assert.ok(present);
  assert.deepEqual(present.glossesByCell[present.cells[0]!.id], ['I repent']);
  assert.equal(loaded.length, 1);
  assert.equal(loaded[0]?.provenance?.origin, 'source');
  assert.equal(loaded[0]?.provenance?.preserved, true);
  assert.equal(loaded[0]?.provenance?.sourceId, 'conjugate-esp');
  assert.ok(!('provenance' in state));
});

test('application lookup exposes generated regular and irregular representatives without provenance labels', async () => {
  const app = await createApplication(bundledData, memoryDevice(), localizedText);
  app.setQuery('HABL');
  assert.ok(app.snapshot().entries.some(entry => entry.id === 'es:entry-05698'));
  await app.toggleEntry('es:entry-05698');
  const state = app.snapshot();
  assert.equal(state.status, 'ready');
  const first = state.groups.find(group => group.alternatives.includes('hablo'));
  assert.ok(first);
  assert.ok(first.glossesByCell[first.cells[0]!.id]?.includes('I speak'));
  assert.ok(!('provenance' in state));
  assert.ok(!/generated|draft/i.test(JSON.stringify(state)));

  const ir = await bundledData.loadEntry('es:entry-06269', 'en');
  assert.equal(ir.provenance?.origin, 'source');
  assert.equal(ir.provenance?.preserved, false);
  assert.equal(ir.provenance?.sourceId, 'conjugate-esp');
  const preterite = ir.detail.cells.find(cell =>
    cell.categoryId === 'es:preterite' && cell.subjectId === 'es:yo' && cell.profileId === 'es:european');
  assert.ok(preterite);
  assert.deepEqual(preterite.realization, { kind: 'forms', alternatives: ['fui'] });
  assert.deepEqual(ir.content.cells[preterite.id]?.glosses, ['I went']);
});

test('application lookup exposes generated pronominal forms without note-only cells or provenance labels', async () => {
  const app = await createApplication(bundledData, memoryDevice(), localizedText);
  app.setQuery('DEBATIRSE');
  assert.deepEqual(app.snapshot().entries.map(entry => entry.id), ['es:entry-02745']);
  await app.toggleEntry('es:entry-02745');
  const state = app.snapshot();
  assert.equal(state.status, 'ready');
  const present = state.groups.find(group => group.alternatives.includes('me debato'));
  assert.ok(present);
  assert.deepEqual(present.glossesByCell[present.cells[0]!.id],
    ['I struggle in making a decision']);
  assert.ok(state.groups.some(group => group.alternatives.includes('debatiéndose')));
  assert.ok(state.groups.every(group => !group.absenceExplanation));
  assert.ok(!('provenance' in state));
  assert.ok(!/generated|draft/i.test(JSON.stringify(state)));

  const generated = await bundledData.loadEntry('es:entry-02745', 'en');
  assert.equal(generated.provenance?.origin, 'source');
  assert.equal(generated.provenance?.preserved, false);
  assert.equal(generated.provenance?.sourceId, 'conjugate-esp');
});

test('application lookup keeps a generated form visible when its gloss is unavailable', async () => {
  const generated = await bundledData.loadEntry('es:entry-02745', 'en');
  const present = generated.detail.cells.find(cell =>
    cell.categoryId === 'es:present' && cell.subjectId === 'es:yo' &&
    cell.profileId === 'es:european');
  assert.ok(present);
  assert.deepEqual(present.realization, { kind: 'forms', alternatives: ['me debato'] });
  const withoutGloss: LinguisticData = { ...bundledData,
    async loadEntry(id, language) {
      const entry = await bundledData.loadEntry(id, language);
      if (id !== 'es:entry-02745') return entry;
      return { ...entry, content: { ...entry.content,
        cells: { ...entry.content.cells, [present.id]: { glosses: [] } } } };
    } };
  const app = await createApplication(withoutGloss, memoryDevice(), localizedText);
  app.setQuery('DEBATIRSE');
  await app.toggleEntry('es:entry-02745');
  const state = app.snapshot();
  assert.equal(state.status, 'ready');
  const group = state.groups.find(item => item.alternatives.includes('me debato'));
  assert.ok(group);
  assert.deepEqual(group.glossesByCell[present.id], []);
});

test('bundled partial records keep forms and explanations while empty selections stay explicit', async () => {
  const tener = await bundledData.loadEntry('es:entry-09734', 'en');
  const present = tener.detail.cells.find(cell => cell.categoryId === 'es:present' && cell.subjectId === 'es:yo');
  assert.ok(present);
  const groups = groupCells([present], { ...tener.content, cells: { [present.id]: { glosses: [] } } },
    { ...defaults(bundledData.build), categoryIds: ['es:present'] });
  assert.equal(groups.length, 1);
  assert.deepEqual(groups[0]?.alternatives, ['tengo']);
  assert.deepEqual(groups[0]?.glossesByCell[present.id], []);
  assert.deepEqual(groupCells([present], tener.content,
    { ...defaults(bundledData.build), categoryIds: ['es:preterite'] }), []);

  const app = await createApplication(bundledData, memoryDevice(), localizedText);
  app.setQuery('PODER');
  await app.toggleEntry('es:entry-07412');
  const state = app.snapshot();
  assert.ok(state.groups.some(group => group.alternatives.includes('puedo')));
  assert.ok(state.groups.some(group => group.alternatives.includes('–')));
  assert.ok(state.groups.every(group => group.alternatives.length > 0 || group.absenceExplanation));
  await app.savePreferences({ ...state.preferences, categoryIds: [] });
  const empty = app.snapshot();
  assert.equal(empty.status, 'ready');
  assert.deepEqual(empty.groups, []);
  assert.equal(formsEmptyState(empty.status, empty.groups.length, empty.preferences.categoryIds.length),
    'selection-empty');
  assert.equal(localizedText.get('noFormsSelected', empty.userLanguage), 'No verb forms selected');
  assert.equal(localizedText.get('noForms', empty.userLanguage), 'No forms available for this selection');
});

test('bundled display data keeps absences explained and all available forms displayable', async () => {
  const categories = bundledData.build.categories.map(category => category.id);
  for (const item of bundledData.catalogue) {
    const { detail, content } = await bundledData.loadEntry(item.id, 'en');
    for (const cell of detail.cells) {
      const meaning = content.cells[cell.id];
      assert.ok(meaning);
      if (cell.realization.kind === 'absence') assert.ok(meaning.absenceExplanation?.trim());
      else assert.ok(cell.realization.alternatives.some(alternative => alternative.trim().length > 0));
    }
    const groups = groupCells(detail.cells, content,
      { ...defaults(bundledData.build), categoryIds: categories });
    assert.ok(groups.every(group => group.alternatives.length > 0 || group.absenceExplanation));
  }
});

test('highest-frequency production adds routine and irregular tables with regional forms offline', async () => {
  const examples: [Id, string, string, string, string][] = [
    ['es:entry-09828', 'trabajo', 'trabajás', 'trabajado', 'I work'],
    ['es:entry-09018', 'salgo', 'salís', 'salido', 'I go out'],
  ];
  for (const [id, first, voseo, participle, gloss] of examples) {
    const { detail, content } = await bundledData.loadEntry(id, 'en');
    const present = detail.cells.find(c => c.categoryId === 'es:present' && c.subjectId === 'es:yo');
    assert.ok(present);
    assert.deepEqual(present.realization, { kind: 'forms', alternatives: [first] });
    assert.ok(content.cells[present.id]?.glosses.includes(gloss));
    assert.deepEqual(detail.cells.find(c => c.categoryId === 'es:present' && c.subjectId === 'es:vos')?.realization,
      { kind: 'forms', alternatives: [voseo] });
    assert.deepEqual(detail.cells.find(c => c.categoryId === 'es:participle')?.realization,
      { kind: 'forms', alternatives: [participle] });
  }
});

test('bundled poder distinguishes modal commands from impersonal possibility', async () => {
  const { detail, content } = await bundledData.loadEntry('es:entry-07412', 'en');
  const present = detail.cells.find(c => c.categoryId === 'es:present' && c.subjectId === 'es:yo');
  assert.ok(present);
  assert.deepEqual(present.realization, { kind: 'forms', alternatives: ['puedo'] });
  assert.ok(content.cells[present.id]?.glosses.includes('I can …'));
  assert.deepEqual(detail.cells.find(c => c.categoryId === 'es:present' && c.subjectId === 'es:vos')?.realization,
    { kind: 'forms', alternatives: ['podés'] });
  const command = detail.cells.find(c => c.categoryId === 'es:affirmative-command' && c.subjectId === 'es:vosotros');
  assert.ok(command);
  assert.deepEqual(command.realization, { kind: 'absence' });
  assert.match(content.cells[command.id]?.absenceExplanation ?? '', /modal.*poder/i);
  const subjectless = detail.cells.find(c => c.categoryId === 'es:present' && !c.subjectId);
  assert.ok(subjectless);
  assert.deepEqual(subjectless.realization, { kind: 'forms', alternatives: ['puede haber …'] });
  assert.ok(content.cells[subjectless.id]?.glosses.some(g => /possible.*there to be/.test(g)));
});

test('bundled ser and estar preserve scoped subjectless predicates and clitic commands', async () => {
  for (const [id, spanish, english] of [
    ['es:entry-09157', 'es tarde', 'it is late (impersonal chronological time)'],
    ['es:entry-05139', 'está nublado', 'it is cloudy (impersonal weather)'],
  ] as const) {
    const { detail, content } = await bundledData.loadEntry(id, 'en');
    const subjectless = detail.cells.find(c => c.categoryId === 'es:present' && !c.subjectId);
    assert.ok(subjectless);
    assert.deepEqual(subjectless.realization, { kind: 'forms', alternatives: [spanish] });
    assert.ok(content.cells[subjectless.id]?.glosses.includes(english));
    if (id === 'es:entry-05139') {
      for (const subject of ['es:tu', 'es:vos']) {
        assert.deepEqual(detail.cells.find(c => c.categoryId === 'es:affirmative-command' && c.subjectId === subject)?.realization,
          { kind: 'forms', alternatives: ['estate'] });
      }
    }
  }
});

test('bundled pronominal table retains clitics, stress and subject meanings in grouped alternatives', async () => {
  const { detail, content } = await bundledData.loadEntry('es:entry-00879', 'en');
  const forms = (category: string, subject?: string) => detail.cells.find(c => c.categoryId === `es:${category}` && c.subjectId === (subject && `es:${subject}`))?.realization;
  assert.deepEqual(forms('gerund'), { kind: 'forms', alternatives: ['arrepintiéndose'] });
  assert.deepEqual(forms('affirmative-command', 'tu'), { kind: 'forms', alternatives: ['arrepiéntete'] });
  assert.deepEqual(forms('affirmative-command', 'vos'), { kind: 'forms', alternatives: ['arrepentite'] });
  assert.deepEqual(forms('affirmative-command', 'nosotros'), { kind: 'forms', alternatives: ['arrepintámonos'] });
  assert.deepEqual(forms('affirmative-command', 'vosotros'), { kind: 'forms', alternatives: ['arrepentíos'] });
  assert.deepEqual(forms('compound-gerund'), { kind: 'forms', alternatives: ['habiéndose arrepentido'] });
  const groups = groupCells(detail.cells, content, { ...defaults(bundledData.build), categoryIds: ['es:imperfect-subjunctive'] });
  const shared = groups.find(g => g.alternatives.includes('se arrepintiera'));
  assert.ok(shared);
  assert.deepEqual(shared.alternatives, ['se arrepintiera', 'se arrepintiese']);
  assert.deepEqual(new Set(shared.cells.map(c => c.subjectId)), new Set(['es:el', 'es:usted']));
  const thirdPerson = shared.cells.find(cell => cell.subjectId === 'es:el')!;
  const formal = shared.cells.find(cell => cell.subjectId === 'es:usted')!;
  assert.ok(shared.glossesByCell[thirdPerson.id]?.some(g => g.includes('he/she')));
  assert.ok(shared.glossesByCell[formal.id]?.some(g => g.includes('you')));
  assert.ok(shared.glossesByCell[formal.id]?.every(g => !g.includes('(formal singular)')));
});

test('production bundle loads all included tables in source frequency order offline', async () => {
  const inventory: { entries: { id: string; lemma: string }[] } = JSON.parse(
    readFileSync(new URL('../corpus/inventory.json', import.meta.url), 'utf8'));
  const bundledIds = new Set(bundledData.catalogue.map(e => e.id));
  assert.deepEqual(bundledData.catalogue.map(e => [e.id, e.infinitive]),
    inventory.entries.filter(e => bundledIds.has(e.id as Id)).map(e => [e.id, e.lemma]));
  assert.equal(bundledData.build.requiredUses.length, 279);
  const requiredUses = new Map(bundledData.build.requiredUses.map(use => [use.useId, use]));
  for (const item of bundledData.catalogue) {
    const { detail, content } = await bundledData.loadEntry(item.id, 'en');
    assert.equal(detail.entryId, item.id);
    assert.equal(content.entryId, item.id);
    assert.ok(detail.cells.length > 0);
    assert.ok(detail.cells.length <= bundledData.build.requiredUses.length);
    assert.equal(new Set(detail.cells.map(cell => cell.id)).size, detail.cells.length);
    for (const cell of detail.cells) {
      assert.ok(requiredUses.has(cell.useId));
      const meaning = content.cells[cell.id];
      assert.ok(meaning);
      if (cell.realization.kind === 'forms') {
        assert.ok(cell.realization.alternatives.length > 0);
      } else {
        assert.ok(meaning.absenceExplanation);
      }
    }
  }
  await assert.rejects(bundledData.loadEntry('es:missing', 'en'));
  await assert.rejects(bundledData.loadEntry('es:entry-09734', 'fr'));
});

test('continued production entries load regional forms and English meanings from the offline bundle', async () => {
  const examples: [Id, string, string, string, string][] = [
    ['es:entry-01828', 'canto', 'cantás', 'cantado', 'I sing'],
    ['es:entry-01525', 'bailo', 'bailás', 'bailado', 'I dance'],
    ['es:entry-01588', 'bebo', 'bebés', 'bebido', 'I drink'],
  ];
  for (const [id, present, voseo, participle, gloss] of examples) {
    const { detail, content } = await bundledData.loadEntry(id, 'en');
    const first = detail.cells.find(c => c.categoryId === 'es:present' && c.subjectId === 'es:yo');
    assert.ok(first);
    assert.deepEqual(first.realization, { kind: 'forms', alternatives: [present] });
    assert.deepEqual(content.cells[first.id]?.glosses, [gloss]);
    const regional = detail.cells.find(c => c.categoryId === 'es:present' && c.subjectId === 'es:vos');
    assert.deepEqual(regional?.realization, { kind: 'forms', alternatives: [voseo] });
    const compound = detail.cells.find(c => c.categoryId === 'es:present-perfect' && c.subjectId === 'es:yo');
    assert.deepEqual(compound?.realization, { kind: 'forms', alternatives: [`he ${participle}`] });
  }
});

test('bundled restricted uses retain weather meanings and explanations on their own display groups', async () => {
  const { detail, content } = await bundledData.loadEntry('es:entry-06457', 'en');
  const groups = groupCells(detail.cells, content, { ...defaults(bundledData.build), categoryIds: ['es:present'] });
  const shared = groups.find(g => g.alternatives.includes('llueve'));
  assert.ok(shared);
  assert.deepEqual(new Set(shared.cells.map(c => c.subjectId)), new Set(['es:el', 'es:usted', undefined]));
  for (const cell of shared.cells) {
    const cellGlosses: readonly string[] = shared.glossesByCell[cell.id] ?? [];
    if (cell.subjectId === undefined) assert.deepEqual(cellGlosses, ['it rains']);
    if (cell.subjectId === 'es:el') assert.ok(cellGlosses.some(g => g.startsWith('he/she showers … down') && g.includes('Figurative or literary')));
    if (cell.subjectId === 'es:usted') assert.ok(cellGlosses.some(g => g.startsWith('you shower … down') && g.includes('Figurative or literary')));
  }
  const personal = groups.find(g => g.alternatives.includes('lluevo'));
  assert.ok(personal && personal.cells.every(cell => personal.glossesByCell[cell.id]?.every(g => g.includes('first and second persons imply personification or literary transitive use'))));

  const pronominal = await bundledData.loadEntry('es:entry-00879', 'en');
  const pronominalGroups = groupCells(pronominal.detail.cells, pronominal.content, { ...defaults(bundledData.build), categoryIds: ['es:present', 'es:imperfect'] });
  assert.ok(pronominalGroups.every(group => !group.absenceExplanation));
  const note = pronominal.detail.cells.find(cell => !cell.subjectId && cell.categoryId === 'es:present')!;
  for (const explanation of [
    'In this lexical use the verb has a grammatical subject; no dedicated subjectless impersonal form applies. An omitted or generic subject is still a subject.',
    'In the selected ordinary personal use a grammatical subject applies; no dedicated subjectless form is assigned.',
    'The selected personal pronominal sense has a grammatical subject and an agreeing clitic; an omitted or generic subject still counts as a subject.',
    'No dedicated subjectless inflection is recorded for this lexical use. Ordinary finite uses can omit their subject; productive impersonal se constructions are outside this record’s scope.',
  ]) {
    const noteContent = { ...pronominal.content, cells: { [note.id]: { glosses: [], absenceExplanation: explanation } } };
    assert.deepEqual(groupCells([note], noteContent, { ...defaults(bundledData.build), categoryIds: ['es:present'] }), []);
  }
  const differentUse = { ...note, useId: 'es:other-use' as Id };
  assert.ok(groupCells([differentUse], pronominal.content, { ...defaults(bundledData.build), categoryIds: ['es:present'] })
    .some(group => group.absenceExplanation));
});

test('poder command absences display in position as dashes for both profiles', async () => {
  const { detail, content } = await bundledData.loadEntry('es:entry-07412', 'en');
  for (const profileId of ['es:european', 'es:latin-american'] as const) {
    const groups = groupCells(detail.cells, content, { ...defaults(bundledData.build), profileId,
      categoryIds: ['es:affirmative-command', 'es:negative-command'] });
    const expected = detail.cells.filter(cell => cell.profileId === profileId &&
      (cell.categoryId === 'es:affirmative-command' || cell.categoryId === 'es:negative-command'));
    assert.deepEqual(groups.map(group => group.cells[0]?.id), expected.map(cell => cell.id));
    for (const group of groups) {
      assert.deepEqual(group.alternatives, ['–']);
      const subject = bundledData.build.subjects.find(item => item.id === group.cells[0]?.subjectId)!.label;
      assert.equal(groupPresentation(group, bundledData.build.subjects).subject,
        group.cells[0]?.subjectId === 'es:usted' ? `${subject} · formal singular` : subject);
      assert.deepEqual(groupPresentation(group, bundledData.build.subjects).details, []);
    }
    const first = expected[0]!;
    const noExplanation = { ...content, cells: { ...content.cells, [first.id]: { glosses: [] } } };
    assert.ok(!groupCells(detail.cells, noExplanation, { ...defaults(bundledData.build), profileId,
      categoryIds: ['es:affirmative-command', 'es:negative-command'] })
      .some(group => group.cells.some(cell => cell.id === first.id)));
    const validForm = { ...first, realization: { kind: 'forms' as const, alternatives: ['example'] } };
    assert.deepEqual(groupCells([validForm], content, { ...defaults(bundledData.build), profileId,
      categoryIds: ['es:affirmative-command', 'es:negative-command'] })[0]?.alternatives, ['example']);
  }
});

test('display retains meaningful subjectless forms and valid haber and llover commands', async () => {
  for (const [lemma, category, form] of [
    ['hacer', 'es:present', 'hace'], ['llover', 'es:present', 'llueve'],
    ['haber', 'es:present', 'hay'], ['hacer', 'es:infinitive', 'hacer'],
    ['hacer', 'es:gerund', 'haciendo'], ['hacer', 'es:participle', 'hecho'],
    ['hacer', 'es:compound-infinitive', 'haber hecho'], ['hacer', 'es:compound-gerund', 'habiendo hecho'],
    ['haber', 'es:affirmative-command', 'he'], ['llover', 'es:affirmative-command', 'llueve'],
  ]) {
    const entry = bundledData.catalogue.find(item => item.infinitive === lemma);
    assert.ok(entry);
    const { detail, content } = await bundledData.loadEntry(entry.id, 'en');
    const groups = groupCells(detail.cells, content, { ...defaults(bundledData.build), categoryIds: [category as Id] });
    assert.ok(groups.some(group => group.alternatives.includes(form!)), `${lemma}: ${category} ${form}`);
  }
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
      if (cell.realization.kind === 'absence') {
        assert.ok(content.cells[cell.id]?.absenceExplanation);
      } else {
        const glosses = content.cells[cell.id]?.glosses ?? [];
        if (glosses.length) assert.ok(glosses[0]?.startsWith('let us not '));
      }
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


test('unmatched inventory verbs load reviewed diagnostics, regional forms and English meanings offline', async () => {
  const examples: [Id, string, string, string, string, string][] = [
    ['es:entry-06797', 'monitoreo', 'monitoreé', 'monitoree', 'monitoreá', 'I monitor'],
    ['es:entry-09922', 'trasmito', 'trasmití', 'trasmita', 'trasmití', 'I transmit'],
    ['es:entry-08871', 'reubico', 'reubiqué', 'reubique', 'reubicá', 'I relocate'],
  ];
  for (const [id, present, past, subjunctive, command, gloss] of examples) {
    const { detail, content } = await bundledData.loadEntry(id, 'en');
    const check = (category: string, subject: string, expected: string) => {
      const cell = detail.cells.find(c => c.categoryId === `es:${category}` && c.subjectId === `es:${subject}`);
      assert.ok(cell);
      assert.deepEqual(cell.realization, { kind: 'forms', alternatives: [expected] });
      return cell;
    };
    const first = check('present', 'yo', present);
    assert.deepEqual(content.cells[first.id]?.glosses, [gloss]);
    check('preterite', 'yo', past);
    check('present-subjunctive', 'yo', subjunctive);
    check('affirmative-command', 'vos', command);
    const european = groupCells(detail.cells, content, { ...defaults(bundledData.build), profileId: 'es:european', categoryIds: ['es:present'] });
    const american = groupCells(detail.cells, content, { ...defaults(bundledData.build), profileId: 'es:latin-american', categoryIds: ['es:present'] });
    assert.ok(european.some(g => g.cells.some(c => c.subjectId === 'es:vosotros')));
    assert.ok(american.some(g => g.cells.some(c => c.subjectId === 'es:vos')));
    assert.ok(!american.some(g => g.cells.some(c => c.subjectId === 'es:vosotros')));
  }
});
