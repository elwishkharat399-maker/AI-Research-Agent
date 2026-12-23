"""Small single-process SQLite repository; atomic session updates across workers."""
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
import json
import sqlite3
import threading
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path):
        self.path = str(Path(path).expanduser().resolve())
        self.lock = threading.RLock()
        try:
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            with self.connect() as conn:
                conn.execute('CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            # Opening an existing DB can succeed read-only. Exercise a real write
            # (including journal creation), then roll it back without saving a row.
            with self.connect() as conn:
                conn.execute('INSERT INTO sessions VALUES (?,?)', (str(uuid4()), '{}'))
                conn.rollback()
        except (OSError, sqlite3.Error) as exc:
            raise RuntimeError(
                f'Cannot initialize writable SQLite database at "{self.path}": {exc}. '
                'Check the database file\'s Windows Read-only attribute and write/modify '
                'permissions on both the file and its parent directory (SQLite writes journals there). '
                'No alternate database was selected.'
            ) from exc
        for session in self.list():
            if session['status'] not in ('queued', 'running') and not session['chat_busy']:
                continue
            def recover(data):
                if data['status'] in ('queued', 'running'):
                    data.update(status='failed', error='The backend restarted during research. Start a new research session.')
                data['chat_busy'] = False
            self.change(session['id'], recover)

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=20)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create(self, mode):
        data = dict(id=str(uuid4()), mode=mode, topic='', depth='deep', domains=[],
                    status='draft', error=None, events=[], plan=None, result=None,
                    documents=[], pdf_sources=[], chat=[], chat_busy=False,
                    saved=False, created_at=now(), updated_at=now())
        with self.lock, self.connect() as conn:
            conn.execute('INSERT INTO sessions VALUES (?,?)', (data['id'], json.dumps(data)))
        return data

    def get(self, session_id):
        with self.lock, self.connect() as conn:
            row = conn.execute('SELECT payload FROM sessions WHERE id=?', (session_id,)).fetchone()
        if not row:
            raise KeyError('Research session not found.')
        return json.loads(row[0])

    def list(self):
        with self.lock, self.connect() as conn:
            rows = conn.execute('SELECT payload FROM sessions').fetchall()
        return sorted([json.loads(row[0]) for row in rows], key=lambda s:s['updated_at'], reverse=True)

    def change(self, session_id, update):
        with self.lock, self.connect() as conn:
            row = conn.execute('SELECT payload FROM sessions WHERE id=?', (session_id,)).fetchone()
            if not row:
                raise KeyError('Research session not found.')
            data = json.loads(row[0])
            update(data)
            data['updated_at'] = now()
            conn.execute('UPDATE sessions SET payload=? WHERE id=?', (json.dumps(data), session_id))
        return data


def public_session(data):
    """Expose useful UI context, not internal document text duplicated in storage."""
    return {key:value for key,value in data.items() if key not in ('pdf_sources', 'chat_busy')}


def summary(data):
    return {key:data[key] for key in ('id','mode','topic','depth','status','saved','created_at','updated_at')}
