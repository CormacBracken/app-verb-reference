"""Versioned, conservative sense projection bound to the full pinned snapshot."""
from tooling.corpus.common import fingerprint

VERSION = 1


def dictionary_projection(record, evidence):
    entries = evidence['entries'][record['lemma']]
    selected = {s['id'] for s in record.get('senses',[])}
    available = [s.get('id') for entry in entries for s in entry['sourceEntry'].get('senses',[])]
    # Explicit ambiguous selection, absent or non-unique source IDs retain all
    # senses. Full source sense objects preserve qualifiers and nested links.
    narrow = (bool(selected) and selected <= set(available)
              and all(available.count(i) == 1 for i in selected)
              and not record.get('unresolved') and not record.get('sense_ambiguity'))
    def links(sense):
        def tokens(value):
            if isinstance(value,str): return {value}
            if isinstance(value,list): return set().union(*(tokens(v) for v in value),set())
            if isinstance(value,dict): return set().union(*(tokens(v) for v in value.values()),set())
            return set()
        return tokens({k:v for k,v in sense.items() if k not in
                       ('glosses','raw_glosses','examples','tags','raw_tags','topics','id')}) & set(available)
    linked = set(selected)
    if narrow:
        while True:
            previous = set(linked)
            for entry in entries:
                for sense in entry['sourceEntry'].get('senses',[]):
                    targets = links(sense)
                    if sense.get('id') in linked or targets & linked:
                        linked.update(targets)
                        linked.add(sense.get('id'))
            if previous == linked: break
    dictionary = []
    for entry in entries:
        source = entry['sourceEntry']
        # Conjugated form lists are imported deterministically. All other
        # headword facts (including restrictions and links) remain visible.
        facts = {k:v for k,v in source.items() if k not in ('senses','forms')}
        facts['senses'] = [s for s in source.get('senses',[]) if not narrow or s.get('id') in linked]
        dictionary.append(facts)
    return {'version':VERSION,'sourceHash':fingerprint(evidence),
            'selection':'selected-and-linked' if narrow else 'competing-senses',
            'selectedSenseIds':sorted(selected)}, dictionary


def references(material):
    refs = {'lexical','mechanical'}
    for index, entry in enumerate(material['dictionary']):
        refs.add(f'dictionary:{index}:headword')
        for number, sense in enumerate(entry.get('senses',[])):
            refs.add(f'dictionary:{index}:sense:{sense.get("id",number)}')
    refs.update('diagnostic:'+str(i) for i in range(len(material['diagnostics'])))
    return sorted(refs)
