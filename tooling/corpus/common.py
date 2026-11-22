"""Canonical saved artifacts; no runtime imports or third-party dependencies."""
import hashlib
import json
from pathlib import Path


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def decode(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'Duplicate JSON key: {key}')
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))


def read(path):
    return decode(Path(path).read_text())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def keys(value, required, optional=()):
    require(isinstance(value, dict), 'Expected object')
    require(set(required) <= set(value) <= set(required) | set(optional), f'Unexpected/missing keys: {set(value)}')


def strings(value, empty=False):
    require(isinstance(value, list) and (empty or bool(value)), 'Expected string array')
    require(all(isinstance(x, str) and x.strip() for x in value), 'Empty/non-string text')
    require(len(set(value)) == len(value), 'Duplicate text')
