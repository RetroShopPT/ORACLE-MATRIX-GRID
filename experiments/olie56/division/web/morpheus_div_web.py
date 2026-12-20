"""Use the same reviewed division module as the local MCP adapter."""
from pathlib import Path
import importlib.util
import functools

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/'oracle-fusion/oracle_routing_v1/olie_div.py'

@functools.lru_cache(maxsize=1)
def _load():
    spec=importlib.util.spec_from_file_location('olie_div_shared',MODULE)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def checked_word_division(q):
    try:
        row=_load().lookup_div(q)
    except (OSError,ImportError):
        return None
    if row and row.get('complete') is True:
        return row['answer']
    return None

import hashlib
POLICY=Path(__file__).with_name('olie-div-web-policy.sha256')

def approved_messages(messages):
    if not isinstance(messages, list) or len(messages) not in (1, 2):
        return False
    for message in messages:
        if not isinstance(message, dict):
            return False
        content = message.get('content')
        if not isinstance(content, str) or not content.strip():
            return False
        try:
            content.encode('utf8')
        except UnicodeEncodeError:
            return False
    roles=[m.get('role') for m in messages]
    if roles==['user']:
        return True
    if roles!=['system','user']:
        return False
    try:
        approved=POLICY.read_text('ascii').strip()
    except (OSError, UnicodeError):
        return False
    return hashlib.sha256(messages[0]['content'].strip().encode('utf8')).hexdigest()==approved
