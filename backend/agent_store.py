"""Domain-scoped v0.3 storage. Legacy tables and API credentials remain untouched."""
import re
from pathlib import Path
from fastapi import HTTPException
from .db import decode, encode, identifier, now

DOMAIN_SPECS = [
    ('postgrad', '考研', '把备考资料，变成适合自己的方法。',
     '关注报考条件、院校与专业选择、考试科目、复习方法、时间成本、失败反例和信息时效。区分个人经验与招生政策，未知的用户目标、基础和时间预算不得推断。'),
    ('abroad', '留学', '从申请信息中，找到值得考虑的路径。',
     '关注项目适配、申请条件、预算、时间线、语言要求、资助、签证和信息年份。区分官方规定与个人经验，不推断用户成绩、国籍或财务情况。'),
    ('eda', 'AI for EDA', '读懂技术资料，积累可复用的工程判断。',
     '关注AI辅助电子设计自动化的方法、工具链、实验设置、数据集、指标、可复现性、PPA权衡、适用工艺和局限。区分论文主张、实验结果和工程推断，不假定用户已有硬件或能力。'),
]


def migrate(database):
    with database.connect() as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='agent_domains'").fetchone()
        if not exists and (db.execute('SELECT count(*) FROM tasks').fetchone()[0] or db.execute('SELECT count(*) FROM profile_revisions').fetchone()[0]):
            folder = database.directory / 'backups'
            folder.mkdir(exist_ok=True)
            import sqlite3
            with sqlite3.connect(folder / 'before-v0.3.sqlite3') as backup:
                db.backup(backup)
        db.executescript('''
            CREATE TABLE IF NOT EXISTS agent_domains(id TEXT PRIMARY KEY, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS agent_conversations(
                id TEXT PRIMARY KEY, domain_id TEXT NOT NULL REFERENCES agent_domains(id),
                data TEXT NOT NULL, updated_at TEXT NOT NULL,
                UNIQUE(id, domain_id));
            CREATE TABLE IF NOT EXISTS agent_records(
                id TEXT PRIMARY KEY, domain_id TEXT NOT NULL REFERENCES agent_domains(id),
                conversation_id TEXT, kind TEXT NOT NULL, data TEXT NOT NULL, created_at TEXT NOT NULL,
                FOREIGN KEY(conversation_id,domain_id) REFERENCES agent_conversations(id,domain_id));
            CREATE INDEX IF NOT EXISTS ix_agent_records_scope ON agent_records(domain_id,conversation_id,kind);
            CREATE TABLE IF NOT EXISTS agent_jobs(
                id TEXT PRIMARY KEY, domain_id TEXT NOT NULL, conversation_id TEXT NOT NULL,
                request_id TEXT NOT NULL UNIQUE, digest TEXT NOT NULL,
                state TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 0,
                data TEXT NOT NULL, created_at TEXT NOT NULL,
                FOREIGN KEY(conversation_id,domain_id) REFERENCES agent_conversations(id,domain_id));
            CREATE INDEX IF NOT EXISTS ix_agent_jobs_state ON agent_jobs(state,created_at);
            PRAGMA user_version=3;
        ''')
        for key, name, subtitle, instruction in DOMAIN_SPECS:
            db.execute('INSERT OR IGNORE INTO agent_domains VALUES(?,?)', (key, encode({
                'id': key, 'name': name, 'subtitle': subtitle, 'instruction': instruction,
                'knowledge_revision': 0, 'rule_revision': 0, 'rules': [], 'improvement_paused': False,
            })))


def domain(db, domain_id):
    row = db.execute('SELECT data FROM agent_domains WHERE id=?', (domain_id,)).fetchone()
    if not row:
        raise HTTPException(404, '领域不存在。')
    return decode(row[0])


def save_domain(db, value):
    db.execute('UPDATE agent_domains SET data=? WHERE id=?', (encode(value), value['id']))


def conversation(db, domain_id, conversation_id):
    domain(db, domain_id)
    row = db.execute('SELECT data FROM agent_conversations WHERE domain_id=? AND id=?', (domain_id, conversation_id)).fetchone()
    if not row:
        raise HTTPException(404, '当前领域中没有这段对话。')
    return decode(row[0])


def records(db, domain_id, kind, conversation_id=None):
    sql, params = 'SELECT data FROM agent_records WHERE domain_id=? AND kind=?', [domain_id, kind]
    if conversation_id is not None:
        sql += ' AND conversation_id=?'
        params.append(conversation_id)
    return [decode(r[0]) for r in db.execute(sql + ' ORDER BY created_at,id', params)]


def get_record(db, domain_id, record_id, kind=None):
    row = db.execute('SELECT kind,data FROM agent_records WHERE domain_id=? AND id=?', (domain_id, record_id)).fetchone()
    if not row or (kind and row[0] != kind):
        raise HTTPException(404, '当前领域中没有这条记录。')
    return decode(row[1])


def insert(db, domain_id, kind, value, conversation_id=None):
    value = {'id': identifier(), 'created_at': now(), **value, 'domain_id': domain_id}
    db.execute('INSERT INTO agent_records VALUES(?,?,?,?,?,?)',
               (value['id'], domain_id, conversation_id, kind, encode(value), value['created_at']))
    return value


def update(db, value):
    db.execute('UPDATE agent_records SET data=? WHERE id=? AND domain_id=?', (encode(value), value['id'], value['domain_id']))


def touch(db, value):
    value['updated_at'] = now()
    db.execute('UPDATE agent_conversations SET data=?,updated_at=? WHERE id=? AND domain_id=?',
               (encode(value), value['updated_at'], value['id'], value['domain_id']))


def knowledge(db, domain_id):
    return [k for k in records(db, domain_id, 'knowledge') if not k.get('deleted')]


def revision(db, state, reason):
    state['knowledge_revision'] += 1
    insert(db, state['id'], 'knowledge_history', {
        'revision': state['knowledge_revision'], 'reason': reason, 'entries': knowledge(db, state['id'])})
    save_domain(db, state)


def clean_filename(name):
    return re.sub(r'[\x00-\x1f]', '', Path(name.replace('\\', '/')).name)[:160] or '资料.txt'
