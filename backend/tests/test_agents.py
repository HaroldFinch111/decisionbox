"""v0.3 domain separation and confirmation boundary tests. No live model calls."""
import json
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from backend.app import create_app
from backend.db import Database, encode, decode
from backend import agent_model as model, agent_store as store
from backend.seed import seed

HEADER = {'X-Decisionbox-Client': 'local-web'}

def data(response):
    assert response.status_code == 200, response.text
    return response.json()['data']

def path(d='postgrad'):
    return '/api/v3/domains/' + d

def conv(client, d='postgrad'):
    return data(client.post(path(d) + '/conversations', json={}))['id']

def material(client, c, d='postgrad', text='合上资料后尝试回忆，并记录遗漏与耗时。'):
    return data(client.post(f'{path(d)}/conversations/{c}/texts', json={'title':'原创资料', 'text':text}))

def turn(client, c, d='postgrad', docs=None, content='', request_id=None):
    return client.post(f'{path(d)}/conversations/{c}/turns', json={
        'request_id':request_id or str(uuid4()), 'document_ids':[x['id'] for x in docs or []],
        'intent':'extract' if docs else 'chat', 'content':content})

def detail(client, c, d='postgrad'):
    return data(client.get(f'{path(d)}/conversations/{c}'))

def fake_gateway(snapshot, instruction, payload, schema, key):
    if schema is model.ExtractReply:
        return {'reply':'候选已提取', 'reviewed_segment_ids':[s['id'] for s in payload['segments']], 'candidates':[
            {'claim':s['text'][:50], 'paraphrase':'原文提出一种有待核对的方法。', 'segment_id':s['id'], 'quote':s['text'],
             'relevance':'属于当前领域，需要结合个人情况判断。', 'conditions':'适用于可自测的内容。',
             'limitations':'没有用户实践证据。', 'relation':'conditional', 'uncertainty':'效果尚未验证。', 'inference':'可能需要额外时间。'}
            for s in payload['segments']]}
    if schema is model.FusionReply:
        return {'summary':'建议新增待实践的方法。', 'changes':[{'action':'add','target_id':None,'title':'回忆与核对','content':'尝试闭卷回忆，记录遗漏与耗时。',
            'conditions':'短章节','uncertainty':'待实践','conflicts':'需平衡时间成本','rationale':'所选资料提供了可尝试的方法。','candidate_ids':[c['id'] for c in payload['selected']]}]}
    if schema is model.RuleReply:
        return {'summary':'增加适用条件核对。', 'instruction':'保留方法的适用条件、反例和时间成本。'}
    return {'reply':'请先补充当前领域的目标和限制。'}

@pytest.fixture
def system(tmp_path, monkeypatch):
    app = create_app(tmp_path, testing=True, start_worker=False)
    monkeypatch.setattr(model, 'gateway', fake_gateway)
    with TestClient(app, headers=HEADER) as client:
        data(client.put('/api/settings',json={'mode':'api','api_base':'https://api.deepseek.com','model':'deepseek-chat','api_key':'test-secret-key-not-real'}))
        yield client, app


def extract(client, app, c, d='postgrad', text=None):
    doc=material(client,c,d,**({'text':text} if text else {}))
    job=data(turn(client,c,d,[doc]))
    assert app.state.agent_runner.process_one()
    result=detail(client,c,d)
    return result['messages'][-1], doc, job


def fusion(client,app,c,candidates,d='postgrad'):
    job=data(client.post(f'{path(d)}/conversations/{c}/fusion',json={'request_id':str(uuid4()),'candidate_ids':[x['id'] for x in candidates]}))
    assert app.state.agent_runner.process_one()
    result=data(client.get(f"{path(d)}/jobs/{job['id']}"))
    assert result['state']=='succeeded', result
    return data(client.get(f"{path(d)}/drafts/{result['draft_id']}"))


def confirm(client, draft, d='postgrad'):
    return client.post(f"{path(d)}/drafts/{draft['id']}/confirm",json={'expected_revision':draft.get('knowledge_revision',draft.get('rule_revision'))})


