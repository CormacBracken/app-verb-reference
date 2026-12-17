"""Build source-derived, form-only records for the lean full-corpus manifest.

Only exact pinned conjugate-esp matches are eligible. Missing lexical meanings
stay empty; missing source forms stay unavailable. No absence is inferred.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from tooling.corpus.common import fingerprint, read, require, write
from tooling.production.importer import CATEGORIES, SUBJECTS

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = Path('corpus/sources/conjugate-esp/upstream')
FORM_ONLY = ROOT / 'corpus/lean/form-only.json'
VERSION = 'lean-source-forms-1'
MEANINGS_SOURCE_ID = 'kaikki-Spanish-local'
DECISIONS_DIR = Path('corpus/production/highest-frequency')
DRAFTS = Path('corpus/production/lean-meanings/decisions.json')
ENGLISH_FIELDS = ('base', 'third', 'past', 'participle', 'gerund')
MEANING_LIMIT = 240
SAFE_USAGE_RESTRICTIONS = frozenset({
    'intransitive',
    'intransitive; no direct object',
    'intransitive; no object',
    'transitive',
    'transitive or intransitive',
    'transitive; a direct object is required',
    'transitive; an explicit object is required',
    'transitive; an object is required',
    'transitive; an object is supplied in the learner phrase',
    'transitive; direct object required',
    'transitive; explicit direct object required',
    'transitive; explicit object required',
    'transitive; object explicit',
    'transitive; object supplied in the learner phrase',
    'transitive; object required',
    'transitive; open object required',
    'transitive; requires a direct object',
    'transitive; requires an explicit direct object',
    'transitive; requires an explicit object',
    'transitive; requires an object',
    'transitive; takes a direct object',
    'transitive; takes an object',
})

FINITE = {
    'present': ('Indicativo', 'Presente'),
    'preterite': ('Indicativo', 'PreteritoIndefinido'),
    'imperfect': ('Indicativo', 'PreteritoImperfecto'),
    'future': ('Indicativo', 'FuturoImperfecto'),
    'conditional': ('Indicativo', 'CondicionalSimple'),
    'present-perfect': ('Indicativo', 'PreteritoPerfecto'),
    'pluperfect': ('Indicativo', 'PreteritoPluscuamperfecto'),
    'future-perfect': ('Indicativo', 'FuturoPerfecto'),
    'conditional-perfect': ('Indicativo', 'CondicionalCompuesto'),
    'preterite-anterior': ('Indicativo', 'PreteritoAnterior'),
    'present-subjunctive': ('Subjuntivo', 'Presente'),
    'imperfect-subjunctive': ('Subjuntivo', 'PreteritoImperfectoRa',
                              'PreteritoImperfectoSe'),
    'future-subjunctive': ('Subjuntivo', 'FuturoImperfecto'),
    'present-perfect-subjunctive': ('Subjuntivo', 'PreteritoPerfecto'),
    'pluperfect-subjunctive': ('Subjuntivo', 'PreteritoPluscuamperfectoRa',
                               'PreteritoPluscuamperfectoSe'),
    'future-perfect-subjunctive': ('Subjuntivo', 'FuturoPerfecto'),
}
COMMANDS = (('tu', 'castellano', 1), ('vos', 'voseo', 1),
            ('usted', 'formal', 1), ('nosotros', 'castellano', 3),
            ('vosotros', 'castellano', 4), ('ustedes', 'formal', 4))
NONFINITE = ('infinitive', 'gerund', 'participle',
             'compound-infinitive', 'compound-gerund')


class MissingSourceArchive(FileNotFoundError):
    """A pinned source archive required to reproduce saved data is unavailable."""


class SourceRegistryError(ValueError):
    """The pinned source registry is missing, unreadable, or malformed."""


class DurableDecisionError(RuntimeError):
    """A decision input cannot be proven durable from git-tracked files."""


def _clean_text(value):
    if not isinstance(value, str):
        return ''
    return re.sub(r'\s+', ' ', value).strip()


def _short_text(values):
    """Keep a concise, deterministic learner meaning without truncating a word."""
    text = '; '.join(dict.fromkeys(value for value in values if value))
    if len(text) <= MEANING_LIMIT:
        return text
    cut = text[:MEANING_LIMIT]
    boundary = max(cut.rfind('; '), cut.rfind(' '))
    return cut[:boundary if boundary > 0 else MEANING_LIMIT].rstrip(' ;,')


def _remove_adjacent_duplicate_alternatives(text):
    segments = text.split(';')
    kept = []
    for segment in segments:
        if not kept or segment.strip() != kept[-1].strip():
            kept.append(segment)
    return ';'.join(kept)


def _is_lemma_sense(sense):
    """Reject inflected-form senses; they cannot define the lemma inventory entry."""
    if not isinstance(sense, dict) or sense.get('form_of') or sense.get('alt_of'):
        return False
    tags = set(sense.get('tags') or [])
    if tags & {'form-of', 'inflection', 'alt-of', 'alternative'}:
        return False
    for gloss in sense.get('glosses') or []:
        text = _clean_text(gloss).lower()
        if text.startswith(('form of ', 'inflection of ', 'alternative form of ',
                            'misspelling of ', 'plural of ')):
            return False
    return True


def _source_senses(entry, line):
    senses = []
    for index, sense in enumerate(entry.get('senses') or []):
        if not _is_lemma_sense(sense):
            continue
        glosses = [_clean_text(gloss) for gloss in (sense.get('glosses') or [])]
        meaning = _short_text([gloss for gloss in glosses if gloss])
        if not meaning:
            continue
        identity = sense.get('id')
        if not isinstance(identity, str) or not identity.strip():
            identity = f'wiktionary-{line}-{index}'
        senses.append({'id': identity, 'meaning': meaning})
    return senses


def _kaikki_archive(root):
    """Return the validated Kaikki archive declaration and its local path."""
    sources_path = root / 'corpus/production/sources.json'
    if not sources_path.is_file():
        raise SourceRegistryError(
            f'Kaikki source registry is missing: {sources_path}. '
            f'Refusing to regenerate {FORM_ONLY} without its source declaration. '
            'Restore the pinned source registry before rebuilding source meanings.')
    try:
        document = read(sources_path)
    except (OSError, ValueError) as error:
        raise SourceRegistryError(
            f'Kaikki source registry is unreadable or invalid JSON: {sources_path}: '
            f'{error}. Refusing to regenerate {FORM_ONLY}.') from error
    sources = document.get('sources') if isinstance(document, dict) else None
    if not isinstance(sources, list):
        raise SourceRegistryError(
            f'Kaikki source registry is malformed: {sources_path} must contain '
            'a "sources" list. Refusing to regenerate source meanings.')
    declarations = [item for item in sources
                    if isinstance(item, dict) and item.get('id') == MEANINGS_SOURCE_ID]
    if not declarations:
        raise SourceRegistryError(
            f'Kaikki source declaration {MEANINGS_SOURCE_ID!r} is missing from '
            f'{sources_path}. Refusing to regenerate source meanings without '
            'the pinned archive declaration.')
    if len(declarations) > 1:
        raise SourceRegistryError(
            f'Kaikki source declaration {MEANINGS_SOURCE_ID!r} is duplicated in '
            f'{sources_path}. Refusing to guess which archive is pinned.')
    archive = declarations[0].get('archive')
    if not isinstance(archive, dict):
        raise SourceRegistryError(
            f'Kaikki source declaration {MEANINGS_SOURCE_ID!r} has no archive '
            f'object in {sources_path}. Refusing to regenerate source meanings.')
    archive_path = archive.get('path')
    digest = archive.get('sha256')
    if not isinstance(archive_path, str) or not archive_path.strip():
        raise SourceRegistryError(
            f'Kaikki source declaration {MEANINGS_SOURCE_ID!r} has no archive path '
            f'in {sources_path}. Refusing to regenerate source meanings.')
    relative_path = Path(archive_path.strip())
    if relative_path.is_absolute() or '..' in relative_path.parts:
        raise SourceRegistryError(
            f'Kaikki source declaration {MEANINGS_SOURCE_ID!r} has an invalid '
            f'non-relative archive path: {archive_path!r}. Refusing to read '
            'outside the repository root.')
    if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise SourceRegistryError(
            f'Kaikki source declaration {MEANINGS_SOURCE_ID!r} has an invalid '
            f'sha256 in {sources_path}. Refusing to trust an unpinned archive.')
    return archive, root / relative_path, sources_path


def read_wiktionary_meanings(lemmas, *, root=ROOT):
    """Read exact lemma senses from the pinned Kaikki archive, never form senses."""
    lemmas = set(lemmas)
    if not lemmas:
        return {}
    root = Path(root)
    archive, path, sources_path = _kaikki_archive(root)
    if not path.is_file():
        raise MissingSourceArchive(
            f'Required Kaikki/Wiktionary archive is missing: {path}. '
            f'Refusing to regenerate {FORM_ONLY} without its source meanings. '
            f'Restore the exact bytes declared by {sources_path} (source '
            f'{MEANINGS_SOURCE_ID}, sha256 {archive.get("sha256")}) and verify '
            'them; do not substitute a different Kaikki snapshot. See '
            'docs/corpus-pipeline.md for acquisition and rebuild instructions.')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    require(digest.hexdigest() == archive.get('sha256'),
            'Wiktionary meanings archive changed')
    found = {}
    with gzip.open(path, 'rb') as stream:
        for line_number, line in enumerate(stream, 1):
            if b'"pos": "verb"' not in line and b'"pos":"verb"' not in line:
                continue
            entry = json.loads(line)
            lemma = entry.get('word')
            if lemma not in lemmas or entry.get('pos') != 'verb':
                continue
            senses = _source_senses(entry, line_number)
            if not senses:
                continue
            found.setdefault(lemma, []).append({
                'line': line_number,
                'lineSha256': hashlib.sha256(line).hexdigest(),
                'senses': senses,
            })
    result = {}
    for lemma, entries in found.items():
        senses, seen = [], set()
        for entry in entries:
            for sense in entry['senses']:
                key = (sense['id'], sense['meaning'])
                if key not in seen:
                    seen.add(key)
                    senses.append(sense)
        if senses:
            result[lemma] = {
                'senses': senses,
                'provenance': {
                    'kind': 'wiktionary', 'source_id': MEANINGS_SOURCE_ID,
                    'source_version': archive['sha256'],
                    'entries': [{'line': entry['line'],
                                 'lineSha256': entry['lineSha256']}
                                for entry in entries],
                },
            }
    return result


def _usable_english(value):
    if not isinstance(value, dict):
        return {}
    result = {field: _clean_text(value.get(field)) for field in ENGLISH_FIELDS}
    if not all(result.values()):
        return {}
    if any('\x00' in text for text in result.values()):
        return {}
    return result


def _decision_senses(value):
    senses, seen = [], set()
    for sense in value.get('senses') or []:
        if not isinstance(sense, dict):
            continue
        meaning = _clean_text(sense.get('meaning'))
        identity = sense.get('id')
        if not meaning or not isinstance(identity, str) or not identity.strip():
            continue
        if (identity, meaning) not in seen:
            seen.add((identity, meaning))
            senses.append({'id': identity, 'meaning': meaning})
    return senses


def _decision_notes(value):
    restrictions = value.get('usage_restrictions')
    unresolved = value.get('unresolved')
    return ([item for item in restrictions if isinstance(item, str) and item.strip()]
            if isinstance(restrictions, list) else [],
            [item for item in unresolved if isinstance(item, str) and item.strip()]
            if isinstance(unresolved, list) else [])


def _restriction_key(value):
    text = re.sub(r'\s+', ' ', value).strip().lower().rstrip('.')
    return re.sub(r'\s*[:;]\s*', '; ', text)


def _safe_restrictions(restrictions):
    return all(_restriction_key(item) in SAFE_USAGE_RESTRICTIONS
               for item in restrictions)


def _safe_english(record):
    """Use English forms only when notes do not restrict the selected use."""
    restrictions, unresolved = _decision_notes(record)
    return ({} if unresolved or not _safe_restrictions(restrictions)
            else _usable_english(record.get('english')))


def _git_tracked_paths(root, pattern):
    """Return repository paths git tracks for one pattern, or fail closed."""
    command = ('git', '-C', str(root), 'ls-files', '-z', '--', pattern)
    try:
        result = subprocess.run(command, check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError) as error:
        if isinstance(error, subprocess.CalledProcessError):
            detail = f'git ls-files exited {error.returncode}'
            stderr = os.fsdecode(error.stderr or b'').strip()
            if stderr:
                detail += f': {stderr.splitlines()[0]}'
        else:
            detail = str(error)
        raise DurableDecisionError(
            f'Cannot verify git-tracked decision sources in {root}: {detail}. '
            'Refusing to use working-tree-only inputs; run in a git checkout '
            'with git available.') from error
    return [root / os.fsdecode(name) for name in result.stdout.split(b'\0') if name]


def saved_decision_sources(*, root=ROOT):
    """Select durable decision artifacts, never transient working-tree files.

    Durable sources are the files tracked by git. If git metadata is unavailable
    or the lookup fails, refuse to guess from the working tree. A tracked source
    that has been deleted from disk is an error, not an absent input.
    """
    root = Path(root).resolve()
    pattern = (DECISIONS_DIR / '*-decisions.json').as_posix()
    paths = _git_tracked_paths(root, pattern)
    missing = sorted(path for path in paths if not path.is_file())
    if missing:
        shown = ', '.join(str(path) for path in missing[:5])
        extra = '' if len(missing) <= 5 else f' (and {len(missing) - 5} more)'
        raise DurableDecisionError(
            f'Tracked decision sources are missing from disk: {shown}{extra}. '
            'Restore the tracked files before rebuilding; refusing to treat '
            'missing durable inputs as absent.')
    return sorted(paths)


def read_saved_decisions(*, root=ROOT, sources=None):
    """Read durable saved decisions; retain meanings but suppress caveated English forms."""
    root = Path(root).resolve()
    if sources is None:
        paths = saved_decision_sources(root=root)
    else:
        paths = [Path(source) if Path(source).is_absolute() else root / source
                 for source in sources]
    decisions = {}
    for path in paths:
        try:
            data = path.read_bytes()
        except OSError as error:
            raise DurableDecisionError(
                f'Decision source is unreadable: {path}: {error}. Refusing to '
                'rebuild from incomplete saved decisions.') from error
        try:
            document = json.loads(data)
        except ValueError as error:
            raise DurableDecisionError(
                f'Decision source is malformed JSON: {path}: {error}. Refusing '
                'to rebuild from incomplete saved decisions.') from error
        if not isinstance(document, dict) or not isinstance(document.get('records'), list):
            raise DurableDecisionError(
                f'Decision source is malformed: {path} must contain a "records" '
                'list. Refusing to rebuild from incomplete saved decisions.')
        digest = hashlib.sha256(data).hexdigest()
        relative = str(path.relative_to(root))
        for record in document['records']:
            identity = record.get('entry_id') if isinstance(record, dict) else None
            lemma = record.get('lemma') if isinstance(record, dict) else None
            if not isinstance(identity, str) or not isinstance(lemma, str):
                continue
            english = _safe_english(record)
            senses = _decision_senses(record)
            restrictions, unresolved = _decision_notes(record)
            candidate = {'lemma': lemma, 'english': english, 'senses': senses,
                         'usage_restrictions': restrictions, 'unresolved': unresolved,
                         'file': relative, 'sha256': digest}
            previous = decisions.get(identity)
            if previous is None:
                decisions[identity] = candidate
                continue
            # Prefer inflectable forms, then fewer explicit uncertainties.
            if ((bool(candidate['english']), -len(candidate['unresolved'])) >
                    (bool(previous['english']), -len(previous['unresolved']))):
                decisions[identity] = candidate
    return decisions


_AUTOMATIC_DRAFT = object()


def read_draft_decisions(path=_AUTOMATIC_DRAFT, *, root=ROOT):
    """Read usable draft forms from a tracked file or an explicit input.

    The default automatic location must be git-tracked when it exists, and a
    tracked draft deleted from disk is an error. An absent automatic draft is
    only optional when git does not track it. Passing an explicit path or a
    drafts mapping deliberately opts into that input for tests and rebuilds.
    """
    root = Path(root).resolve()
    automatic = path is _AUTOMATIC_DRAFT
    if automatic:
        path = root / DRAFTS
    else:
        path = Path(path)
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            return {}
    if automatic:
        relative = path.relative_to(root).as_posix()
        try:
            tracked = path in _git_tracked_paths(root, relative)
        except DurableDecisionError:
            if not path.is_file():
                return {}
            raise
        if tracked:
            if not path.is_file():
                raise DurableDecisionError(
                    f'Tracked draft decisions are missing from disk: {path}. '
                    'Restore the tracked draft file before rebuilding; refusing '
                    'to treat a missing durable input as absent.')
        elif not path.is_file():
            return {}
        else:
            raise DurableDecisionError(
                f'Automatic draft decisions are untracked: {path}. Refusing to '
                'use working-tree-only draft input; add the file to git or pass '
                'drafts= explicitly for a deliberate rebuild.')
    try:
        document = read(path)
    except (OSError, ValueError) as error:
        raise DurableDecisionError(
            f'Draft decision source is unreadable or malformed: {path}: {error}. '
            'Refusing to rebuild from incomplete draft input.') from error
    records = document.get('records') if isinstance(document, dict) else None
    if not isinstance(records, list):
        raise DurableDecisionError(
            f'Draft decision source is malformed: {path} must contain a '
            '"records" list. Refusing to rebuild from incomplete draft input.')
    drafts = {}
    for record in records:
        identity = record.get('entry_id') if isinstance(record, dict) else None
        english = _usable_english(record.get('english') if isinstance(record, dict) else None)
        if not isinstance(identity, str) or not english:
            continue
        senses = _decision_senses(record)
        if not senses and _clean_text(record.get('shortMeaning')):
            senses = [{'id': 'draft', 'meaning': _short_text([_clean_text(record['shortMeaning'])])}]
        restrictions, unresolved = _decision_notes(record)
        drafts[identity] = {
            'lemma': record.get('lemma'), 'english': english, 'senses': senses,
            'usage_restrictions': restrictions, 'unresolved': unresolved,
            'provenance': record.get('provenance') if isinstance(record.get('provenance'), dict)
            else {},
        }
    return drafts


def _apply_meanings(record, wiki, saved, draft):
    """Attach meanings and provenance without treating dictionary text as inflectable."""
    saved = saved or {}
    draft = draft or {}
    wiki = wiki or {}
    saved_english = _safe_english(saved)
    draft_english = _safe_english(draft)
    restrictions = (saved.get('usage_restrictions') or draft.get('usage_restrictions') or [])
    unresolved = list(dict.fromkeys((saved.get('unresolved') or []) +
                                    (draft.get('unresolved') or [])))
    english = saved_english or draft_english
    english_source = ('saved-decision' if saved_english else
                      'umans-draft' if draft_english else None)
    if unresolved or not _safe_restrictions(restrictions):
        english, english_source = {}, None
    if not draft.get('senses') and _clean_text(draft.get('shortMeaning')):
        draft = {**draft, 'senses': [{'id': 'draft',
                                      'meaning': _short_text([_clean_text(draft['shortMeaning'])])}]}
    if saved.get('senses'):
        senses, short_source = saved['senses'], 'saved-decision'
    elif wiki.get('senses'):
        senses, short_source = wiki['senses'], 'wiktionary'
    elif draft.get('senses'):
        senses, short_source = draft['senses'], 'umans-draft'
    else:
        senses, short_source = [], None
    short = _remove_adjacent_duplicate_alternatives(
        _short_text([sense['meaning'] for sense in senses]))
    if english:
        record['english'] = english
    record['senses'] = senses
    record['usage_restrictions'] = restrictions
    record['unresolved'] = unresolved
    if short:
        record['short_meaning'] = short
    provenance = {}
    if wiki:
        provenance['wiktionary'] = wiki['provenance']
    if saved:
        provenance['savedDecision'] = {'file': saved['file'], 'sha256': saved['sha256']}
    if draft:
        provenance['umansDraft'] = draft.get('provenance') or {}
    if provenance:
        provenance['shortMeaningSource'] = short_source
        provenance['englishSource'] = english_source
        record['meaning_provenance'] = provenance


def _tables(root, lemmas):
    """Compile the pinned source once and return only required paradigm fields."""
    root = Path(root)
    source = root / UPSTREAM
    script = '''const fs=require('fs');
const Conjugator=require(process.argv[1]).Conjugator;
const c=new Conjugator();
const lemmas=JSON.parse(fs.readFileSync(0,'utf8'));
const out={tables:{},errors:{}};
for(const lemma of lemmas){
 try{
  out.tables[lemma]={};
  for(const region of ['castellano','voseo','formal']){
   const result=c.conjugateSync(lemma,region);
   const personal=result.filter(x=>!x.info.defective);
   const candidates=personal.length?personal:result;
   const unique=[]; const seen=new Set();
   for(const item of candidates){
    const key=JSON.stringify(item);
    if(!seen.has(key)){seen.add(key);unique.push(item);}
   }
   if(!unique.length) throw Error(region+': no source result');
   out.tables[lemma][region]=unique;
  }
 }catch(error){delete out.tables[lemma];out.errors[lemma]=String(error&&error.message||error);}
}
process.stdout.write(JSON.stringify(out));'''
    with tempfile.TemporaryDirectory(prefix='lean-forms-') as temporary:
        subprocess.run(['tsc', '--module', 'Node16', '--moduleResolution', 'Node16',
                        '--outDir', temporary, '--declaration', 'false',
                        '--declarationMap', 'false', '--sourceMap', 'false'],
                       cwd=source, check=True, capture_output=True, text=True)
        completed = subprocess.run(
            ['node', '-e', script, str(Path(temporary) / 'index.js')],
            input=json.dumps(lemmas), text=True, capture_output=True, check=True,
            env=dict(os.environ, NODE_PATH=str(source / 'node_modules')))
    return json.loads(completed.stdout)


def _variants(values):
    return list(dict.fromkeys(value for value in values
                              if isinstance(value, str) and value.strip() and value != '-'))


def _tables_for(regions, region):
    value = regions.get(region)
    return value if isinstance(value, list) else [value]


def _conjugations(regions, region):
    return [result['conjugation'] for result in _tables_for(regions, region)
            if isinstance(result, dict) and isinstance(result.get('conjugation'), dict)]


def _forms(regions, lemma):
    castellano = _conjugations(regions, 'castellano')
    voseo = _conjugations(regions, 'voseo')
    forms = {}
    for category, (mood, *keys) in FINITE.items():
        supplied = {}
        for index, subject in enumerate(SUBJECTS):
            supplied[subject] = _variants([
                table[mood][key][index] for table in castellano for key in keys
                if key in table[mood]])
        supplied['vos'] = _variants([
            table[mood][key][1] for table in voseo for key in keys
            if key in table[mood]])
        supplied = {subject: values for subject, values in supplied.items() if values}
        for formal, third_person in (('usted', 'el'), ('ustedes', 'ellos')):
            if third_person in supplied:
                supplied[formal] = list(supplied[third_person])
        if supplied:
            forms[category] = supplied
    for category, source_key in (('affirmative-command', 'Afirmativo'),
                                 ('negative-command', 'Negativo')):
        supplied = {}
        for subject, region, index in COMMANDS:
            supplied[subject] = _variants([
                forms[index]
                for table in _conjugations(regions, region)
                for forms in [table.get('Imperativo', {}).get(source_key, [])]
                if index < len(forms)])
        supplied = {subject: values for subject, values in supplied.items() if values}
        if supplied:
            forms[category] = supplied
    infinitive = _variants([table.get('Impersonal', {}).get('Infinitivo')
                            for table in castellano])
    gerund = _variants([table.get('Impersonal', {}).get('Gerundio')
                        for table in castellano])
    participle = _variants([table.get('Impersonal', {}).get('Participio')
                            for table in castellano])
    if infinitive:
        forms['infinitive'] = infinitive
    if gerund:
        forms['gerund'] = gerund
    if participle:
        forms['participle'] = participle
        pronominal = lemma.endswith('se')
        forms['compound-infinitive'] = [
            ('haberse ' if pronominal else 'haber ') + value for value in participle]
        forms['compound-gerund'] = [
            ('habiéndose ' if pronominal else 'habiendo ') + value for value in participle]
    return forms


def _record(entry, regions, definitions, *, definitions_hash, wiki=None, saved=None, draft=None):
    lemma = entry['lemma']
    forms = _forms(regions, lemma)
    require(forms, f'Source match has no displayable forms: {lemma}')
    record = {
        'entry_id': entry['id'], 'lemma': lemma, 'version': VERSION,
        'base_lemma': lemma, 'pronominal': False,
        'paradigm': 'source-attested', 'english': {}, 'senses': [],
        'principal_parts': {
            'gerund': forms.get('gerund', [None])[0],
            'participle': forms.get('participle', [None])[0],
        },
        'forms': forms, 'overrides': {}, 'gloss_overrides': {},
        'usage_restrictions': [], 'status': 'lean_partial', 'unresolved': [],
        'provenance': {
            'kind': 'source_attested', 'source_id': 'conjugate-esp',
            'source_version': '2.4.0', 'assignment': definitions.get(lemma),
            'assignment_key': lemma,
            'definitions_sha256': definitions_hash,
        },
    }
    _apply_meanings(record, wiki, saved, draft)
    return record


def build_form_only(*, root=ROOT, path=FORM_ONLY, wiktionary=None, saved=None, drafts=None):
    root = Path(root)
    inventory = read(root / 'corpus/inventory.json')
    matches = read(root / 'corpus/production/matches.json')
    lexicon = read(root / 'corpus/production/lexicon.json')['records']
    existing = {record['entry_id'] for record in lexicon
                if isinstance(record, dict) and isinstance(record.get('entry_id'), str)}
    definitions_path = root / UPSTREAM / 'src/data/definitions.json'
    definitions = read(definitions_path)
    definitions_hash = hashlib.sha256(definitions_path.read_bytes()).hexdigest()
    wanted = [entry for entry in inventory['entries']
              if entry['id'] not in existing and
              next((row for row in matches['entries'] if row['id'] == entry['id']), {}).get('status') == 'exact-match']
    wiktionary = (read_wiktionary_meanings({entry['lemma'] for entry in wanted}, root=root)
                  if wiktionary is None else wiktionary)
    saved = read_saved_decisions(root=root) if saved is None else saved
    drafts = read_draft_decisions(root=root) if drafts is None else drafts
    result = _tables(root, [entry['lemma'] for entry in wanted]) if wanted else {'tables': {}, 'errors': {}}
    records, unavailable = [], []
    for entry in wanted:
        regions = result['tables'].get(entry['lemma'])
        if regions is None:
            unavailable.append({'id': entry['id'], 'lemma': entry['lemma'],
                                'reason': result['errors'].get(entry['lemma'], 'source result unavailable')})
            continue
        try:
            decision = saved.get(entry['id'])
            if decision is not None and decision.get('lemma') not in (None, entry['lemma']):
                decision = None
            draft = drafts.get(entry['id'])
            if draft is not None and draft.get('lemma') not in (None, entry['lemma']):
                draft = None
            records.append(_record(entry, regions, definitions,
                                   definitions_hash=definitions_hash,
                                   wiki=wiktionary.get(entry['lemma']),
                                   saved=decision, draft=draft))
        except (ValueError, KeyError, TypeError, IndexError) as error:
            unavailable.append({'id': entry['id'], 'lemma': entry['lemma'], 'reason': str(error)})
    sources = [record.get('meaning_provenance', {}) for record in records]
    wiktionary_count = sum(wiki is not None for wiki in wiktionary.values())
    document = {
        'schemaVersion': 1, 'version': VERSION,
        'inventoryHash': fingerprint(inventory),
        'sourceMatchesHash': fingerprint(matches),
        'definitionsHash': definitions_hash,
        'meaningCoverage': {
            'wiktionaryLemmas': wiktionary_count,
            'recordsWithWiktionary': sum('wiktionary' in source for source in sources),
            'recordsWithSavedDecision': sum('savedDecision' in source for source in sources),
            'recordsWithUmansDraft': sum('umansDraft' in source for source in sources),
            'recordsWithShortMeaning': sum(bool(record.get('short_meaning'))
                                           for record in records),
            'recordsWithEnglishForms': sum(bool(record.get('english'))
                                           for record in records),
        },
        'records': records, 'unavailable': unavailable,
    }
    write(path, document)
    return document


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        document = build_form_only(root=args.root)
    except (SourceRegistryError, MissingSourceArchive) as error:
        parser.exit(1, f'error: {error}\n')
    print(f"Wrote {len(document['records'])} source form-only records "
          f"({len(document['unavailable'])} unavailable) to {FORM_ONLY}.")
