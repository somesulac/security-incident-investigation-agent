"""Bounded, versioned parsers. CSV row:1 is the first DATA record (header excluded)."""
import csv
import io
import json
from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

VERSION = 'parser-v1'
ALIASES = {
    'timestamp_text': ('timestamp', 'time', '@timestamp', 'event_time', 'datetime'),
    'account': ('account', 'user', 'username', 'user_name'),
    'source_ip': ('source_ip', 'src_ip', 'client_ip'),
    'destination_ip': ('destination_ip', 'dst_ip', 'dest_ip'),
    'system': ('system', 'application', 'app', 'host', 'database'),
    'action': ('action', 'operation', 'event_type', 'activity'),
    'resource': ('resource', 'object', 'table', 'target'),
    'outcome': ('outcome', 'result', 'status'),
    'bytes': ('bytes', 'bytes_sent', 'byte_count'),
    'record_count': ('record_count', 'records', 'rows', 'rows_read'),
}


def normalize(obj, default_timezone=None):
    lower = {str(k).lower(): v for k, v in obj.items()}
    values, warnings = {}, []
    for field, aliases in ALIASES.items():
        value = next((lower[a] for a in aliases if a in lower and lower[a] not in (None, '')), None)
        if field in ('bytes', 'record_count'):
            if value is not None:
                try:
                    if isinstance(value, bool) or str(value).strip() != str(int(value)) or int(value) < 0:
                        raise ValueError()
                    value = int(value)
                    if value > 9223372036854775807:
                        raise ValueError()
                except (ValueError, TypeError, OverflowError):
                    warnings.append(f'invalid {field}')
                    value = None
        elif value is not None:
            value = str(value)
            if field not in ('resource', 'timestamp_text'):
                value = value[:100 if field.endswith('_ip') else 500]
        values[field] = value
    values['timestamp'] = None
    if values['timestamp_text']:
        try:
            stamp = datetime.fromisoformat(values['timestamp_text'].replace('Z', '+00:00'))
            if stamp.tzinfo is None and default_timezone:
                zone = ZoneInfo(default_timezone)
                candidate = stamp.replace(tzinfo=zone)
                if candidate.utcoffset() != stamp.replace(tzinfo=zone, fold=1).utcoffset():
                    raise ValueError('DST ambiguous')
                if candidate.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) != stamp:
                    raise ValueError('nonexistent local time')
                stamp = candidate
            if stamp.tzinfo is None:
                warnings.append('timestamp timezone unknown; not converted to UTC')
            else:
                values['timestamp'] = stamp.astimezone(timezone.utc)
        except (ValueError, TypeError):
            warnings.append('timestamp invalid or ambiguous; original retained')
    for field in ('timestamp_text', 'account', 'system', 'action'):
        if not values[field]:
            warnings.append(f'missing {field}')
    if not any(values[k] for k in ('account', 'system', 'action', 'timestamp_text')):
        warnings.append('unsupported event schema; original content searchable only')
    return values, warnings


def parse(data, fmt, max_records=20000, default_timezone=None):
    text = data.decode('utf-8-sig', errors='strict')
    rows, rejected, warnings = [], 0, Counter()

    def add(obj, locator, ordinal):
        nonlocal rejected
        if not isinstance(obj, dict):
            rejected += 1
            warnings['non-object or malformed record'] += 1
            return
        values, issues = normalize(obj, default_timezone)
        warnings.update(issues)
        rows.append(dict(original=obj, locator=locator, ordinal=ordinal, **values))

    if fmt == 'csv':
        reader = csv.DictReader(io.StringIO(text), strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError('CSV requires distinct column headers')
        try:
            for i, obj in enumerate(reader, 1):
                if i > max_records:
                    raise ValueError('record limit exceeded')
                if None in obj or any(v is None for v in obj.values()):
                    rejected += 1
                    warnings['CSV column count mismatch'] += 1
                else:
                    add(obj, f'row:{i}', i)
        except csv.Error:
            rejected += 1
            warnings['malformed CSV tail; parsing stopped'] += 1
    elif fmt == 'json':
        objects = json.loads(text)
        if not isinstance(objects, list):
            raise ValueError('JSON must be an array of event objects')
        if len(objects) > max_records:
            raise ValueError('record limit exceeded')
        for i, obj in enumerate(objects):
            add(obj, f'/{i}', i + 1)
    elif fmt in ('jsonl', 'txt', 'log'):
        lines = text.splitlines()
        if len(lines) > max_records:
            raise ValueError('record limit exceeded')
        for i, line in enumerate(lines, 1):
            if not line.strip():
                continue
            if fmt == 'jsonl':
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    obj = None
                add(obj, f'line:{i}', i)
            else:
                add({'text': line}, f'lines:{i}-{i}', i)
    else:
        raise ValueError('unsupported format')
    return rows, rejected, [f'{k} ({v} records)' for k, v in sorted(warnings.items())]
