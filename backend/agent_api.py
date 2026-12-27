"""Chat-first API. Every object lookup is scoped to the domain in the route."""
import hashlib
from typing import Literal
from fastapi import APIRouter, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from pydantic import Field
from .agent_model import Strict
from .agent_runner import AgentRunner
from . import agent_store as store
from .db import decode, encode, identifier, now
from .materials import parse_file, segments_from_pieces

class ConversationInput(Strict):
    title: str = Field(default='新对话', min_length=1, max_length=80)

class TextInput(Strict):
    title: str = Field(default='粘贴的资料', min_length=1, max_length=160)
    text: str = Field(min_length=1, max_length=120000)
    source: str = Field(default='', max_length=1000)

class TurnInput(Strict):
    request_id: str = Field(min_length=8, max_length=100)
    content: str = Field(default='', max_length=16000)
    document_ids: list[str] = Field(default_factory=list, max_length=30)
    intent: Literal['chat', 'extract'] = 'chat'

class FusionInput(Strict):
    request_id: str = Field(min_length=8, max_length=100)
    candidate_ids: list[str] = Field(min_length=1, max_length=100)

class ImproveInput(Strict):
    request_id: str = Field(min_length=8, max_length=100)
    content: str = Field(min_length=1, max_length=6000)

class ConfirmInput(Strict):
    expected_revision: int = Field(ge=0)

class FeedbackInput(Strict):
    message_id: str
    candidate_id: str | None = None
    kind: Literal['useful', 'omitted', 'misunderstood']
    reason: str = Field(default='', max_length=2000)

class PauseInput(Strict):
    paused: bool

class KnowledgeInput(Strict):
    expected_revision: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=3000)
    conditions: str = Field(default='', max_length=1500)
    uncertainty: str = Field(default='', max_length=1500)

FEEDBACK_RULES = {
    'omitted': '提取时逐段复核条件性信息、重要反例和画像之外的相关线索，并检查是否遗漏原文中的限制条件。不要凭空补充候选。',
    'misunderstood': '提取时特别核对指代、否定、适用条件和证据强度，将原文陈述、转述和推断分别呈现，避免扩大原文结论。',
    'useful': '保持有明确原文依据、适用条件和关联解释的提取方式，同时继续保留冲突与不确定观点，避免只选择支持既有认知的信息。',
}

def ok(data=None):
    return {'code': 0, 'message': 'OK', 'data': data}


