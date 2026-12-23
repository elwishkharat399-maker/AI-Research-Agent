"""Read-only export of the actual evidence sent in a saved follow-up.

No provider calls, .env loading, report updates or database migrations. This
exports selected passages, not the full refreshed article (which is not cached).
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research_agent.core import Source
from research_agent.followup import diagnostic_location
from research_agent.context import byte_size


def safe_text(text):
    # Strip URL credentials and secret query parameters, including legacy URLs
    # embedded in passages. Never inspect environment variables or key files.
    return re.sub(r'https?://[^\s<>]+', lambda m: diagnostic_location(
        Source('', '', m.group(), '', kind='web')), text)


def safe_value(value):
    if isinstance(value, str):
        return safe_text(value)
    if isinstance(value, dict):
        return {key: safe_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [safe_value(item) for item in value]
    return value


def inspect_saved_followup(database, session_id):
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        row = connection.execute('SELECT payload FROM sessions WHERE id=?', (session_id,)).fetchone()
    if not row:
        raise ValueError('The session is not present in this database.')
    session = json.loads(row[0])
    messages = [(index, message) for index, message in enumerate(session.get('chat', []))
                if message.get('role') == 'assistant' and message.get('diagnostics')]
    if not messages:
        raise ValueError('No saved follow-up evidence with retrieval diagnostics exists in this session.')
    index, message = messages[-1]
    diagnostics = message['diagnostics']
    retrieval = diagnostics.get('retrieval', {})
    chunks = retrieval.get('selected_chunks', [])
    passages = list(re.finditer(r'^\[(S\d+)\] [^\n]*\n(.*?)(?=^\[S\d+\] |\Z)',
                                message.get('evidence', ''), re.MULTILINE | re.DOTALL))
    if len(chunks) != len(passages) or any(c['source_id'] != m.group(1) for c, m in zip(chunks, passages)):
        raise ValueError('The saved evidence and selected-chunk diagnostics do not correspond; offsets cannot be attributed safely.')
    sources = {s['id']: s for s in (session.get('result') or {}).get('sources', session.get('pdf_sources', []))}
    exported = []
    for chunk, match in zip(chunks, passages):
        source = sources.get(chunk['source_id'], {})
        text = match.group(2).strip().replace('\\[', '[').replace('\\]', ']').replace('\\【', '【').replace('\\】', '】')
        exported.append({**chunk, 'text': text, 'stored_source_bytes': byte_size(source.get('text', ''))})
    # These fields describe engineering decisions, not independent support.
    fields = ['decision', 'resolution', 'resolved_source_ids', 'fetches', 'retrieval']
    return safe_value({'assistant_message_index': index,
                       'diagnostics': {key: diagnostics[key] for key in fields if key in diagnostics},
                       'selected_passages': exported,
                       'note': 'Offsets refer to the evidence source used for this answer. Refreshed full text is not persisted; stored text can differ. URL authentication fields are redacted. No scientific support is certified.'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default='data/research.db', help='Path to the local session database (opened read-only).')
    parser.add_argument('--session-id', required=True)
    args = parser.parse_args()
    try:
        # JSON escapes preserve Unicode on Windows terminals with legacy code
        # pages; parsing the export restores the exact scientific characters.
        print(json.dumps(inspect_saved_followup(args.db, args.session_id), indent=2))
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        # Do not print raw DB paths, payloads, provider responses or exceptions.
        parser.exit(1, 'Unable to export saved evidence: ' + type(error).__name__ + '. Check the database path and session ID.\n')


if __name__ == '__main__':
    main()