def test_blank_domains_and_legacy_seed_disabled(system):
    client,app=system
    assert [d['name'] for d in data(client.get('/api/v3/domains'))]==['考研','留学','AI for EDA']
    for d in ['postgrad','abroad','eda']:
        state=data(client.get(path(d)))
        assert state['knowledge']==[] and state['history']==[] and state['rules']==[]
    with app.state.database.connect() as db:
        assert db.execute('SELECT count(*) FROM profile_revisions').fetchone()[0]==0
    assert client.post(path('custom')+'/conversations',json={}).status_code==404


def test_extraction_all_segments_exact_quotes_and_empty_knowledge(system):
    client,app=system;c=conv(client)
    text='\n\n'.join(f'🧭第{i}段，复习时记录错误和耗时，需要核对原文与条件。' for i in range(12))
    message,doc,job=extract(client,app,c,text=text)
    assert len(message['candidates'])==12
    assert message['coverage']['processed']==12 and message['coverage']['complete']
    source=data(client.get(f"{path()}/materials/{doc['id']}"))
    for candidate in message['candidates']:
        ev=candidate['evidence'];assert source['text'][ev['start']:ev['end']]==ev['quote']
    assert data(client.get(path()))['knowledge']==[]
    assert 'snapshot' not in data(client.get(f"{path()}/jobs/{job['id']}"))


def test_zero_candidates_is_valid(system,monkeypatch):
    client,app=system;c=conv(client)
    def empty(s,i,p,sc,k):
        return {'reply':'没有候选','reviewed_segment_ids':[x['id'] for x in p['segments']], 'candidates':[]}
    monkeypatch.setattr(model,'gateway',empty)
    message,_,_=extract(client,app,c)
    assert message['candidates']==[] and message['coverage']['complete']
    assert '没有发现' in message['content']


@pytest.mark.parametrize('bad_quote,bad_coverage',[(True,False),(False,True)])
def test_invalid_evidence_or_coverage_fails(system,monkeypatch,bad_quote,bad_coverage):
    client,app=system;c=conv(client)
    def bad(s,i,p,sc,k):
        value=fake_gateway(s,i,p,sc,k)
        if bad_quote:value['candidates'][0]['quote']='不在原文里的话'
        if bad_coverage:value['reviewed_segment_ids']=[]
        return value
    monkeypatch.setattr(model,'gateway',bad)
    message,_,_=extract(client,app,c)
    assert message['state']=='failed' and message['candidates']==[] and not message['coverage']['complete']


def test_partial_batches_preserved_on_failure(system,monkeypatch):
    client,app=system;c=conv(client);calls=[]
    def fail_second(s,i,p,sc,k):
        calls.append(p)
        if len(calls)==2:raise ValueError('测试中的后续批次失败。')
        return fake_gateway(s,i,p,sc,k)
    monkeypatch.setattr(model,'gateway',fail_second)
    msg,_,_=extract(client,app,c,text='\n\n'.join(str(i)+'方法需核对。'*120 for i in range(15)))
    assert len(calls)==2 and msg['candidates']
    assert 0<msg['coverage']['processed']<msg['coverage']['total']
    assert not msg['coverage']['complete'] and '未完成' in msg['content']
    assert not app.state.agent_runner.process_one()


def test_every_read_and_submission_is_domain_scoped(system):
    client,app=system;c=conv(client);msg,doc,job=extract(client,app,c)
    draft=fusion(client,app,c,msg['candidates'])
    for suffix in [f'/conversations/{c}',f"/materials/{doc['id']}",f"/materials/{doc['id']}/download",f"/jobs/{job['id']}",f"/drafts/{draft['id']}"]:
        assert client.get(path('abroad')+suffix).status_code==404
    assert confirm(client,draft,'abroad').status_code==404
    c2=conv(client,'abroad')
    assert turn(client,c2,'abroad',[doc]).status_code==404
    assert client.post(f'{path("abroad")}/conversations/{c2}/fusion',json={'request_id':str(uuid4()),'candidate_ids':[msg['candidates'][0]['id']]}).status_code==404
    assert client.patch(f'{path()}/conversations/{c}',json={'title':'标题','domain_id':'abroad'}).status_code==422


