"""决策箱本地 Web 服务。启动命令见 README。"""

import json
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from .db import Database, decode, encode, event, identifier, now, record
from .extraction import digest
from .materials import parse_file, store_document
from .models import (ConfirmInput, ExperienceUpdate, JudgmentInput, ProfileInput, ProposalInput,
                     RunInput, SelectionInput, SettingsInput, TaskInput, TextInput, ValidationInput)
from .runner import Runner
from .seed import seed

ROOT = Path(__file__).resolve().parents[1]


def ok(data=None):
    return {'code': 0, 'message': 'OK', 'data': data}


class LocalSecurity:
    def __init__(self, app, testing=False):
        self.app, self.testing = app, testing

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        headers = dict(scope['headers'])
        host = headers.get(b'host', b'').decode().split(':')[0].lower()
        origin = headers.get(b'origin', b'').decode()
        allowed = {'127.0.0.1', 'localhost'} | ({'testserver'} if self.testing else set())
        error = None
        if host not in allowed:
            error = (403, '仅允许本机访问。')
        if origin and origin not in {'http://127.0.0.1:8765', 'http://localhost:8765',
                                     'http://127.0.0.1:5173', 'http://localhost:5173'}:
            error = (403, '请求来源不被允许。')
        api = scope['path'].startswith('/api/') and scope['path'] != '/api/health'
        if api and headers.get(b'x-decisionbox-client') != b'local-web':
            error = (403, '请通过决策箱本机界面访问。')
        if api and not self.testing and not scope['path'].startswith('/api/v3/') and scope['path'] not in {'/api/settings', '/api/export'}:
            error = (410, '旧版流程已归档，请使用新版领域对话。')
        if error:
            return await JSONResponse({'detail': error[1]}, status_code=error[0])(scope, receive, send)
        # 在 multipart 解析前限制整个请求，即便使用 chunked 传输也执行实际长度检查。
        if api and scope['method'] in {'POST', 'PUT', 'PATCH'}:
            body = bytearray()
            while True:
                message = await receive()
                if message['type'] == 'http.disconnect':
                    return
                body.extend(message.get('body', b''))
                if len(body) > 11 * 1024 * 1024:
                    return await JSONResponse({'detail': '请求超过 11 MB 上限。'}, status_code=413)(scope, receive, send)
                if not message.get('more_body'):
                    break
            sent = False
            original_receive = receive
            async def bounded_receive():
                nonlocal sent
                if not sent:
                    sent = True
                    return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
                return await original_receive()
            receive = bounded_receive
        async def secured_send(message):
            if message['type'] == 'http.response.start':
                message.setdefault('headers', []).extend([
                    (b'x-content-type-options', b'nosniff'), (b'x-frame-options', b'DENY'),
                    (b'referrer-policy', b'no-referrer'), (b'cache-control', b'no-store'),
                    (b'content-security-policy', b"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")])
            await send(message)
        await self.app(scope, receive, secured_send)


