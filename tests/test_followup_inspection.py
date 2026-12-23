"""The local diagnostic exporter must never write a user session or load keys."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from scripts.inspect_followup_retrieval import inspect_saved_followup


def database(tmp_path, source_id='S1', passage=None):
    path = tmp_path / 'saved.db'
    passage = passage or 'Small samples limit generalization. The estimates should be interpreted cautiously.'
    location = 'https://user:credential@journal.example/paper?api_key=private-token&study=1'
    chunk = {'chunk_id': source_id + ':50000-50082', 'source_id': source_id,
             'start': 50000, 'end': 50082, 'section': 'Limitations', 'location': location, 'score': 0.1}
    session = {'result': {'report': 'Do not export the private report.',
                          'sources': [{'id': 'S1', 'text': 'Legacy summary.'}]},
               'chat': [{'role': 'user', 'content': 'Do not export the question.'},
                        {'role': 'assistant', 'content': 'Do not export the generated answer.',
                         'evidence': '[S1] Private header (' + location + ')\n' + passage,
                         'diagnostics': {'decision': 'model_abstained',
                                         'retrieval': {'selected_chunks': [chunk]},
                                         'fetches': [{'source_id': 'S1', 'status': 'refreshed', 'retrieved_bytes': 99932}]}}]}
    with sqlite3.connect(path) as connection:
        connection.execute('CREATE TABLE sessions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        connection.execute('INSERT INTO sessions VALUES (?, ?)', ('session-fixture', json.dumps(session)))
    return path, passage


def test_diagnostic_command_exports_actual_saved_passage_without_keys_or_writes(tmp_path, monkeypatch):
    path, passage = database(tmp_path)
    before = hashlib.sha256(path.read_bytes()).digest()
    monkeypatch.setenv('TAVILY_API_KEY', 'private-environment-value')
    script = Path(__file__).resolve().parents[1] / 'scripts' / 'inspect_followup_retrieval.py'
    run = subprocess.run([sys.executable, str(script), '--db', str(path), '--session-id', 'session-fixture'],
                         capture_output=True, text=True, timeout=20, check=True)
    data = json.loads(run.stdout)
    assert data['selected_passages'][0]['text'] == passage
    assert data['selected_passages'][0]['location'] == 'https://journal.example/paper?study=1'
    assert data['selected_passages'][0]['stored_source_bytes'] == len('Legacy summary.')
    assert data['diagnostics']['fetches'][0]['retrieved_bytes'] == 99932
    assert 'not persisted' in data['note']
    assert not any(value in run.stdout for value in ['private-environment-value', 'credential', 'private-token',
                                                     'Do not export', 'Private header'])
    assert hashlib.sha256(path.read_bytes()).digest() == before


def test_diagnostic_export_cannot_misattribute_evidence_to_different_chunk(tmp_path):
    path, _ = database(tmp_path, 'S2')
    with pytest.raises(ValueError, match='do not correspond'):
        inspect_saved_followup(path, 'session-fixture')


def test_missing_database_is_not_created_by_diagnostic_export(tmp_path):
    path = tmp_path / 'missing.db'
    with pytest.raises(sqlite3.OperationalError):
        inspect_saved_followup(path, 'session-fixture')
    assert not path.exists()


def test_diagnostic_json_preserves_scientific_unicode_on_legacy_windows_terminal(tmp_path, monkeypatch):
    passage = 'The measurements use μg and β coefficients. Estimates remain uncertain.'
    path, _ = database(tmp_path, passage=passage)
    monkeypatch.setenv('PYTHONIOENCODING', 'ascii')
    script = Path(__file__).resolve().parents[1] / 'scripts' / 'inspect_followup_retrieval.py'
    run = subprocess.run([sys.executable, str(script), '--db', str(path), '--session-id', 'session-fixture'],
                         capture_output=True, text=True, timeout=20)
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout)['selected_passages'][0]['text'] == passage