def test_same_domain_different_conversations_cannot_borrow_sources(system):
    client,app=system;c=conv(client);c2=conv(client);msg,doc,_=extract(client,app,c)
    assert turn(client,c2,docs=[doc]).status_code==404
    assert client.post(f'{path()}/conversations/{c2}/fusion',json={'request_id':str(uuid4()),'candidate_ids':[msg['candidates'][0]['id']]}).status_code==404
    assert client.post(f'{path()}/conversations/{c2}/feedback',json={'message_id':msg['id'],'kind':'omitted'}).status_code==404


def test_model_snapshots_have_only_current_domain_and_conversation(system,monkeypatch):
    client,app=system
    a=conv(client,'abroad');data(turn(client,a,'abroad',content='ABROAD_PRIVATE_MARKER'));app.state.agent_runner.process_one()
    c=conv(client);other=conv(client);data(turn(client,other,content='OTHER_CHAT_PRIVATE_MARKER'));app.state.agent_runner.process_one()
    calls=[]
    def capture(s,i,p,sc,k):
        calls.append((s,p));return fake_gateway(s,i,p,sc,k)
    monkeypatch.setattr(model,'gateway',capture)
    msg,_,_=extract(client,app,c)
    data(client.post(f'{path()}/conversations/{c}/feedback',json={'message_id':msg['id'],'kind':'omitted','reason':'FEEDBACK_LOCAL_MARKER'}))
    data(turn(client,c,content='请重新核对条件'));app.state.agent_runner.process_one()
    serialized=json.dumps(calls,ensure_ascii=False)
    assert 'ABROAD_PRIVATE_MARKER' not in serialized and 'OTHER_CHAT_PRIVATE_MARKER' not in serialized
    assert 'FEEDBACK_LOCAL_MARKER' in serialized
    assert all(s['domain']['id']=='postgrad' for s,p in calls)


def test_fusion_only_writes_after_explicit_confirmation_and_is_idempotent(system):
    client,app=system;c=conv(client);msg,_,_=extract(client,app,c)
    draft=fusion(client,app,c,msg['candidates'])
    assert data(client.get(path()))['knowledge']==[]
    data(confirm(client,draft));data(confirm(client,draft))
    state=data(client.get(path()));assert len(state['knowledge'])==1 and state['knowledge_revision']==1
    assert state['knowledge'][0]['verification']=='unverified' and state['knowledge'][0]['sources']
    assert data(client.get(path('abroad')))['knowledge']==[]
    body={'expected_revision':1,'title':'更清楚的方法','content':'先尝试再记录结果。','conditions':'短章节','uncertainty':'需要观察'}
    entry=state['knowledge'][0]
    assert client.put(f"{path('abroad')}/knowledge/{entry['id']}",json=body).status_code==404
    data(client.put(f"{path()}/knowledge/{entry['id']}",json=body))
    assert client.delete(f"{path()}/knowledge/{entry['id']}?expected_revision=1").status_code==409
    data(client.delete(f"{path()}/knowledge/{entry['id']}?expected_revision=2"))
    state=data(client.get(path()));assert state['knowledge']==[] and len(state['history'])==3


def test_stale_fusion_draft_cannot_overwrite_new_knowledge(system):
    client,app=system;c=conv(client);msg,_,_=extract(client,app,c)
    draft1=fusion(client,app,c,msg['candidates']);draft2=fusion(client,app,c,msg['candidates'])
    data(confirm(client,draft1));assert confirm(client,draft2).status_code==409
    assert len(data(client.get(path()))['knowledge'])==1


def test_model_cannot_assign_verified_or_cross_domain_changes(system,monkeypatch):
    client,app=system;c=conv(client);msg,_,_=extract(client,app,c)
    def malicious(s,i,p,sc,k):
        result=fake_gateway(s,i,p,sc,k)
        result['changes'][0]['verification']='verified'
        return result
    monkeypatch.setattr(model,'gateway',malicious)
    job=data(client.post(f'{path()}/conversations/{c}/fusion',json={'request_id':str(uuid4()),'candidate_ids':[msg['candidates'][0]['id']]}))
    app.state.agent_runner.process_one()
    assert data(client.get(f"{path()}/jobs/{job['id']}"))['state']=='failed'
    assert data(client.get(path()))['drafts']==[]


