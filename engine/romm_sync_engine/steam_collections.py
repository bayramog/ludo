"""Steam library collections for the per-game shortcuts (#170), desktop side.

Each platform's games go into a Steam collection named after the platform.
Steam keeps the user's collections in its cloud storage cache,
``config/cloudstorage/cloud-storage-namespace-<n>.json``: a list of
``[key, record]`` pairs where ``user-collections.<id>`` records carry the
collection as a JSON string. Steam loads the file when it starts and writes it
back from memory, so changes made under a running Steam are repeated by the
caller until a new Steam has loaded them, exactly as for shortcuts.vdf. The
layout follows Steam ROM Manager's, which edits the same file.

A collection the user already has under that name is used, never duplicated.
Only collections with our own id prefix are ever deleted, once empty.
"""
import hashlib
import json
import logging
import time
from pathlib import Path

KEY_PREFIX = 'user-collections.'
OWN_ID_PREFIX = 'ludo-'
# Steam's own collections, whatever the user's language calls them.
BUILTIN_IDS = {'favorite', 'hidden'}


def own_id(name):
    """The id of the collection we create for `name`: the same every time, so
    one we deleted is brought back rather than created twice."""
    return OWN_ID_PREFIX + hashlib.md5(name.strip().casefold().encode()).hexdigest()[:12]


def _cloud_file(config_dir):
    """The namespace file that holds the collections, or None."""
    folder = Path(config_dir) / 'cloudstorage'
    numbers = []
    try:
        for row in json.loads((folder / 'cloud-storage-namespaces.json').read_text('utf-8')):
            numbers.append(int(row[0]))
    except (OSError, ValueError, TypeError, IndexError, KeyError):
        pass
    files = [folder / f'cloud-storage-namespace-{n}.json' for n in dict.fromkeys([*numbers, 1])]
    for f in files:
        try:
            if f'"{KEY_PREFIX}' in f.read_text('utf-8'):
                return f
        except (OSError, ValueError):
            continue
    # No collections yet: namespace 1 is where Steam keeps them.
    return folder / 'cloud-storage-namespace-1.json'


def _load(config_dir):
    """(path, rows), or (None, None) when there is no file we understand.
    Never created from nothing: Steam makes it, and a made-up one could
    replace the user's collections in the cloud."""
    path = _cloud_file(config_dir)
    try:
        rows = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError):
        return None, None
    return (path, rows) if isinstance(rows, list) else (None, None)


def _records(rows):
    """(record, collection id) for each collection row, deleted ones included."""
    for row in rows:
        if (isinstance(row, list) and len(row) > 1 and isinstance(row[0], str)
                and row[0].startswith(KEY_PREFIX) and isinstance(row[1], dict)):
            yield row[1], row[0][len(KEY_PREFIX):]


def _value(record):
    """A live collection's contents, or None when deleted or unreadable."""
    if record.get('is_deleted'):
        return None
    try:
        value = json.loads(record.get('value') or '')
    except (TypeError, ValueError):
        return None
    if not isinstance(value, dict):
        return None
    for k in ('added', 'removed'):
        if not isinstance(value.get(k), list):
            value[k] = []
    return value


def _store(record, value):
    now = int(time.time())
    record.pop('is_deleted', None)
    record.update({'timestamp': now, 'version': str(now),
                   'value': json.dumps(value, separators=(',', ':'), ensure_ascii=False)})


def _save(path, rows):
    tmp = path.with_name(path.name + '.ludo-tmp')
    tmp.write_text(json.dumps(rows, separators=(',', ':'), ensure_ascii=False), 'utf-8')
    tmp.replace(path)


def _find(rows, name):
    """(record, value, id) of the live collection to use for `name`, or None.
    One that Steam fills by a filter can't hold games we pick."""
    wanted = name.strip().casefold()
    mine = None
    for record, cid in _records(rows):
        value = _value(record)
        if value is None or cid in BUILTIN_IDS or value.get('filterSpec'):
            continue
        if str(value.get('name') or '').strip().casefold() == wanted:
            return record, value, cid
        if cid == own_id(name):    # ours, renamed by the user: still the one
            mine = (record, value, cid)
    return mine


def add_app(config_dir, name, appid):
    """Put `appid` in the collection called `name`, creating it if needed.

    Returns {'id', 'changed'}, or None when Steam has no collections file."""
    appid = int(appid) & 0xFFFFFFFF
    path, rows = _load(config_dir)
    if path is None or not name.strip():
        return None
    hit = _find(rows, name)
    if hit:
        record, value, cid = hit
        if appid in value['added'] and appid not in value['removed']:
            return {'id': cid, 'changed': False}
    else:
        cid = own_id(name)
        value = {'id': cid, 'name': name.strip(), 'added': [], 'removed': []}
        record = next((r for r, i in _records(rows) if i == cid), None)
        if record is None:
            key = KEY_PREFIX + cid
            record = {'key': key, 'conflictResolutionMethod': 'custom',
                      'strMethodId': 'union-collections'}
            rows.append([key, record])
    if appid not in value['added']:
        value['added'].append(appid)
    value['removed'] = [a for a in value['removed'] if a != appid]
    _store(record, value)
    _save(path, rows)
    return {'id': cid, 'changed': True}


def remove_app(config_dir, collection_id, appid):
    """Take `appid` out of a collection; one we created goes when empty.
    Returns whether anything changed."""
    appid = int(appid) & 0xFFFFFFFF
    path, rows = _load(config_dir)
    if path is None:
        return False
    for record, cid in _records(rows):
        if cid != collection_id:
            continue
        value = _value(record)
        if value is None or appid not in value['added']:
            return False
        value['added'] = [a for a in value['added'] if a != appid]
        _store(record, value)
        if not value['added'] and cid.startswith(OWN_ID_PREFIX):
            record['is_deleted'] = True
        _save(path, rows)
        logging.debug(f"[Steam] took {appid} out of collection {cid}")
        return True
    return False
