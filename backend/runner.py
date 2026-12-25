"""SQLite 持久队列、原子领取、取消及执行代次隔离。单进程部署。"""

import threading
import json
from fastapi import HTTPException
from .db import decode, encode, event, identifier, now, record
from .extraction import api_extract, api_payload, digest, local_extract, validate_output


class Runner:
    def __init__(self, database):
        self.database = database
        self.stopped = threading.Event()
        self.wake = threading.Event()
        self.thread = None

    def snapshot(self, db, task_id):
        task = record(db.execute('SELECT * FROM tasks WHERE id=?', (task_id,)).fetchone())
        if not task:
            raise HTTPException(404, '审阅任务不存在。')
        documents = [record(r) for r in db.execute('SELECT * FROM documents WHERE task_id=? ORDER BY rowid', (task_id,))]
        if not documents:
            raise HTTPException(422, '请先添加至少一份资料。')
        settings = decode(db.execute('SELECT data FROM settings WHERE id=1').fetchone()[0])
        feedback = []
        for row in db.execute('SELECT data FROM candidates WHERE task_id=?', (task_id,)):
            c = record(row)
            judgment = c.get('judgment')
            if judgment and judgment.get('feedback_use_consent'):
                feedback.append({'claim': c['claim'], 'judgment': judgment})
        return {'task': task, 'profile': self.database.profile(db), 'documents': documents,
                'settings': settings, 'feedback': feedback[-30:]}

    def preview(self, task_id):
        with self.database.transaction() as db:
            snapshot = self.snapshot(db, task_id)
        return self.preview_for(snapshot)

    def preview_for(self, snapshot):
        from urllib.parse import urlsplit
        return {'digest': digest(snapshot), 'mode': snapshot['settings']['mode'],
                'destination': urlsplit(snapshot['settings']['api_base']).netloc,
                'model': snapshot['settings']['model'],
                'documents': [{'id': d['id'], 'title': d['title'], 'characters': len(d['text'])} for d in snapshot['documents']],
                'profile_revision': snapshot['profile']['revision'], 'profile_entries': len(snapshot['profile']['entries']),
                'feedback_count': len(snapshot['feedback']),
                'characters': sum(len(d['text']) for d in snapshot['documents']),
                'payload_characters': len(json.dumps(api_payload(snapshot), ensure_ascii=False)),
                'scope': '当前问题、任务补充、当前完整画像、所有已导入资料正文和允许后续使用的任务反馈。原始二进制文件不发送。'}

    def accept(self, task_id, request):
        submission = digest({'task_id': task_id, **request.model_dump()})
        with self.database.transaction() as db:
            existing = db.execute('SELECT * FROM runs WHERE request_id=?', (request.request_id,)).fetchone()
            if existing:
                if existing['digest'] != submission:
                    raise HTTPException(409, '同一请求标识对应的参数不同，请刷新后重试。')
                return self.public(existing)
            snapshot = self.snapshot(db, task_id)
            if db.execute("SELECT 1 FROM runs WHERE task_id=? AND state IN ('queued','running')", (task_id,)).fetchone():
                raise HTTPException(409, '当前任务已有提取正在进行。')
            if snapshot['settings']['mode'] == 'api':
                if not request.consent or request.preview_digest != digest(snapshot):
                    raise HTTPException(409, '资料或设置已变化，请重新查看发送范围并确认。')
                if not snapshot['settings']['model'] or not self.key():
                    raise HTTPException(422, '请先在设置中填写模型名称和 API 密钥。')
                if self.preview_for(snapshot)['payload_characters'] > 60000:
                    raise HTTPException(422, 'API 基础版每次输入总量最多 6 万字符，含正文、画像、反馈和结构信息。请拆分任务或精简画像。')
            run_id = identifier()
            data = {'id': run_id, 'task_id': task_id, 'mode': snapshot['settings']['mode'],
                    'snapshot': snapshot, 'created_at': now(), 'error': '', 'candidate_count': 0}
            db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?)',
                       (run_id, task_id, request.request_id, submission, 'queued', 0, encode(data), now()))
            event(db, task_id, 'analysis_accepted', run_id=run_id, mode=data['mode'], profile_revision=snapshot['profile']['revision'])
            row = db.execute('SELECT * FROM runs WHERE id=?', (run_id,)).fetchone()
        self.wake.set()
        return self.public(row)

    @staticmethod
    def public(row):
        data = record(row)
        return {k: v for k, v in data.items() if k != 'snapshot'} | {'state': row['state'], 'attempt': row['attempt']}

    def key(self):
        path = self.database.directory / 'api-key.txt'
        return path.read_text(encoding='utf-8').strip() if path.exists() else ''

    def recover(self):
        with self.database.transaction() as db:
            for row in db.execute("SELECT * FROM runs WHERE state='running'").fetchall():
                data = record(row)
                retry = data['mode'] == 'local' and row['attempt'] < 2
                data['error'] = '' if retry else '上次执行被中断。为避免重复发送，请确认后手动重新提取。'
                db.execute('UPDATE runs SET state=?,data=? WHERE id=?',
                           ('queued' if retry else 'failed', encode(data), row['id']))
                event(db, row['task_id'], 'analysis_recovered', run_id=row['id'], requeued=retry)

    def process_one(self):
        with self.database.transaction() as db:
            row = db.execute("SELECT * FROM runs WHERE state='queued' ORDER BY created_at LIMIT 1").fetchone()
            if not row:
                return False
            run = record(row)
            attempt = row['attempt'] + 1
            db.execute("UPDATE runs SET state='running',attempt=? WHERE id=?", (attempt, row['id']))
        try:
            snapshot = run['snapshot']
            output = local_extract(snapshot) if run['mode'] == 'local' else api_extract(snapshot, self.key())
            candidates = validate_output(output, snapshot)
            error = ''
        except Exception as exc:
            # 仅暴露人工撰写的错误，绝不透出提供商响应、密钥或堆栈。
            error = str(exc) if type(exc) is ValueError else '提取未完成。请检查网络、模型格式和资料，或切换本地规则模式。'
            candidates = []
        with self.database.transaction() as db:
            live = db.execute('SELECT * FROM runs WHERE id=?', (row['id'],)).fetchone()
            if not live or live['state'] != 'running' or live['attempt'] != attempt:
                return True
            for item in candidates:
                item.update({'id': identifier(), 'task_id': row['task_id'], 'run_id': row['id'],
                             'mode': run['mode'], 'profile_revision': snapshot['profile']['revision'],
                             'revision': 1, 'judgment': None, 'created_at': now()})
                db.execute('INSERT INTO candidates VALUES(?,?,?,?)', (item['id'], row['task_id'], row['id'], encode(item)))
            run.update({'error': error, 'candidate_count': len(candidates), 'finished_at': now()})
            state = 'failed' if error else 'succeeded'
            db.execute('UPDATE runs SET state=?,data=? WHERE id=?', (state, encode(run), row['id']))
            event(db, row['task_id'], 'analysis_' + state, run_id=row['id'], candidate_count=len(candidates))
        return True

    def cancel(self, run_id):
        with self.database.transaction() as db:
            row = db.execute('SELECT * FROM runs WHERE id=?', (run_id,)).fetchone()
            if not row:
                raise HTTPException(404, '提取记录不存在。')
            if row['state'] in ('queued', 'running'):
                db.execute("UPDATE runs SET state='cancelled',attempt=attempt+1 WHERE id=?", (run_id,))
                event(db, row['task_id'], 'analysis_cancelled', run_id=run_id)
            return self.public(db.execute('SELECT * FROM runs WHERE id=?', (run_id,)).fetchone())

    def start(self):
        self.recover()
        def loop():
            while not self.stopped.is_set():
                try:
                    if self.process_one():
                        continue
                except Exception:
                    # 本线程当前执行已经结束，恢复未提交状态。云端任务不自动重发。
                    try:
                        self.recover()
                    except Exception:
                        pass
                self.wake.wait(1)
                self.wake.clear()
        self.thread = threading.Thread(target=loop, name='decisionbox-runner', daemon=True)
        self.thread.start()

    def stop(self):
        self.stopped.set()
        self.wake.set()
        if self.thread:
            self.thread.join(timeout=2)