def test_feedback_repeated_patterns_need_confirmation_and_pause(system):
    client,app=system;c=conv(client)
    for i in range(3):
        msg,_,_=extract(client,app,c)
        value={'message_id':msg['id'],'kind':'omitted','reason':'请保留条件'}
        feedback=data(client.post(f'{path()}/conversations/{c}/feedback',json=value))
        data(client.post(f'{path()}/conversations/{c}/feedback',json=value))
    state=data(client.get(path()));assert state['feedback_count']==3 and state['rule_revision']==0
    draft=feedback['draft'];assert draft and draft['state']=='pending'
    data(client.put(f'{path()}/improvement',json={'paused':True}))
    assert confirm(client,draft).status_code==409
    data(client.put(f'{path()}/improvement',json={'paused':False}));data(confirm(client,draft))
    assert data(client.get(path()))['rule_revision']==1 and not data(client.get(path('eda')))['rules']
    assert confirm(client,draft,'eda').status_code==404


def test_natural_language_rule_draft_is_separate_from_knowledge(system):
    client,app=system;c=conv(client)
    job=data(client.post(f'{path()}/conversations/{c}/improve',json={'request_id':str(uuid4()),'content':'多关注适用条件与反例'}))
    app.state.agent_runner.process_one()
    result=data(client.get(f"{path()}/jobs/{job['id']}"));draft=data(client.get(f"{path()}/drafts/{result['draft_id']}"))
    assert draft['kind']=='rule' and data(client.get(path()))['rules']==[]
    data(confirm(client,draft));state=data(client.get(path()));assert state['rules'] and state['knowledge']==[]


def test_queue_idempotency_and_settings_freeze(system):
    client,app=system;c=conv(client);rid=str(uuid4())
    job=data(turn(client,c,content='同一条消息',request_id=rid))
    assert data(turn(client,c,content='同一条消息',request_id=rid))['id']==job['id']
    assert turn(client,c,content='改变的内容',request_id=rid).status_code==409
    assert turn(client,c,content='并发消息').status_code==409
    assert client.put('/api/settings',json={'mode':'local'}).status_code==409
    app.state.agent_runner.process_one()
    assert len(detail(client,c)['messages'])==2


def test_cancel_fences_late_model_completion(system,monkeypatch):
    client,app=system;c=conv(client);doc=material(client,c);job=data(turn(client,c,docs=[doc]))
    def cancel_during(s,i,p,sc,k):
        app.state.agent_runner.cancel('postgrad',job['id'])
        return fake_gateway(s,i,p,sc,k)
    monkeypatch.setattr(model,'gateway',cancel_during)
    app.state.agent_runner.process_one()
    result=detail(client,c)
    assert result['jobs'][0]['state']=='cancelled'
    assert len(result['messages'])==2 and not result['messages'][-1]['candidates']


def test_restart_does_not_retry_running_cloud_request(system,monkeypatch):
    client,app=system;c=conv(client);job=data(turn(client,c,content='测试重启'))
    with app.state.database.transaction() as db:
        value=decode(db.execute('SELECT data FROM agent_jobs WHERE id=?',(job['id'],)).fetchone()[0]);value.update(state='running',attempt=1)
        db.execute("UPDATE agent_jobs SET state='running',attempt=1,data=? WHERE id=?",(encode(value),job['id']))
    app.state.agent_runner.recover();app.state.agent_runner.recover()
    assert detail(client,c)['jobs'][0]['state']=='interrupted'
    assert len(detail(client,c)['messages'])==2
    assert not app.state.agent_runner.process_one()


def test_secret_not_in_exports_and_local_model_is_honest(system):
    client,app=system;c=conv(client)
    data(client.put('/api/settings',json={'mode':'local'}))
    doc=material(client,c)
    response=turn(client,c,docs=[doc]);assert response.status_code==422 and '模型' in response.text
    assert detail(client,c)['materials'] and not detail(client,c)['messages']
    assert 'test-secret-key-not-real' not in client.get('/api/v3/export').text
    assert 'api_key' not in data(client.get('/api/settings'))