def install(app, database):
    store.migrate(database)
    runner = AgentRunner(database)
    app.state.agent_runner = runner
    api = APIRouter(prefix='/api/v3')

    def panel(db, domain_id):
        state = store.domain(db, domain_id)
        return {**state, 'knowledge': store.knowledge(db, domain_id),
                'drafts': store.records(db, domain_id, 'draft'),
                'feedback_count': len(store.records(db, domain_id, 'feedback')),
                'history': store.records(db, domain_id, 'knowledge_history'),
                'rule_history': store.records(db, domain_id, 'rule_history')}

    @api.get('/domains')
    def domains():
        with database.connect() as db:
            result = []
            for key, *_ in store.DOMAIN_SPECS:
                state = store.domain(db, key)
                result.append({**state, 'knowledge_count': len(store.knowledge(db, key))})
            return ok(result)

    @api.get('/domains/{domain_id}')
    def domain_detail(domain_id: str):
        with database.connect() as db:
            return ok(panel(db, domain_id))

    @api.get('/domains/{domain_id}/conversations')
    def conversations(domain_id: str):
        with database.connect() as db:
            store.domain(db, domain_id)
            return ok([decode(r[0]) for r in db.execute('SELECT data FROM agent_conversations WHERE domain_id=? ORDER BY updated_at DESC', (domain_id,))])

    @api.post('/domains/{domain_id}/conversations')
    def create_conversation(domain_id: str, value: ConversationInput):
        with database.transaction() as db:
            store.domain(db, domain_id)
            c = {'id': identifier(), 'domain_id': domain_id, 'title': value.title.strip() or '新对话', 'created_at': now(), 'updated_at': now()}
            db.execute('INSERT INTO agent_conversations VALUES(?,?,?,?)', (c['id'], domain_id, encode(c), c['updated_at']))
            return ok(c)

    @api.patch('/domains/{domain_id}/conversations/{conversation_id}')
    def rename_conversation(domain_id: str, conversation_id: str, value: ConversationInput):
        with database.transaction() as db:
            c = store.conversation(db, domain_id, conversation_id)
            c['title'] = value.title.strip() or '新对话'
            store.touch(db, c)
            return ok(c)

    @api.get('/domains/{domain_id}/conversations/{conversation_id}')
    def conversation_detail(domain_id: str, conversation_id: str):
        with database.connect() as db:
            c = store.conversation(db, domain_id, conversation_id)
            return ok({**c, 'messages': store.records(db, domain_id, 'message', conversation_id),
                'materials': [{k: v for k, v in d.items() if k not in ('text', 'segments')}
                              for d in store.records(db, domain_id, 'material', conversation_id)],
                'jobs': [runner.public(decode(r[0])) for r in db.execute('SELECT data FROM agent_jobs WHERE domain_id=? AND conversation_id=? ORDER BY created_at', (domain_id, conversation_id))],
                'drafts': store.records(db, domain_id, 'draft', conversation_id),
                'feedback': store.records(db, domain_id, 'feedback', conversation_id)})

    def save_material(domain_id, conversation_id, title, pieces, original, filename, source='', warnings=None):
        doc_id = identifier()
        normalized, segments = segments_from_pieces(pieces, doc_id)
        if not segments:
            raise HTTPException(422, '没有可读取的文本。扫描件和图片暂不支持。')
        doc = {'id': doc_id, 'conversation_id': conversation_id, 'title': title, 'source': source,
               'filename': store.clean_filename(filename), 'text': normalized, 'segments': segments,
               'normalized_hash': hashlib.sha256(normalized.encode()).hexdigest(), 'size': len(original),
               'warnings': warnings or [], 'coverage': {'characters': len(normalized), 'segments': len(segments)}}
        path = database.files / doc_id
        path.write_bytes(original)
        try:
            with database.transaction() as db:
                c = store.conversation(db, domain_id, conversation_id)
                if len(store.records(db, domain_id, 'material', conversation_id)) >= 30:
                    raise HTTPException(422, '一段对话最多保存30份资料，请新建对话继续。')
                doc = store.insert(db, domain_id, 'material', doc, conversation_id)
                store.touch(db, c)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return ok({k: v for k, v in doc.items() if k not in ('text', 'segments')})

    @api.post('/domains/{domain_id}/conversations/{conversation_id}/texts')
    def add_text(domain_id: str, conversation_id: str, value: TextInput):
        return save_material(domain_id, conversation_id, value.title, [{'text': value.text}], value.text.encode(), value.title + '.txt', value.source)

    @api.post('/domains/{domain_id}/conversations/{conversation_id}/files')
    def add_file(domain_id: str, conversation_id: str, file: UploadFile = File(...)):
        with database.connect() as db:
            store.conversation(db, domain_id, conversation_id)
        content = file.file.read(10 * 1024 * 1024 + 1)
        parsed = parse_file(content, file.filename or '资料')
        return save_material(domain_id, conversation_id, file.filename or '资料', parsed['pieces'], content,
                             file.filename or '资料', warnings=parsed['warnings'])

    @api.get('/domains/{domain_id}/materials/{document_id}')
    def get_material(domain_id: str, document_id: str):
        with database.connect() as db:
            return ok(store.get_record(db, domain_id, document_id, 'material'))

    @api.get('/domains/{domain_id}/materials/{document_id}/download')
    def download_material(domain_id: str, document_id: str):
        with database.connect() as db:
            doc = store.get_record(db, domain_id, document_id, 'material')
        if not (database.files / document_id).exists():
            raise HTTPException(404, '原文件已丢失，仍可查看规范化原文。')
        return FileResponse(database.files / document_id, filename=doc['filename'], media_type='application/octet-stream')

    @api.post('/domains/{domain_id}/conversations/{conversation_id}/turns')
    def turn(domain_id: str, conversation_id: str, value: TurnInput):
        if len(value.document_ids) != len(set(value.document_ids)):
            raise HTTPException(422, '资料选择包含重复项。')
        return ok(runner.accept(domain_id, conversation_id, value))

    @api.post('/domains/{domain_id}/conversations/{conversation_id}/fusion')
    def fusion(domain_id: str, conversation_id: str, value: FusionInput):
        if len(set(value.candidate_ids)) != len(value.candidate_ids):
            raise HTTPException(422, '候选选择包含重复项。')
        return ok(runner.accept(domain_id, conversation_id, value, 'fusion'))

    @api.post('/domains/{domain_id}/conversations/{conversation_id}/improve')
    def improve(domain_id: str, conversation_id: str, value: ImproveInput):
        return ok(runner.accept(domain_id, conversation_id, value, 'improve'))

    @api.get('/domains/{domain_id}/jobs/{job_id}')
    def get_job(domain_id: str, job_id: str):
        with database.connect() as db:
            return ok(runner.public(runner.get(db, domain_id, job_id)))

    @api.post('/domains/{domain_id}/jobs/{job_id}/cancel')
    def cancel(domain_id: str, job_id: str):
        return ok(runner.cancel(domain_id, job_id))

    @api.get('/domains/{domain_id}/drafts/{draft_id}')
    def get_draft(domain_id: str, draft_id: str):
        with database.connect() as db:
            return ok(store.get_record(db, domain_id, draft_id, 'draft'))

    @api.post('/domains/{domain_id}/drafts/{draft_id}/confirm')
    def confirm_draft(domain_id: str, draft_id: str, value: ConfirmInput):
        with database.transaction() as db:
            state = store.domain(db, domain_id)
            draft = store.get_record(db, domain_id, draft_id, 'draft')
            if draft['state'] == 'confirmed':
                return ok(draft)
            if draft['state'] != 'pending':
                raise HTTPException(409, '此草案已被放弃。')
            key = 'knowledge_revision' if draft['kind'] == 'fusion' else 'rule_revision'
            if value.expected_revision != draft[key] or draft[key] != state[key]:
                raise HTTPException(409, '领域知识或规则已更新。请重新生成草案后确认，以免覆盖新内容。')
            if draft['kind'] == 'fusion':
                selected = {c['id']: c for c in draft['selected']}
                modified = set()
                for change in draft['changes']:
                    if change['action'] == 'update':
                        if change['target_id'] in modified:
                            raise HTTPException(422, '草案包含同一条知识的多次修改，请重新生成。')
                        modified.add(change['target_id'])
                        entry = store.get_record(db, domain_id, change['target_id'], 'knowledge')
                        if entry.get('deleted'):
                            raise HTTPException(409, '要修改的知识已删除，请重新生成。')
                    else:
                        entry = {'title': '', 'sources': []}
                    sources = [{'conversation_id': draft['conversation_id'], 'candidate_id': cid,
                                'evidence': selected[cid]['evidence']} for cid in change['candidate_ids']]
                    # Verification is server-owned. Neither the model nor selection can grant it.
                    entry.update({k: change[k] for k in ('title', 'content', 'conditions', 'uncertainty', 'conflicts')})
                    entry.update(verification='unverified', confirmed_at=now(), sources=entry.get('sources', []) + sources)
                    if change['action'] == 'update':
                        store.update(db, entry)
                    else:
                        store.insert(db, domain_id, 'knowledge', entry)
                store.revision(db, state, '确认融合草案')
            else:
                if state['improvement_paused']:
                    raise HTTPException(409, '当前领域已暂停能力改进，请恢复后再确认。')
                if sum(len(r['instruction']) for r in state['rules']) + len(draft['instruction']) > 16000:
                    raise HTTPException(422, '当前领域的提取规则较长，请先删除不再需要的规则。')
                state['rules'].append({'id': identifier(), 'instruction': draft['instruction'], 'draft_id': draft['id']})
                state['rule_revision'] += 1
                store.insert(db, domain_id, 'rule_history', {'revision': state['rule_revision'], 'rules': state['rules'], 'reason': draft['summary']})
                store.save_domain(db, state)
            draft.update(state='confirmed', confirmed_at=now())
            store.update(db, draft)
            return ok(draft)

    @api.post('/domains/{domain_id}/drafts/{draft_id}/dismiss')
    def dismiss_draft(domain_id: str, draft_id: str):
        with database.transaction() as db:
            draft = store.get_record(db, domain_id, draft_id, 'draft')
            if draft['state'] == 'pending':
                draft['state'] = 'dismissed'
                store.update(db, draft)
            return ok(draft)

    @api.post('/domains/{domain_id}/conversations/{conversation_id}/feedback')
    def feedback(domain_id: str, conversation_id: str, value: FeedbackInput):
        with database.transaction() as db:
            state = store.domain(db, domain_id)
            store.conversation(db, domain_id, conversation_id)
            message = store.get_record(db, domain_id, value.message_id, 'message')
            if message['conversation_id'] != conversation_id or not message.get('coverage') or message['role'] != 'assistant':
                raise HTTPException(404, '只能对当前对话的提取结果反馈。')
            if value.candidate_id and value.candidate_id not in {c['id'] for c in message.get('candidates', [])}:
                raise HTTPException(404, '候选不属于这次提取结果。')
            existing = store.records(db, domain_id, 'feedback', conversation_id)
            for item in existing:
                if all(item.get(k) == getattr(value, k) for k in ('message_id', 'candidate_id', 'kind')):
                    return ok({'feedback': item, 'draft': None})
            item = store.insert(db, domain_id, 'feedback', {**value.model_dump(), 'conversation_id': conversation_id}, conversation_id)
            draft = None
            if not state['improvement_paused']:
                used = {i for d in store.records(db, domain_id, 'draft') if d['kind'] == 'rule' for i in d.get('feedback_ids', [])}
                similar = [f for f in store.records(db, domain_id, 'feedback') if f['kind'] == value.kind and f['id'] not in used]
                if len(similar) >= 3:
                    label = {'omitted': '遗漏', 'misunderstood': '误解', 'useful': '有用'}[value.kind]
                    draft = store.insert(db, domain_id, 'draft', {'kind': 'rule', 'state': 'pending', 'conversation_id': conversation_id,
                        'summary': f'累计收到{len(similar)}条“{label}”反馈，建议在当前领域增加以下提取检查。',
                        'instruction': FEEDBACK_RULES[value.kind], 'examples': [f['reason'] for f in similar if f['reason']],
                        'feedback_ids': [f['id'] for f in similar], 'rule_revision': state['rule_revision']}, conversation_id)
            return ok({'feedback': item, 'draft': draft})

    @api.put('/domains/{domain_id}/improvement')
    def pause(domain_id: str, value: PauseInput):
        with database.transaction() as db:
            state = store.domain(db, domain_id)
            state['improvement_paused'] = value.paused
            store.save_domain(db, state)
            return ok(state)

    @api.delete('/domains/{domain_id}/rules/{rule_id}')
    def delete_rule(domain_id: str, rule_id: str, expected_revision: int):
        with database.transaction() as db:
            state = store.domain(db, domain_id)
            if state['rule_revision'] != expected_revision:
                raise HTTPException(409, '规则版本已更新，请刷新后重试。')
            if rule_id not in {r['id'] for r in state['rules']}:
                raise HTTPException(404, '规则不存在。')
            state['rules'] = [r for r in state['rules'] if r['id'] != rule_id]
            state['rule_revision'] += 1
            store.insert(db, domain_id, 'rule_history', {'revision': state['rule_revision'], 'rules': state['rules'], 'reason': '用户删除规则'})
            store.save_domain(db, state)
            return ok(state)

    @api.put('/domains/{domain_id}/knowledge/{entry_id}')
    def edit_knowledge(domain_id: str, entry_id: str, value: KnowledgeInput):
        with database.transaction() as db:
            state = store.domain(db, domain_id)
            entry = store.get_record(db, domain_id, entry_id, 'knowledge')
            if state['knowledge_revision'] != value.expected_revision or entry.get('deleted'):
                raise HTTPException(409, '知识版本已更新，请刷新后重试。')
            entry.update(value.model_dump(exclude={'expected_revision'}))
            entry['verification'] = 'unverified'
            store.update(db, entry)
            store.revision(db, state, '用户编辑知识')
            return ok(entry)

    @api.delete('/domains/{domain_id}/knowledge/{entry_id}')
    def delete_knowledge(domain_id: str, entry_id: str, expected_revision: int):
        with database.transaction() as db:
            state = store.domain(db, domain_id)
            entry = store.get_record(db, domain_id, entry_id, 'knowledge')
            if state['knowledge_revision'] != expected_revision:
                raise HTTPException(409, '知识版本已更新，请刷新后重试。')
            if not entry.get('deleted'):
                entry['deleted'] = True
                store.update(db, entry)
                store.revision(db, state, '用户删除知识')
            return ok()

    @api.get('/archive')
    def archive():
        with database.connect() as db:
            return ok({'task_count': db.execute('SELECT count(*) FROM tasks').fetchone()[0],
                       'note': '旧版任务与画像独立保存，没有迁入三个新领域。可通过完整导出保留。'})

    @api.get('/export')
    def export():
        with database.transaction() as db:
            tables = ('agent_domains', 'agent_conversations', 'agent_records', 'agent_jobs', 'tasks', 'documents', 'runs', 'candidates', 'judgments', 'proposals', 'experiences', 'validations', 'profile_revisions')
            data = {t: [dict(r) for r in db.execute(f'SELECT * FROM {t}')] for t in tables}
        return JSONResponse({'format': 'decisionbox-3', 'exported_at': now(), 'data': data,
                             'note': '包含各领域对话、规范化原文、知识与版本和旧版记录。不含API密钥与原始二进制文件。删除知识保留版本历史。'},
                            headers={'Content-Disposition': 'attachment; filename="decisionbox-v3-export.json"'})

    app.include_router(api)
    return runner
