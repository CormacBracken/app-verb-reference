"""Read the explicitly supplied local key file as data, never as shell code."""
import os
from pathlib import Path
import re
from .common import require


def umans_key(paths=None):
    for name in ['UMANS_API_KEY', 'UMANS_AI_API_KEY']:
        if os.environ.get(name):
            return os.environ[name]
    root = Path(__file__).resolve().parents[2]
    for path in paths if paths is not None else [root / '.env', root.parent / '.env']:
        path = Path(path)
        if not path.is_file():
            continue
        text = path.read_text()
        for line in text.splitlines():
            match = re.fullmatch(r'\s*(?:export\s+)?(?:UMANS_API_KEY|UMANS_AI_API_KEY)\s*=\s*(.*?)\s*', line)
            if match:
                value = match[1].strip('"\'')
                require(bool(re.fullmatch(r'sk-[A-Za-z0-9_-]{10,}', value)), 'Invalid Umans key assignment')
                return value
        # The user-supplied root file uses a descriptive label followed by one key.
        tokens = re.findall(r'\bsk-[A-Za-z0-9_-]{10,}', text)
        if tokens:
            require(len(tokens) == 1, 'Ambiguous local key file; use UMANS_API_KEY assignment')
            return tokens[0]
    raise ValueError('Umans key missing from environment and project .env')
