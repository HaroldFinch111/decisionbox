"""SQLite 事务、不可变上下文与追加历史记录。"""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier():
    return str(uuid.uuid4())


def encode(value):
    return json.dumps(value, ensure_ascii=False)


def decode(value):
    return json.loads(value)


class Database:
    def __init__(self, directory: Path):
        self.directory = directory
        self.path = directory / 'decisionbox.sqlite3'
        self.files = directory / 'files'
        self.files.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS profile_revisions (
                    revision INTEGER PRIMARY KEY, data TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY, data TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    request_id TEXT NOT NULL UNIQUE, digest TEXT NOT NULL, state TEXT NOT NULL,
                    attempt INTEGER NOT NULL DEFAULT 0, data TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS candidates (
                    id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE, data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS judgments (
                    id TEXT PRIMARY KEY, candidate_id TEXT NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS proposals (
                    id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    state TEXT NOT NULL, data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS experiences (
                    id TEXT PRIMARY KEY, proposal_id TEXT UNIQUE, data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS validations (
                    id TEXT PRIMARY KEY, experience_id TEXT NOT NULL REFERENCES experiences(id) ON DELETE CASCADE,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, kind TEXT NOT NULL,
                    data TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS ix_docs_task ON documents(task_id);
                CREATE INDEX IF NOT EXISTS ix_candidates_task ON candidates(task_id);
                CREATE INDEX IF NOT EXISTS ix_run_state ON runs(state, created_at);
                PRAGMA user_version=1;
            ''')
            db.execute('INSERT OR IGNORE INTO settings VALUES(1, ?)', (encode({
                'mode': 'local', 'api_base': 'https://api.openai.com/v1', 'model': ''
            }),))

    def connect(self):
        db = sqlite3.connect(self.path, timeout=15, factory=ClosingConnection)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    @contextmanager
    def transaction(self):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            yield db

    def profile(self, db=None):
        if db is not None:
            return decode(db.execute('SELECT data FROM profile_revisions ORDER BY revision DESC LIMIT 1').fetchone()[0])
        with self.connect() as connection:
            return self.profile(connection)

    def settings(self):
        with self.connect() as db:
            return decode(db.execute('SELECT data FROM settings WHERE id=1').fetchone()[0])


def event(db, task_id, kind, **data):
    db.execute('INSERT INTO events(task_id,kind,data,created_at) VALUES(?,?,?,?)',
               (task_id, kind, encode(data), now()))


def record(row):
    return decode(row['data']) if row else None


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()
