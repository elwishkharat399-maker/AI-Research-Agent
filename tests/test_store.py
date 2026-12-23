"""Persistence and startup regression tests; all databases are temporary."""
import json
import os
import sqlite3
import stat

import pytest
from fastapi.testclient import TestClient

import backend.main as main
from backend.services.store import Store


def rows(path):
    with sqlite3.connect(path) as connection:
        return connection.execute('SELECT id, payload FROM sessions ORDER BY id').fetchall()


def test_initialization_creates_parent_schema_and_no_probe_session(tmp_path):
    path = tmp_path / 'nested' / 'data' / 'research.db'
    store = Store(path)
    assert store.path == str(path.resolve())
    assert path.is_file()
    assert store.list() == []
    with sqlite3.connect(path) as connection:
        assert connection.execute('PRAGMA quick_check').fetchone()[0] == 'ok'


def test_create_and_save_commit_and_survive_reopening(tmp_path):
    path = tmp_path / 'research.db'
    store = Store(path)
    created = store.create('demo')
    store.change(created['id'], lambda d: d.update(topic='Persistence check', saved=True))
    persisted = json.loads(rows(path)[0][1])
    assert persisted['topic'] == 'Persistence check' and persisted['saved'] is True
    assert Store(path).get(created['id']) == persisted


def test_failed_transaction_rolls_back_and_releases_connection(tmp_path):
    path = tmp_path / 'research.db'
    store = Store(path)
    created = store.create('demo')
    before = rows(path)
    with pytest.raises(RuntimeError, match='abort'):
        with store.connect() as connection:
            connection.execute('UPDATE sessions SET payload=? WHERE id=?', ('{}', created['id']))
            raise RuntimeError('abort this transaction')
    assert rows(path) == before
    assert store.change(created['id'], lambda d: d.update(saved=True))['saved'] is True


def test_startup_write_probe_preserves_existing_session_payloads(tmp_path):
    path = tmp_path / 'existing.db'
    store = Store(path)
    for _ in range(3):
        store.create('demo')
    before = rows(path)
    Store(path)
    assert rows(path) == before


@pytest.mark.skipif(os.name != 'nt', reason='Windows file Read-only attribute regression')
def test_windows_readonly_database_fails_early_and_can_be_repaired_in_place(tmp_path):
    path = tmp_path / 'existing.db'
    store = Store(path)
    original = store.create('demo')
    before = rows(path)
    path.chmod(stat.S_IREAD)
    try:
        with pytest.raises(RuntimeError, match='Cannot initialize writable SQLite database') as error:
            Store(path)
        assert str(path) in str(error.value)
        assert isinstance(error.value.__cause__, sqlite3.OperationalError)
        assert error.value.__cause__.sqlite_errorcode == sqlite3.SQLITE_READONLY
        assert rows(path) == before
        assert sorted(p.name for p in tmp_path.iterdir()) == ['existing.db']
    finally:
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
    reopened = Store(path)
    assert reopened.get(original['id']) == original
    assert reopened.create('demo')['id'] != original['id']


def test_parent_creation_failure_is_actionable_without_fallback(tmp_path):
    parent = tmp_path / 'not-a-directory'
    parent.write_text('keep this file', encoding='utf-8')
    with pytest.raises(RuntimeError, match='parent directory') as error:
        Store(parent / 'research.db')
    assert str(parent) in str(error.value)
    assert parent.read_text(encoding='utf-8') == 'keep this file'


@pytest.mark.parametrize('configured', [None, '', '   ', 'data/research.db'])
def test_config_paths_are_rooted_at_project_not_cwd(tmp_path, monkeypatch, configured):
    root, elsewhere = tmp_path / 'project', tmp_path / 'elsewhere'
    root.mkdir()
    elsewhere.mkdir()
    monkeypatch.setattr(main, 'ROOT', root)
    monkeypatch.chdir(elsewhere)
    if configured is None:
        monkeypatch.delenv('DATABASE_PATH', raising=False)
    else:
        monkeypatch.setenv('DATABASE_PATH', configured)
    assert main.resolve_database_path() == root / 'data' / 'research.db'
    absolute = tmp_path / 'explicit.db'
    assert main.resolve_database_path(absolute) == absolute
    assert main.resolve_database_path('other.db') == root / 'other.db'


def test_api_uses_configured_database_and_persists_new_session(tmp_path, monkeypatch):
    root = tmp_path / 'project'
    monkeypatch.setattr(main, 'ROOT', root)
    monkeypatch.setenv('DATABASE_PATH', 'custom/research.db')
    with TestClient(main.create_app()) as client:
        assert client.get('/api/health').status_code == 200
        assert client.get('/api/config').status_code == 200
        response = client.post('/api/sessions', json={'mode': 'demo'})
        assert response.status_code == 201
        session_id = response.json()['id']
        assert client.app.state.store.path == str(root / 'custom' / 'research.db')
    assert Store(root / 'custom' / 'research.db').get(session_id)['mode'] == 'demo'
