"""Durable domain-bound jobs. Adapted architecture from the upstream tutor/ai_runs services.
See THIRD_PARTY_NOTICES.md for the LicenseRef-MITNC-1.0 reference license.
"""
import threading
import json
from fastapi import HTTPException
from . import agent_store as store
from . import agent_model as model
from .db import decode, encode, identifier, now
from .extraction import digest

EXTRACT = '''逐段阅读本批资料，结合当前领域知识与个人知识，提取所有值得考虑的候选。不要固定条数或取前几段，不为凑数生成摘要。
保留条件性有用、冲突、不确定与画像外的重要反例，合并重复内容，省略明显无关内容。previous_candidates列出先前批次的观点，完全重复且条件相同的观点不必重复，条件或结论不同则保留。没有候选时返回空数组。
quote须逐字来自segment_id对应text。claim为简明观点，paraphrase为转述，inference单独写你的推断，relevance说明关联。
不要把原文声明当作已核实事实，保留适用条件、限制和不确定性。reviewed_segment_ids须包含本批全部片段编号。
当前批次可能只占整份资料的一部分，不得宣称未收到的其他片段已经处理。'''

class AgentRunner:
    def __init__(self, database):
        self.database = database
        self.stopping = threading.Event()
        self.wakeup = threading.Event()
        self.thread = None

    def key(self):
        path = self.database.directory / 'api-key.txt'
        return path.read_text(encoding='utf-8').strip() if path.exists() else ''

    def start(self):
        self.recover()
        self.thread = threading.Thread(target=self.loop, daemon=True, name='domain-agent-worker')
        self.thread.start()

    def stop(self):
        self.stopping.set()
        self.wakeup.set()
        if self.thread:
            self.thread.join(timeout=2)

    def loop(self):
        while not self.stopping.is_set():
            if not self.process_one():
                self.wakeup.wait(1)
                self.wakeup.clear()

    def recover(self):
        with self.database.transaction() as db:
            for row in db.execute("SELECT * FROM agent_jobs WHERE state='running'").fetchall():
                job = decode(row['data'])
                job.update(state='interrupted', error='服务曾在执行中退出。为避免重复计费，未自动重试。请核对已有结果后手动重试。')
                self.finish(db, job)

    def get(self, db, domain_id, job_id):
        row = db.execute('SELECT data FROM agent_jobs WHERE id=? AND domain_id=?', (job_id, domain_id)).fetchone()
        if not row:
            raise HTTPException(404, '当前领域中没有这次处理。')
        return decode(row[0])

    def public(self, job):
        return {k: v for k, v in job.items() if k not in ('snapshot', 'digest')}

    def accept(self, domain_id, conversation_id, value, kind='turn'):
        body = value.model_dump()
        fingerprint = digest({'domain_id': domain_id, 'conversation_id': conversation_id, 'kind': kind, 'body': body})
        with self.database.transaction() as db:
            c = store.conversation(db, domain_id, conversation_id)
            previous = db.execute('SELECT digest,data FROM agent_jobs WHERE request_id=?', (body['request_id'],)).fetchone()
            if previous:
                if previous['digest'] != fingerprint:
                    raise HTTPException(409, '相同请求编号对应的内容已改变，请重新发起操作。')
                return self.public(decode(previous['data']))
            if db.execute("SELECT 1 FROM agent_jobs WHERE conversation_id=? AND state IN ('queued','running')", (conversation_id,)).fetchone():
                raise HTTPException(409, '这段对话已有正在执行的请求，请等待或停止后继续。')
            settings = self.database.settings()
            if settings['mode'] != 'api' or not settings.get('model') or not self.key():
                raise HTTPException(422, '语义理解需要模型服务，请先在设置中配置 API 地址、模型和密钥。资料可以先保存在本机。')
            state = store.domain(db, domain_id)
            history = []
            for m in store.records(db, domain_id, 'message', conversation_id):
                history.append({k: m[k] for k in ('role', 'content', 'candidates') if k in m})
            snapshot = {'domain': state, 'knowledge': store.knowledge(db, domain_id), 'settings': settings,
                        'history': history, 'documents': [], 'request': body,
                        'feedback': store.records(db, domain_id, 'feedback', conversation_id)}
            if kind == 'turn':
                for doc_id in body['document_ids']:
                    doc = store.get_record(db, domain_id, doc_id, 'material')
                    if doc['conversation_id'] != conversation_id:
                        raise HTTPException(404, '资料不属于当前对话。')
                    snapshot['documents'].append(doc)
                if body['intent'] == 'extract' and not snapshot['documents']:
                    raise HTTPException(422, '请先粘贴或上传要提取的资料。')
                if body['intent'] == 'chat' and not body['content'].strip():
                    raise HTTPException(422, '请填写要讨论的问题。')
                if body['intent'] == 'chat':
                    # Exact source context for follow-ups stays inside this conversation.
                    snapshot['sources'] = [{'id': d['id'], 'title': d['title'], 'segments': d['segments']}
                                           for d in store.records(db, domain_id, 'material', conversation_id)]
            elif kind == 'fusion':
                selected = []
                wanted = set(body['candidate_ids'])
                for m in store.records(db, domain_id, 'message', conversation_id):
                    selected.extend(x for x in m.get('candidates', []) if x['id'] in wanted)
                if {x['id'] for x in selected} != wanted:
                    raise HTTPException(404, '所选候选不全部属于当前领域与对话。')
                snapshot['selected'] = selected
            elif kind == 'improve':
                if state['improvement_paused']:
                    raise HTTPException(409, '当前领域已暂停能力改进，可在提取规则中恢复。')
            # Fail explicitly instead of silently omitting long-term knowledge or old messages.
            if len(encode({k: v for k, v in snapshot.items() if k not in ('documents', 'sources')})) > 70000:
                raise HTTPException(422, '当前对话或领域知识较长，超出本版上下文范围。请新建对话或精简知识，系统未静默截断。')
            job = {'id': identifier(), 'domain_id': domain_id, 'conversation_id': conversation_id, 'kind': kind,
                   'state': 'queued', 'attempt': 0, 'request_id': body['request_id'], 'created_at': now(),
                   'snapshot': snapshot, 'candidates': [], 'coverage': {'processed': 0, 'total': sum(len(d['segments']) for d in snapshot['documents']),
                   'completed_batches': 0, 'total_batches': len(model.batches(snapshot['documents'])), 'complete': False}, 'error': ''}
            if kind == 'turn':
                msg = store.insert(db, domain_id, 'message', {'conversation_id': conversation_id, 'role': 'user',
                    'content': body['content'], 'document_ids': body['document_ids'], 'intent': body['intent']}, conversation_id)
                job['user_message_id'] = msg['id']
                if c['title'] == '新对话':
                    c['title'] = (body['content'].strip() or (snapshot['documents'][0]['title'] if snapshot['documents'] else '新对话'))[:36]
            db.execute('INSERT INTO agent_jobs(id,domain_id,conversation_id,request_id,digest,state,attempt,data,created_at) VALUES(?,?,?,?,?,?,?,?,?)',
                       (job['id'], domain_id, conversation_id, body['request_id'], fingerprint, 'queued', 0, encode(job), job['created_at']))
            store.touch(db, c)
        self.wakeup.set()
        return self.public(job)

    def cancel(self, domain_id, job_id):
        with self.database.transaction() as db:
            job = self.get(db, domain_id, job_id)
            if job['state'] in ('queued', 'running'):
                job.update(state='cancelled', error='已停止后续处理。已发出的模型请求可能仍在供应商处执行或计费，迟到结果不会写回。')
                self.finish(db, job)
            return self.public(job)

    def active(self, job):
        with self.database.connect() as db:
            row = db.execute('SELECT state,attempt FROM agent_jobs WHERE id=?', (job['id'],)).fetchone()
            return row and row['state'] == 'running' and row['attempt'] == job['attempt'] and not self.stopping.is_set()

    def checkpoint(self, job):
        with self.database.transaction() as db:
            result = db.execute("UPDATE agent_jobs SET data=? WHERE id=? AND state='running' AND attempt=?", (encode(job), job['id'], job['attempt']))
            return bool(result.rowcount)

    def finish(self, db, job):
        if job['kind'] == 'turn':
            coverage = job['coverage']
            if job['snapshot']['documents']:
                warnings = [w for d in job['snapshot']['documents'] for w in d.get('warnings', [])]
                coverage['warnings'] = warnings
                content = job.get('reply') or ('已处理全部可解析片段，请比较以下候选。' if job['candidates'] else '当前资料中没有发现值得考虑的候选。')
                if job['state'] != 'succeeded':
                    content = '本次提取未完成。以下仅保留已完成批次的候选，请勿视为整份资料的完整结果。'
            else:
                content = job.get('reply', '')
            store.insert(db, job['domain_id'], 'message', {'conversation_id': job['conversation_id'], 'role': 'assistant',
                'content': content, 'candidates': job['candidates'], 'coverage': coverage if job['snapshot']['documents'] else None,
                'job_id': job['id'], 'state': job['state'], 'error': job['error']}, job['conversation_id'])
        job['finished_at'] = now()
        db.execute('UPDATE agent_jobs SET state=?,data=? WHERE id=?', (job['state'], encode(job), job['id']))
        store.touch(db, store.conversation(db, job['domain_id'], job['conversation_id']))

    def process_one(self):
        with self.database.transaction() as db:
            row = db.execute("SELECT * FROM agent_jobs WHERE state='queued' ORDER BY created_at LIMIT 1").fetchone()
            if not row:
                return False
            job = decode(row['data'])
            job.update(state='running', attempt=row['attempt'] + 1)
            db.execute("UPDATE agent_jobs SET state='running',attempt=?,data=? WHERE id=? AND state='queued'", (job['attempt'], encode(job), job['id']))
        try:
            snap, key = job['snapshot'], self.key()
            if job['kind'] == 'turn' and snap['documents']:
                for batch in model.batches(snap['documents']):
                    if not self.active(job):
                        return True
                    output = model.gateway(snap, EXTRACT, {'focus': snap['request']['content'], 'segments': batch, 'previous_candidates': [{'claim': c['claim'], 'conditions': c['conditions']} for c in job['candidates']]}, model.ExtractReply, key)
                    items = model.validate_candidates(output, batch, snap['documents'])
                    # Merge exact duplicates only. Distinct conditions or conflicting statements survive.
                    seen = {(i['claim'], i['quote'], i['conditions']) for i in job['candidates']}
                    for item in items:
                        signature = (item['claim'], item['quote'], item['conditions'])
                        if signature not in seen:
                            job['candidates'].append(item)
                            seen.add(signature)
                    job['coverage']['processed'] += len(batch)
                    job['coverage']['completed_batches'] += 1
                    if not self.checkpoint(job):
                        return True
                job['coverage']['complete'] = True
                job['reply'] = '已逐批处理全部可解析片段，以下是值得核对的候选。' if job['candidates'] else '当前领域与上下文下，没有发现值得提取的候选。你可以补充关注点或指出遗漏。'
            elif job['kind'] == 'turn':
                value = model.gateway(snap, '回答当前领域的问题，明确知识时效和不确定性。若用户希望改变长期关注点，说明可通过提取规则生成草案后确认。',
                    {'question': snap['request']['content'], 'sources': snap.get('sources', [])}, model.ChatReply, key)
                job['reply'] = model.ChatReply.model_validate(value).reply
            elif job['kind'] == 'fusion':
                value = model.gateway(snap, '你是当前领域的画像融合功能。只使用所选候选，对照现有知识，生成新增或修改草案。解释冲突、条件和不确定性，不复制整份资料。add的target_id必须为null，update须引用当前知识id。每项candidate_ids必须来自所选候选。不得声称用户已亲自验证。',
                    {'selected': snap['selected']}, model.FusionReply, key)
                value = model.FusionReply.model_validate(value).model_dump()
                ids, targets = {x['id'] for x in snap['selected']}, {k['id'] for k in snap['knowledge']}
                for change in value['changes']:
                    if not set(change['candidate_ids']) <= ids or (change['action'] == 'update' and change['target_id'] not in targets) or (change['action'] == 'add' and change['target_id'] is not None):
                        raise ValueError('融合草案引用超出本次选择或当前领域，结果未保存。')
                if {cid for c in value['changes'] for cid in c['candidate_ids']} != ids:
                    raise ValueError('融合草案没有覆盖全部所选候选，请重新生成后核对。')
                changed = [c['target_id'] for c in value['changes'] if c['action'] == 'update']
                if len(changed) != len(set(changed)):
                    raise ValueError('融合草案对同一知识重复修改，请重新生成。')
                job['draft_value'] = value | {'kind': 'fusion', 'knowledge_revision': snap['domain']['knowledge_revision'], 'selected': snap['selected']}
            else:
                value = model.gateway(snap, '将用户的自然语言关注点整理成当前领域的简明提取规则草案，解释修改点。不得生成其他领域或改变长期写入确认边界的规则。只输出草案。',
                    {'request': snap['request']['content']}, model.RuleReply, key)
                job['draft_value'] = model.RuleReply.model_validate(value).model_dump() | {'kind': 'rule', 'rule_revision': snap['domain']['rule_revision']}
            with self.database.transaction() as db:
                current = self.get(db, job['domain_id'], job['id'])
                if current['state'] != 'running' or current['attempt'] != job['attempt'] or self.stopping.is_set():
                    return True
                if 'draft_value' in job:
                    draft = store.insert(db, job['domain_id'], 'draft', {'state': 'pending', 'conversation_id': job['conversation_id'], **job.pop('draft_value')}, job['conversation_id'])
                    job['draft_id'] = draft['id']
                job['state'] = 'succeeded'
                self.finish(db, job)
        except Exception as error:
            # Never save provider bodies, credentials, stack traces, or untrusted exception messages.
            detail = str(error) if type(error) is ValueError and any('\u4e00' <= ch <= '\u9fff' for ch in str(error)) else '模型请求失败或响应不可用。请检查网络和配置后手动重试，系统未自动重试。'
            with self.database.transaction() as db:
                current = self.get(db, job['domain_id'], job['id'])
                if current['state'] == 'running' and current['attempt'] == job['attempt']:
                    job.update(state='failed', error=detail, coverage={**job['coverage'], 'complete': False})
                    self.finish(db, job)
        return True
