"""Read one explicit credential reference; never execute or interpolate dotenv text."""
import os
from pathlib import Path
import re


def read_credential(reference):
    name = reference['env']
    if 'file' not in reference:
        value = os.environ.get(name)
        if not value:
            raise ValueError(f'Missing credential environment variable: {name}')
        return value
    path = Path(reference['file']).expanduser()
    try:
        lines = path.read_text().splitlines()
    except (OSError, UnicodeError):
        raise ValueError(f'Cannot read credential file: {path}') from None
    value = None
    for line in lines:
        match = re.match(r'^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$', line)
        if not match or match[1] != name:
            continue
        raw = match[2]
        if raw.startswith(('"', "'")):
            # Single-line literal values only. No shell escapes or substitution.
            quoted = re.fullmatch(r'''(["'])(.*?)\1\s*(?:#.*)?''', raw)
            if not quoted:
                raise ValueError(f'Unsupported credential quoting: {name} in {path}')
            value = quoted[2]
        else:
            value = re.split(r'\s+#', raw, maxsplit=1)[0].strip()
    if not value:
        raise ValueError(f'Missing credential {name} in {path}')
    if '\x00' in value or '\n' in value or '\r' in value:
        raise ValueError(f'Invalid credential format: {name} in {path}')
    return value
