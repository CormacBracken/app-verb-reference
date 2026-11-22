"""Append-only content-addressed evidence; manifests publish after durable objects."""
import hashlib
import os
from pathlib import Path
import tempfile

from tooling.corpus.common import canonical, decode, fingerprint, read, require


class EvidenceStore:
    def __init__(self, directory):
        self.directory = Path(directory)/'objects'

    def path(self, reference):
        digest = reference['sha256']
        require(isinstance(digest,str) and len(digest) == 64
                and all(c in '0123456789abcdef' for c in digest), 'Invalid object reference')
        return self.directory/digest[:2]/digest[2:]

    def put_bytes(self, data):
        reference = {'sha256':hashlib.sha256(data).hexdigest()}
        path = self.path(reference)
        path.parent.mkdir(parents=True,exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(data); stream.flush(); os.fsync(stream.fileno())
            try:
                os.link(temporary,path)
            except FileExistsError:
                require(self.bytes(reference) == data, 'Changed immutable object')
            descriptor = os.open(path.parent,os.O_RDONLY)
            try: os.fsync(descriptor)
            finally: os.close(descriptor)
        finally:
            if temporary is not None: temporary.unlink(missing_ok=True)
        return reference

    def bytes(self, reference):
        data = self.path(reference).read_bytes()
        require(hashlib.sha256(data).hexdigest() == reference['sha256'], 'Changed evidence object')
        return data

    def put(self, value):
        return self.put_bytes(canonical(value))

    def get(self, reference):
        # Use the normal strict JSON reader, after verifying the bytes.
        return decode(self.bytes(reference))


def save_job(directory, name, job, evidence):
    from tooling.production.runner import atomic_write
    store = EvidenceStore(directory.parent/'evidence-store')
    saved = {k:v for k,v in job.items() if k not in ('body','reviewBindings')}
    saved['storageVersion'] = 1
    saved['bodyRef'] = store.put_bytes(canonical(job['body']))
    saved['evidenceRef'] = store.put({
        'metadata':store.put({k:v for k,v in evidence.items() if k != 'entries'}),
        'entries':{lemma:[store.put(entry) for entry in entries]
                   for lemma,entries in evidence['entries'].items()}})
    if 'reviewBindings' in job:
        bindings = job['reviewBindings']
        saved['bindingsRef'] = store.put({
            'records':[store.put(record) for record in bindings['records']],
            'units':store.put(bindings['units']),
            'context':{k:store.put(v) for k,v in bindings['context'].items()},
            'resolutions':[store.put(r) for r in bindings.get('resolutions',[])],
            'resolutionSources':{k:store.put(v) for k,v in bindings.get('resolutionSources',{}).items()}})
    atomic_write(directory/(name+'-job.json'),saved)
    return saved


def request_hash(job):
    """Hash the saved manifest, excluding materialized fields added by load_job."""
    return fingerprint({k:v for k,v in job.items() if k not in ('body','reviewBindings')}) if 'storageVersion' in job else fingerprint(job)


def request_bytes(directory, job):
    if 'storageVersion' not in job:
        return canonical(job['body'])
    require(job['storageVersion'] == 1, 'Unknown evidence storage version')
    return EvidenceStore(directory.parent/'evidence-store').bytes(job['bodyRef'])


def load_job(directory, name):
    job = read(directory/(name+'-job.json'))
    if 'storageVersion' not in job:
        return job
    store = EvidenceStore(directory.parent/'evidence-store')
    job['body'] = decode(request_bytes(directory,job))
    if 'bindingsRef' in job:
        binding = store.get(job['bindingsRef'])
        job['reviewBindings'] = {'records':[store.get(r) for r in binding['records']],
            'units':store.get(binding['units']),
            'context':{k:store.get(v) for k,v in binding['context'].items()},
            'resolutions':[store.get(r) for r in binding.get('resolutions',[])],
            'resolutionSources':{k:store.get(v) for k,v in binding.get('resolutionSources',{}).items()}}
    return job


def load_evidence(directory, job, name):
    if 'storageVersion' not in job:
        return read(directory/(name+'-evidence.json'))
    store = EvidenceStore(directory.parent/'evidence-store')
    manifest = store.get(job['evidenceRef'])
    return {**store.get(manifest['metadata']),
            'entries':{lemma:[store.get(r) for r in refs] for lemma,refs in manifest['entries'].items()}}


def load_response(directory, name, call):
    if 'responseRef' not in call:
        return read(directory/(name+'-response.json'))
    response = EvidenceStore(directory.parent/'evidence-store').get(call['responseRef'])
    saved = read(directory/(name+'-response.json'))
    require(saved == {'storageVersion':1,'responseRef':call['responseRef']} or saved == response, 'Changed response manifest')
    return response


def save_prepared(directory, name, job):
    """Update an undispatched contract, preserving the storage generation."""
    from tooling.production.runner import atomic_write
    require(not (directory/(name+'.reserved')).exists(), 'Cannot change dispatched job')
    if 'storageVersion' in job:
        return save_job(directory,name,job,load_evidence(directory,job,name))
    atomic_write(directory/(name+'-job.json'),job)
    return job