def test_migration_backups_and_preserves_legacy_without_import(tmp_path):
    database=Database(tmp_path);seed(database)
    with database.connect() as db:
        before=db.execute('SELECT data FROM profile_revisions').fetchall()
    store.migrate(database);store.migrate(database)
    assert (tmp_path/'backups/before-v0.3.sqlite3').is_file()
    with database.connect() as db:
        assert db.execute('SELECT data FROM profile_revisions').fetchall()==before
        assert not store.knowledge(db,'postgrad')


@pytest.mark.parametrize('legacy_state', ['queued', 'running'])
def test_archived_pending_runs_do_not_lock_production_settings(tmp_path, legacy_state):
    database = Database(tmp_path)
    seed(database)
    with database.transaction() as db:
        task_id = db.execute('SELECT id FROM tasks LIMIT 1').fetchone()[0]
        db.execute('INSERT INTO runs(id,task_id,request_id,digest,state,data,created_at) VALUES(?,?,?,?,?,?,?)',
                   ('archived-run', task_id, 'archived-request', 'archived-digest', legacy_state, '{}', '2026-12-25T00:00:00Z'))
    app = create_app(tmp_path, start_worker=False)
    with TestClient(app, base_url='http://127.0.0.1', headers=HEADER) as client:
        assert data(client.get('/api/health'))['version'] == '0.3.0'
        assert data(client.put('/api/settings', json={'mode': 'local'}))['mode'] == 'local'
        assert client.get('/api/tasks').status_code == 410
        with database.connect() as db:
            assert db.execute("SELECT state FROM runs WHERE id='archived-run'").fetchone()[0] == legacy_state


def test_upload_parser_and_security_headers(system):
    client,app=system;c=conv(client)
    doc=data(client.post(f'{path()}/conversations/{c}/files',files={'file':('note.txt','原创内容，需要核对来源。'.encode(),'text/plain')}))
    source=data(client.get(f"{path()}/materials/{doc['id']}"));assert source['segments']
    assert client.get(f"{path('eda')}/materials/{doc['id']}").status_code==404
    assert client.post(f'{path()}/conversations/{c}/files',files={'file':('photo.png',b'fake','image/png')}).status_code==422
    with TestClient(app) as unauthenticated:
        assert unauthenticated.get('/api/v3/domains').status_code==403
    assert 'frame-ancestors' in client.get('/').headers['content-security-policy']


def test_concurrent_workers_claim_job_once(system):
    client,app=system;c=conv(client);data(turn(client,c,content='并发领取测试'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:app.state.agent_runner.process_one(),range(2)))
    assert sorted(results)==[False,True]
    assert len(detail(client,c)['messages'])==2


@pytest.mark.parametrize('finish_reason,valid', [('stop',True),('length',False)])
def test_real_gateway_serialization_and_no_retry(system,monkeypatch,finish_reason,valid):
    client,app=system;c=conv(client);seen=[]
    # Transport stub exercises the production gateway without connecting to a supplier.
    class Response:
        status_code=200
        def __enter__(self):return self
        def __exit__(self,*args):return None
        def iter_bytes(self):
            yield json.dumps({'choices':[{'finish_reason':finish_reason,'message':{'content':json.dumps({'reply':'测试回答'})}}]}).encode()
    class Client:
        def __init__(self,**kwargs):assert not kwargs['follow_redirects'] and not kwargs['trust_env']
        def __enter__(self):return self
        def __exit__(self,*args):return None
        def stream(self,method,url,**kwargs):seen.append((method,url,kwargs));return Response()
    # Undo only the fixture's gateway substitution, retaining the isolated HTTP transport.
    from importlib import reload
    production_gateway=reload(model).gateway
    monkeypatch.setattr(model.httpx,'Client',Client)
    data(turn(client,c,content='当前领域的问题'))
    app.state.agent_runner.process_one()
    assert len(seen)==1 and seen[0][1]=='https://api.deepseek.com/chat/completions'
    body=seen[0][2]['json'];assert body['model']=='deepseek-chat' and body['max_tokens']==8192
    assert 'test-secret-key-not-real' not in json.dumps(body)
    last=detail(client,c)['messages'][-1]
    assert last['state']==('succeeded' if valid else 'failed')
    assert not app.state.agent_runner.process_one()