def create_app(data_dir=None, testing=False, start_worker=True, with_seed=False):
    database = Database(Path(data_dir or os.environ.get('DECISIONBOX_DATA', ROOT / 'data')))
    if with_seed:
        seed(database)
    runner = Runner(database)
    agent_runner = None

    @asynccontextmanager
    async def lifespan(app):
        if start_worker:
            agent_runner.start()
            if testing and with_seed:
                runner.start()
        yield
        agent_runner.stop()
        runner.stop()

    app = FastAPI(title='决策箱', version='0.3.0', lifespan=lifespan,
                  docs_url='/api/docs' if testing else None, redoc_url=None)
    app.state.database, app.state.runner = database, runner
    app.add_middleware(LocalSecurity, testing=testing)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return JSONResponse({'detail': '填写内容不符合要求，请检查必填项、文本长度和选项。'}, status_code=422)

    @app.exception_handler(sqlite3.IntegrityError)
    async def integrity_error(request, exc):
        return JSONResponse({'detail': '记录状态已变化，请刷新后重试。'}, status_code=409)

    def get(db, table, item_id):
        # table 来自固定调用点，用户输入只进入 SQL 参数。
        row = db.execute(f'SELECT * FROM {table} WHERE id=?', (item_id,)).fetchone()
        if not row:
            raise HTTPException(404, '所需记录不存在或已删除。')
        return record(row)

    def selected(db, task_id, ids):
        if len(set(ids)) != len(ids):
            raise HTTPException(422, '所选候选不能重复。')
        result = [get(db, 'candidates', item_id) for item_id in ids]
        if any(c['task_id'] != task_id for c in result):
            raise HTTPException(422, '候选不属于当前任务。')
        return result

    @app.get('/api/health')
    def health():
        return ok({'version': app.version, 'storage': 'SQLite', 'mode': database.settings()['mode']})

    @app.get('/api/tasks')
    def list_tasks():
        with database.connect() as db:
            result = []
            for row in db.execute('SELECT * FROM tasks ORDER BY updated_at DESC'):
                item = record(row)
                candidates = [record(c) for c in db.execute('SELECT * FROM candidates WHERE task_id=?', (item['id'],))]
                item.update({'updated_at': row['updated_at'], 'candidate_count': len(candidates),
                             'reviewed_count': sum(c.get('judgment', {}).get('status') is not None for c in candidates if c.get('judgment')),
                             'document_count': db.execute('SELECT count(*) FROM documents WHERE task_id=?', (item['id'],)).fetchone()[0]})
                result.append(item)
            return ok(result)

    @app.post('/api/tasks')
    def create_task(value: TaskInput):
        item = {'id': identifier(), **value.model_dump(), 'is_demo': False, 'created_at': now(), 'updated_at': now()}
        with database.transaction() as db:
            db.execute('INSERT INTO tasks VALUES(?,?,?,?)', (item['id'], encode(item), now(), now()))
            event(db, item['id'], 'task_created', title=item['title'])
        return ok(item)

    @app.get('/api/tasks/{task_id}')
    def task_detail(task_id: str):
        with database.connect() as db:
            item = get(db, 'tasks', task_id)
            item['documents'] = [{k: v for k, v in record(r).items() if k not in ('text', 'segments')}
                                 for r in db.execute('SELECT * FROM documents WHERE task_id=? ORDER BY rowid', (task_id,))]
            item['candidates'] = [record(r) for r in db.execute('SELECT * FROM candidates WHERE task_id=? ORDER BY rowid', (task_id,))]
            item['runs'] = [runner.public(r) for r in db.execute('SELECT * FROM runs WHERE task_id=? ORDER BY created_at DESC', (task_id,))]
            item['proposals'] = [record(r) | {'state': r['state']} for r in db.execute('SELECT * FROM proposals WHERE task_id=? ORDER BY rowid DESC', (task_id,))]
            return ok(item)

    @app.delete('/api/tasks/{task_id}')
    def delete_task(task_id: str):
        with database.transaction() as db:
            get(db, 'tasks', task_id)
            if db.execute("SELECT 1 FROM runs WHERE task_id=? AND state IN ('queued','running')", (task_id,)).fetchone():
                raise HTTPException(409, '请先取消正在进行的提取再删除任务。')
            doc_ids = [r[0] for r in db.execute('SELECT id FROM documents WHERE task_id=?', (task_id,))]
            db.execute('DELETE FROM tasks WHERE id=?', (task_id,))
            db.execute('DELETE FROM events WHERE task_id=?', (task_id,))
        for doc_id in doc_ids:
            (database.files / doc_id).unlink(missing_ok=True)
        return ok()

    @app.post('/api/tasks/{task_id}/texts')
    def add_text(task_id: str, value: TextInput):
        return ok(store_document(database, task_id, value.title, [{'text': value.text}],
                                 value.text.encode('utf-8'), value.title + '.txt', value.source))

    @app.post('/api/tasks/{task_id}/files')
    def add_file(task_id: str, file: UploadFile = File(...)):
        content = file.file.read(10 * 1024 * 1024 + 1)
        parsed = parse_file(content, file.filename or 'file')
        return ok(store_document(database, task_id, file.filename or '上传资料', parsed['pieces'], content,
                                 file.filename or 'file', warnings=parsed['warnings']))

    @app.get('/api/documents/{doc_id}')
    def document(doc_id: str):
        with database.connect() as db:
            return ok(get(db, 'documents', doc_id))

    @app.get('/api/documents/{doc_id}/download')
    def download(doc_id: str):
        with database.connect() as db:
            data = get(db, 'documents', doc_id)
        path = database.files / doc_id
        if not path.exists():
            raise HTTPException(404, '原文件已丢失，可从资料正文恢复文本。')
        return FileResponse(path, filename=data['filename'], media_type='application/octet-stream')

    @app.delete('/api/documents/{doc_id}')
    def delete_document(doc_id: str):
        with database.transaction() as db:
            data = get(db, 'documents', doc_id)
            if db.execute('SELECT 1 FROM runs WHERE task_id=? LIMIT 1', (data['task_id'],)).fetchone():
                raise HTTPException(409, '该任务已建立提取快照。为保留可追溯引用，请删除整个任务，或在新任务中重新导入。')
            db.execute('DELETE FROM documents WHERE id=?', (doc_id,))
            event(db, data['task_id'], 'document_deleted', title=data['title'])
        (database.files / doc_id).unlink(missing_ok=True)
        return ok()

    @app.get('/api/tasks/{task_id}/analysis-preview')
    def preview(task_id: str):
        return ok(runner.preview(task_id))

    @app.post('/api/tasks/{task_id}/runs')
    def analyze(task_id: str, value: RunInput):
        return ok(runner.accept(task_id, value))

    @app.post('/api/runs/{run_id}/cancel')
    def cancel(run_id: str):
        return ok(runner.cancel(run_id))

    @app.put('/api/candidates/{candidate_id}/judgment')
    def judge(candidate_id: str, value: JudgmentInput):
        with database.transaction() as db:
            candidate = get(db, 'candidates', candidate_id)
            if candidate['revision'] != value.expected_revision:
                raise HTTPException(409, '该判断已在其他页面更新，请刷新后重试。')
            judgment = value.model_dump(exclude={'expected_revision'}) | {'id': identifier(), 'created_at': now()}
            db.execute('INSERT INTO judgments VALUES(?,?,?)', (judgment['id'], candidate_id, encode(judgment)))
            candidate.update({'judgment': judgment, 'revision': candidate['revision'] + 1})
            db.execute('UPDATE candidates SET data=? WHERE id=?', (encode(candidate), candidate_id))
            db.execute('UPDATE tasks SET updated_at=? WHERE id=?', (now(), candidate['task_id']))
            event(db, candidate['task_id'], 'judgment_saved', candidate_id=candidate_id, **judgment)
        return ok(candidate)

    @app.post('/api/tasks/{task_id}/compare')
    def compare(task_id: str, value: SelectionInput):
        with database.connect() as db:
            candidates = selected(db, task_id, value.candidate_ids)
            profiles = []
            for revision in sorted({c['profile_revision'] for c in candidates}):
                profiles.append(decode(db.execute('SELECT data FROM profile_revisions WHERE revision=?', (revision,)).fetchone()[0]))
            return ok({'mode': 'local', 'profiles': profiles, 'candidates': candidates,
                       'guidance': '本地对照展示提取时的画像与原文。请检查异同、条件和冲突，再填写自己的整合方案。',
                       'experiment': '建议选择一个小主题试用一周，记录行动、表现、耗时和限制。此建议为固定模板，需自行调整。'})

    @app.post('/api/tasks/{task_id}/proposals')
    def proposal(task_id: str, value: ProposalInput):
        with database.transaction() as db:
            candidates = selected(db, task_id, value.candidate_ids)
            if any(not c.get('judgment') or not c['judgment']['status'] for c in candidates):
                raise HTTPException(422, '请先为所选候选保存判断，再创建经验草案。')
            item = value.model_dump() | {'id': identifier(), 'task_id': task_id, 'revision': 1,
                                        'candidates': candidates, 'profile_revision': database.profile(db)['revision'],
                                        'created_at': now()}
            db.execute('INSERT INTO proposals VALUES(?,?,?,?)', (item['id'], task_id, 'draft', encode(item)))
            event(db, task_id, 'proposal_created', proposal_id=item['id'], title=item['title'])
        return ok(item | {'state': 'draft'})

    @app.post('/api/proposals/{proposal_id}/confirm')
    def confirm(proposal_id: str, value: ConfirmInput):
        with database.transaction() as db:
            item = get(db, 'proposals', proposal_id)
            existing = db.execute('SELECT * FROM experiences WHERE proposal_id=?', (proposal_id,)).fetchone()
            if existing:
                return ok(record(existing))
            if db.execute('SELECT state FROM proposals WHERE id=?', (proposal_id,)).fetchone()[0] != 'draft':
                raise HTTPException(409, '这份草案已归档，请重新建立草案。')
            if item['revision'] != value.expected_revision or item['profile_revision'] != value.profile_revision or database.profile(db)['revision'] != value.profile_revision:
                raise HTTPException(409, '草案或画像版本已变化，请重新对照并生成草案。')
            # 用户已更改判断时，不保存旧判断生成的草案。
            if any(get(db, 'candidates', c['id'])['revision'] != c['revision'] for c in item['candidates']):
                raise HTTPException(409, '候选判断已变化，请重新生成草案。')
            if item['status'] == 'verified' and not value.verified_ack:
                raise HTTPException(422, '已验证经验需要你明确确认已经亲自实践，并了解适用范围。')
            result = {k: v for k, v in item.items() if k not in ('id', 'revision')}
            result.update({'id': identifier(), 'proposal_id': proposal_id, 'revision': 1, 'confirmed_at': now(),
                           'confirmation_id': value.request_id, 'history': []})
            db.execute('INSERT INTO experiences VALUES(?,?,?)', (result['id'], proposal_id, encode(result)))
            db.execute("UPDATE proposals SET state='confirmed' WHERE id=?", (proposal_id,))
            event(db, item['task_id'], 'experience_confirmed', experience_id=result['id'], title=result['title'], status=result['status'])
        return ok(result)

    @app.get('/api/experiences')
    def experiences():
        with database.connect() as db:
            return ok([record(r) for r in db.execute('SELECT * FROM experiences ORDER BY rowid DESC')])

    @app.get('/api/experiences/{experience_id}')
    def experience(experience_id: str):
        with database.connect() as db:
            item = get(db, 'experiences', experience_id)
            item['validations'] = [record(r) for r in db.execute('SELECT * FROM validations WHERE experience_id=? ORDER BY rowid DESC', (experience_id,))]
        return ok(item)

    @app.put('/api/experiences/{experience_id}')
    def update_experience(experience_id: str, value: ExperienceUpdate):
        with database.transaction() as db:
            item = get(db, 'experiences', experience_id)
            if item['revision'] != value.expected_revision:
                raise HTTPException(409, '经验已经更新，请刷新后重试。')
            if value.status == 'verified' and not value.verified_ack:
                raise HTTPException(422, '请明确确认已经亲自实践。')
            old = {k: item[k] for k in ('revision', 'title', 'content', 'conditions', 'status')}
            item['history'].append(old | {'changed_at': now()})
            item.update(value.model_dump(exclude={'expected_revision', 'verified_ack'}))
            item.update({'revision': item['revision'] + 1, 'updated_at': now()})
            db.execute('UPDATE experiences SET data=? WHERE id=?', (encode(item), experience_id))
            event(db, item['task_id'], 'experience_updated', experience_id=experience_id, revision=item['revision'])
        return ok(item)

    @app.delete('/api/experiences/{experience_id}')
    def delete_experience(experience_id: str):
        with database.transaction() as db:
            item = get(db, 'experiences', experience_id)
            db.execute('DELETE FROM experiences WHERE id=?', (experience_id,))
            db.execute("UPDATE proposals SET state='archived' WHERE id=?", (item['proposal_id'],))
            event(db, item['task_id'], 'experience_deleted', title=item['title'])
        return ok()

    @app.post('/api/experiences/{experience_id}/validations')
    def validate_experience(experience_id: str, value: ValidationInput):
        item = value.model_dump() | {'id': identifier(), 'experience_id': experience_id, 'created_at': now()}
        with database.transaction() as db:
            experience = get(db, 'experiences', experience_id)
            db.execute('INSERT INTO validations VALUES(?,?,?)', (item['id'], experience_id, encode(item)))
            event(db, experience['task_id'], 'validation_added', experience_id=experience_id, conclusion=item['conclusion'])
        return ok(item)

    @app.get('/api/profile')
    def profile():
        return ok(database.profile())

    @app.get('/api/profile/history')
    def profile_history():
        with database.connect() as db:
            return ok([record(r) for r in db.execute('SELECT data FROM profile_revisions ORDER BY revision DESC')])

    @app.put('/api/profile')
    def save_profile(value: ProfileInput):
        with database.transaction() as db:
            previous = database.profile(db)
            if previous['revision'] != value.expected_revision:
                raise HTTPException(409, '画像已更新，请刷新后重新编辑。')
            if len({e.id for e in value.entries}) != len(value.entries):
                raise HTTPException(422, '画像条目标识不能重复。')
            old = {e['id']: e for e in previous['entries']}
            entries = []
            for entry in value.entries:
                data = entry.model_dump()
                source = old.get(entry.id, {}).get('source', '用户手动创建') if entry.is_demo else '用户手动确认'
                entries.append(data | {'source': source, 'confirmed': not entry.is_demo, 'updated_at': now()})
            result = {'revision': previous['revision'] + 1, 'entries': entries, 'created_at': now()}
            db.execute('INSERT INTO profile_revisions VALUES(?,?,?)', (result['revision'], encode(result), now()))
            event(db, None, 'profile_updated', revision=result['revision'])
        return ok(result)

    @app.get('/api/tasks/{task_id}/history')
    def history(task_id: str):
        with database.connect() as db:
            get(db, 'tasks', task_id)
            return ok([{'id': r['id'], 'kind': r['kind'], 'data': decode(r['data']), 'created_at': r['created_at']}
                       for r in db.execute('SELECT * FROM events WHERE task_id=? ORDER BY id DESC', (task_id,))])

    @app.get('/api/settings')
    def settings():
        return ok(database.settings() | {'has_key': bool(runner.key()), 'storage': str(database.directory.resolve())})

    @app.put('/api/settings')
    def save_settings(value: SettingsInput):
        try:
            parts = urlsplit(value.api_base)
            parts.port
        except ValueError:
            raise HTTPException(422, 'API 地址格式不正确，请检查域名和端口。') from None
        local = parts.hostname in {'localhost', '127.0.0.1', '::1'}
        if any(ord(c) < 33 for c in value.api_base) or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or (parts.scheme != 'https' and not (parts.scheme == 'http' and local)):
            raise HTTPException(422, 'API 地址应使用 HTTPS，本机服务可使用 HTTP。请勿在地址中包含密钥或查询参数。')
        data = value.model_dump(exclude={'api_key', 'clear_key'})
        path = database.directory / 'api-key.txt'
        with database.transaction() as db:
            if (testing and db.execute("SELECT 1 FROM runs WHERE state IN ('queued','running')").fetchone()) or db.execute("SELECT 1 FROM agent_jobs WHERE state IN ('queued','running')").fetchone():
                raise HTTPException(409, '请等待提取完成或先取消，再修改模型设置。')
            if value.clear_key:
                path.unlink(missing_ok=True)
            elif value.api_key:
                path.write_text(value.api_key, encoding='utf-8')
                if os.name != 'nt':
                    path.chmod(0o600)
            db.execute('UPDATE settings SET data=? WHERE id=1', (encode(data),))
        return settings()

    @app.get('/api/export')
    def export():
        with database.transaction() as db:
            tables = ('tasks', 'documents', 'runs', 'candidates', 'judgments', 'proposals', 'experiences', 'validations', 'profile_revisions')
            data = {t: [dict(r) for r in db.execute(f'SELECT * FROM {t}')] for t in tables}
            data['events'] = [dict(r) for r in db.execute('SELECT * FROM events')]
        return JSONResponse({'format': 'decisionbox-1', 'exported_at': now(), 'data': data,
                             'note': '包含规范化正文和审阅记录，不含 API 密钥、原始二进制文件。原文件可分别下载。'},
                            headers={'Content-Disposition': 'attachment; filename="decisionbox-export.json"'})

    from .agent_api import install
    agent_runner = install(app, database)

    @app.get('/{path:path}')
    def frontend(path: str):
        if path.startswith('api/'):
            raise HTTPException(404, '接口不存在。')
        folder = ROOT / 'frontend' / 'dist'
        target = (folder / path).resolve()
        if target.is_relative_to(folder.resolve()) and target.is_file():
            return FileResponse(target)
        if (folder / 'index.html').exists():
            return FileResponse(folder / 'index.html')
        return JSONResponse({'detail': '前端尚未构建，请运行启动脚本。'}, status_code=503)

    return app
