import io
import json
import zipfile
import time
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from backend.app import create_app
from backend.db import decode, encode
from backend.extraction import local_extract, validate_output
from backend.extraction import api_extract
from backend.models import RunInput
from backend.materials import parse_file, segments_from_pieces
from backend.parser_worker import parse


@pytest.fixture
def system(tmp_path):
    app = create_app(tmp_path, testing=True, start_worker=False, with_seed=True)
    with TestClient(app, headers={'X-Decisionbox-Client': 'local-web'}) as client:
        yield client, app


def data(response):
    assert response.status_code == 200, response.text
    return response.json()['data']


def task(client):
    return data(client.post('/api/tasks', json={'title': '测试审阅', 'question': '如何改进学习方法？'}))


def add_text(client, task_id):
    return data(client.post(f'/api/tasks/{task_id}/texts', json={
        'title': '原创测试资料', 'source': '测试原创',
        'text': '🧭读完后合上资料，用自己的话解释概念，再核对遗漏。\n\n复习时应记录错误，也应保留没有帮助的结果，避免只关注成功。'}))


def analyze(client, app, task_id, request_id='analysis-0001'):
    run = data(client.post(f'/api/tasks/{task_id}/runs', json={'request_id': request_id}))
    assert app.state.runner.process_one()
    return data(client.get(f'/api/tasks/{task_id}'))['candidates'], run


def judged(client, candidate):
    return data(client.put(f"/api/candidates/{candidate['id']}/judgment", json={
        'expected_revision': candidate['revision'], 'status': 'conditional', 'reason': '可以试用，但需限制学习时间。',
        'correction': '先用一个小主题尝试。', 'feedback_use_consent': True}))


def draft(client, task_id, candidates, status='hypothesis'):
    return data(client.post(f'/api/tasks/{task_id}/proposals', json={
        'candidate_ids': [c['id'] for c in candidates], 'title': '闭卷回忆的小实验',
        'content': '读完小节后闭卷解释，再检查遗漏。', 'conditions': '先试用一周，记录耗时和效果。', 'status': status}))


def confirm(client, proposal, ack=False):
    return client.post(f"/api/proposals/{proposal['id']}/confirm", json={
        'expected_revision': proposal['revision'], 'profile_revision': proposal['profile_revision'],
        'request_id': 'confirmation-01', 'verified_ack': ack})


def test_complete_workflow_and_restart(system, tmp_path):
    client, app = system
    assert all(e['is_demo'] and not e['confirmed'] for e in data(client.get('/api/profile'))['entries'])
    assert not data(client.get('/api/experiences'))
    t = task(client)
    doc = add_text(client, t['id'])
    candidates, run = analyze(client, app, t['id'])
    assert len(candidates) == 2
    for c in candidates:
        ev = c['evidence']
        assert doc['text'][ev['start']:ev['end']] == ev['quote']
        assert ev['normalized_hash'] == doc['normalized_hash']
    c = judged(client, candidates[0])
    comparison = data(client.post(f"/api/tasks/{t['id']}/compare", json={'candidate_ids': [c['id']]}))
    assert comparison['profiles'][0]['revision'] == 1
    proposal = draft(client, t['id'], [c])
    assert not data(client.get('/api/experiences'))
    saved = data(confirm(client, proposal))
    assert data(confirm(client, proposal))['id'] == saved['id']
    assert len(data(client.get('/api/experiences'))) == 1
    validation = {'context': '周一晚上，概率论小节', 'action': '闭卷解释两个概念', 'observation': '发现一个遗漏，但耗时增加',
                  'conclusion': 'uncertain', 'limitations': '一次尝试不足以确认'}
    data(client.post(f"/api/experiences/{saved['id']}/validations", json=validation))
    detail = data(client.get(f"/api/experiences/{saved['id']}"))
    assert detail['status'] == 'hypothesis' and len(detail['validations']) == 1
    assert data(client.get('/api/profile'))['revision'] == 1
    new_app = create_app(tmp_path, testing=True, start_worker=False, with_seed=True)
    with TestClient(new_app, headers={'X-Decisionbox-Client': 'local-web'}) as other:
        assert len(data(other.get(f"/api/experiences/{saved['id']}"))['validations']) == 1
        assert len(data(other.get('/api/tasks'))) == 2
        assert data(other.get('/api/profile'))['revision'] == 1
    events = data(client.get(f"/api/tasks/{t['id']}/history"))
    assert {'judgment_saved', 'experience_confirmed', 'validation_added'} <= {e['kind'] for e in events}


def test_idempotency_cancellation_and_rerun(system):
    client, app = system
    t = task(client); add_text(client, t['id'])
    payload = {'request_id': 'same-request-id'}
    first = data(client.post(f"/api/tasks/{t['id']}/runs", json=payload))
    assert data(client.post(f"/api/tasks/{t['id']}/runs", json=payload))['id'] == first['id']
    assert client.post(f"/api/tasks/{t['id']}/runs", json=payload | {'consent': True}).status_code == 409
    data(client.post(f"/api/runs/{first['id']}/cancel"))
    assert not app.state.runner.process_one()
    candidates, run = analyze(client, app, t['id'], 'second-request-id')
    candidate = judged(client, candidates[0])
    candidates2, run2 = analyze(client, app, t['id'], 'third-request-id')
    assert len(candidates2) == 4
    assert next(c for c in candidates2 if c['id'] == candidate['id'])['judgment']['reason']


def test_revision_checks_and_explicit_verified_ack(system):
    client, app = system
    t = task(client); add_text(client, t['id'])
    candidates, _ = analyze(client, app, t['id'])
    assert client.post(f"/api/tasks/{t['id']}/proposals", json={'candidate_ids': [candidates[0]['id']], 'title':'test','content':'test'}).status_code == 422
    candidate = judged(client, candidates[0])
    assert client.put(f"/api/candidates/{candidate['id']}/judgment", json={'expected_revision': 1, 'status':'useful'}).status_code == 409
    p = draft(client, t['id'], [candidate], 'verified')
    assert confirm(client, p).status_code == 422
    e = data(confirm(client, p, True))
    assert e['status'] == 'verified'
    p2 = draft(client, t['id'], [candidate])
    judged(client, candidate)
    assert confirm(client, p2).status_code == 409
    current = data(client.get('/api/profile'))
    entries = [{k:v for k,v in e.items() if k in ('id','category','content','scope','is_demo')} for e in current['entries']]
    data(client.put('/api/profile', json={'expected_revision': 1,'entries': entries}))
    assert client.put('/api/profile', json={'expected_revision': 1,'entries': entries}).status_code == 409
    candidate = data(client.get(f"/api/tasks/{t['id']}"))['candidates'][0]
    p3 = draft(client, t['id'], [candidate])
    data(client.put('/api/profile', json={'expected_revision': 2,'entries': entries}))
    assert confirm(client, p3).status_code == 409
    update = {'expected_revision':1,'title':'updated','content':'updated','conditions':'one week','status':'verified'}
    assert client.put(f"/api/experiences/{e['id']}", json=update).status_code == 422
    data(client.put(f"/api/experiences/{e['id']}", json=update | {'verified_ack':True}))
    assert client.put(f"/api/experiences/{e['id']}", json=update | {'verified_ack':True}).status_code == 409


def test_exact_evidence_validation_and_codepoints(system):
    client, app = system
    t=task(client); doc=add_text(client,t['id'])
    with app.state.database.connect() as db:
        snapshot=app.state.runner.snapshot(db,t['id'])
    output=local_extract(snapshot)
    valid=validate_output(output,snapshot)
    assert doc['text'][valid[0]['evidence']['start']:valid[0]['evidence']['end']]==valid[0]['quote']
    output['candidates'][0]['quote']='并不存在的引文'
    with pytest.raises(ValueError): validate_output(output,snapshot)
    output=local_extract(snapshot);output['candidates'][0]['segment_id']='foreign-id'
    with pytest.raises(ValueError): validate_output(output,snapshot)
    assert validate_output({'candidates':[]},snapshot)==[]
    normalized, segments=segments_from_pieces([{'text':'🧭abc\r\n\r\n第二段。','page':2}], 'id')
    assert segments[1]['start']==6 and normalized[6:]=='第二段。'


def test_cloud_consent_preview_and_secret_hygiene(system, monkeypatch):
    client, app=system
    t=task(client);add_text(client,t['id'])
    secret='test-api-key-NEVER-EXPORT'
    result=data(client.put('/api/settings',json={'mode':'api','api_base':'https://example.invalid/v1','model':'test-model','api_key':secret}))
    assert result['has_key'] and secret not in json.dumps(result)
    assert client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'cloud-no-consent'}).status_code==409
    p=data(client.get(f"/api/tasks/{t['id']}/analysis-preview"))
    add_text(client,t['id'])
    assert client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'cloud-stale-view','consent':True,'preview_digest':p['digest']}).status_code==409
    p=data(client.get(f"/api/tasks/{t['id']}/analysis-preview"))
    run=data(client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'cloud-allowed-id','consent':True,'preview_digest':p['digest']}))
    called=[]
    def fake(snapshot,key):
        called.append(key)
        return local_extract(snapshot)
    monkeypatch.setattr('backend.runner.api_extract',fake)
    assert app.state.runner.process_one()
    assert called==[secret]
    for path in ('/api/settings','/api/export',f"/api/tasks/{t['id']}"):
        assert secret not in client.get(path).text
    data(client.put('/api/settings',json={'mode':'local','clear_key':True}))
    assert not data(client.get('/api/settings'))['has_key']
    assert client.put('/api/settings',json={'api_base':'http://example.com/v1'}).status_code==422


def test_source_access_and_deletion(system):
    client, app=system
    t=task(client);doc=add_text(client,t['id'])
    assert client.get(f"/api/documents/{doc['id']}/download").content.decode() .startswith('🧭')
    assert (app.state.database.files/doc['id']).exists()
    data(client.delete(f"/api/documents/{doc['id']}"))
    assert not (app.state.database.files/doc['id']).exists()
    assert client.get(f"/api/documents/{doc['id']}").status_code==404
    doc=add_text(client,t['id']);candidates,_=analyze(client,app,t['id'])
    candidate=judged(client,candidates[0]);p=draft(client,t['id'],[candidate]);e=data(confirm(client,p))
    assert client.delete(f"/api/documents/{doc['id']}").status_code==409
    data(client.delete(f"/api/tasks/{t['id']}"))
    assert not (app.state.database.files/doc['id']).exists()
    assert data(client.get(f"/api/experiences/{e['id']}"))['candidates'][0]['evidence']['quote']
    assert client.get(f"/api/tasks/{t['id']}").status_code==404
    data(client.delete(f"/api/experiences/{e['id']}"))
    assert not data(client.get('/api/experiences'))


def test_cancellation_fences_late_results_and_atomic_claim(system,monkeypatch):
    client,app=system;t=task(client);add_text(client,t['id'])
    run=data(client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'cancel-during-processing'}))
    original=local_extract
    def late(snapshot):
        app.state.runner.cancel(run['id'])
        return original(snapshot)
    monkeypatch.setattr('backend.runner.local_extract',late)
    app.state.runner.process_one()
    assert not data(client.get(f"/api/tasks/{t['id']}"))['candidates']
    monkeypatch.setattr('backend.runner.local_extract',original)
    run=data(client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'claim-concurrently'}))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:app.state.runner.process_one(),range(2)))
    assert sum(results)==1
    assert len(data(client.get(f"/api/tasks/{t['id']}"))['candidates'])==2


def test_restart_recovery_never_retries_cloud(system):
    client,app=system;t=task(client);add_text(client,t['id'])
    local=data(client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'recover-local-id'}))
    with app.state.database.transaction() as db:
        db.execute("UPDATE runs SET state='running',attempt=1 WHERE id=?",(local['id'],))
    app.state.runner.recover()
    assert app.state.runner.process_one()
    run=data(client.get(f"/api/tasks/{t['id']}"))['runs'][0]
    assert run['state']=='succeeded' and run['attempt']==2
    with app.state.database.transaction() as db:
        row=db.execute('SELECT data FROM runs WHERE id=?',(local['id'],)).fetchone()
        value=decode(row[0]);value['mode']='api'
        db.execute("UPDATE runs SET state='running',data=? WHERE id=?",(encode(value),local['id']))
    app.state.runner.recover()
    assert data(client.get(f"/api/tasks/{t['id']}"))['runs'][0]['state']=='failed'
    assert not app.state.runner.process_one()


@pytest.mark.parametrize('headers',[
    {'X-Decisionbox-Client':''},
    {'Origin':'https://evil.example'},
    {'Host':'evil.example'},
])
def test_local_security(system,headers):
    client,_=system
    assert client.get('/api/tasks',headers=headers).status_code==403
    assert client.post('/api/tasks',headers=headers,json={'title':'a','question':'test'}).status_code==403


def test_file_upload_docx_and_validation_errors(system):
    client,_=system;t=task(client)
    file=io.BytesIO()
    with zipfile.ZipFile(file,'w') as z:
        z.writestr('[Content_Types].xml','<Types/>')
        z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>这是原创的测试文档，正文可以被可靠地提取和定位。</w:t></w:r></w:p></w:body></w:document>')
    doc=data(client.post(f"/api/tasks/{t['id']}/files",files={'file':('测试.docx',file.getvalue())}))
    assert '测试文档' in doc['text']
    assert client.post(f"/api/tasks/{t['id']}/files",files={'file':('bad.docx',b'broken')}).status_code==422
    assert client.post('/api/tasks',json={'title':'','question':'a'}).status_code==422
    assert client.post(f"/api/tasks/{t['id']}/texts",json={'title':'a','text':'  '}).status_code==422
    assert client.post(f"/api/tasks/{t['id']}/files",files={'file':('bad.txt',b'a'*(11*1024*1024))}).status_code==413


@pytest.mark.parametrize('name,content', [('bad.exe',b'x'),('bad.txt',b'MZ binary'),('bad.txt',b'\x00hello'),('bad.pdf',b'wrong'),('bad.txt',b'')])
def test_parser_rejects_unsupported_and_malformed(name,content):
    with pytest.raises(Exception): parse_file(content,name)


def test_parser_zip_traversal_and_limits():
    f=io.BytesIO()
    with zipfile.ZipFile(f,'w') as z:
        z.writestr('../escape','data')
    with pytest.raises(ValueError): parse(f.getvalue(),'bad.docx')
    with pytest.raises(ValueError): parse(('字'*120001).encode(),'large.txt')
    assert parse('中文内容'.encode('gb18030'),'test.txt')['pieces'][0]['text']=='中文内容'


def make_pdf(blank=False, encrypted=False, pages=1):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    writer=PdfWriter()
    for _ in range(pages):
        page=writer.add_blank_page(width=300,height=200)
        if not blank:
            font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
            page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
            stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 20 120 Td (Original paragraph for parser testing.) Tj ET')
            page[NameObject('/Contents')]=writer._add_object(stream)
    if encrypted: writer.encrypt('test-password')
    output=io.BytesIO();writer.write(output);return output.getvalue()


def test_pdf_parser_real_text_and_rejections():
    result=parse_file(make_pdf(),'original.pdf')
    assert 'Original paragraph' in result['pieces'][0]['text']
    assert result['pieces'][0]['page']==1 and result['warnings']
    for content in (make_pdf(blank=True),make_pdf(encrypted=True),make_pdf(pages=41)):
        with pytest.raises(Exception): parse_file(content,'unsupported.pdf')


def test_background_worker_and_production_assets(tmp_path):
    app=create_app(tmp_path,testing=True,start_worker=True,with_seed=True)
    with TestClient(app,headers={'X-Decisionbox-Client':'local-web'}) as client:
        t=task(client);add_text(client,t['id'])
        data(client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'background-worker-test'}))
        for _ in range(100):
            detail=data(client.get(f"/api/tasks/{t['id']}"))
            if detail['runs'][0]['state']=='succeeded':break
            time.sleep(.02)
        assert len(detail['candidates'])==2
        response=client.get('/')
        assert response.status_code==200 and 'id="app"' in response.text
        assert response.headers['x-content-type-options']=='nosniff'
        assert "frame-ancestors 'none'" in response.headers['content-security-policy']
        assert 'id="app"' in client.get('/tasks/any').text
        assert 'id="app"' in client.get('/..%2F..%2FREADME.md').text
        assert 'NO CLAUDE EXCLUSION' in client.get('/UPSTREAM-LICENSE.txt').text


def test_total_api_input_budget_and_archived_proposal(system):
    client,app=system;t=task(client);add_text(client,t['id'])
    candidates,_=analyze(client,app,t['id']);c=judged(client,candidates[0])
    p=draft(client,t['id'],[c]);e=data(confirm(client,p))
    data(client.delete(f"/api/experiences/{e['id']}"))
    assert confirm(client,p).status_code==409
    data(client.post(f"/api/tasks/{t['id']}/texts",json={'title':'很长的资料','text':'a'*60001}))
    data(client.put('/api/settings',json={'mode':'api','model':'test','api_key':'test-key'}))
    preview=data(client.get(f"/api/tasks/{t['id']}/analysis-preview"))
    assert preview['payload_characters']>60000
    assert client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'too-large-api-request','consent':True,'preview_digest':preview['digest']}).status_code==422


@pytest.mark.parametrize('bad_url',['https://[broken','https://example.com:bad/v1','https://example.com:99999/v1','https://example.com/a\nb'])
def test_invalid_api_addresses_are_validation_errors(system,bad_url):
    client,_=system
    assert client.put('/api/settings',json={'api_base':bad_url}).status_code==422


def test_model_gateway_contract_and_no_retry(system,monkeypatch):
    import httpx
    client,app=system;t=task(client);add_text(client,t['id'])
    with app.state.database.connect() as db:
        snapshot=app.state.runner.snapshot(db,t['id'])
    snapshot['settings']={'api_base':'https://example.invalid/v1','model':'test','mode':'api'}
    original_client=httpx.Client
    requests=[]
    def handle(request):
        requests.append(request)
        payload=json.loads(request.content)
        assert payload['model']=='test' and payload['max_tokens']==6000
        assert request.headers['authorization']=='Bearer fake-key'
        assert 'fake-key' not in request.content.decode()
        return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(local_extract(snapshot))}}]})
    monkeypatch.setattr('backend.extraction.httpx.Client',lambda **kw:original_client(transport=httpx.MockTransport(handle),**kw))
    result=api_extract(snapshot,'fake-key')
    assert len(result['candidates'])==2 and len(requests)==1
    def failure(request):
        requests.append(request)
        return httpx.Response(503,text='private-provider-diagnostics fake-key')
    monkeypatch.setattr('backend.extraction.httpx.Client',lambda **kw:original_client(transport=httpx.MockTransport(failure),**kw))
    with pytest.raises(ValueError) as error: api_extract(snapshot,'fake-key')
    assert len(requests)==2 and 'fake-key' not in str(error.value)
    def malformed(request):
        return httpx.Response(200,json={'choices':[{'finish_reason':'length','message':{'content':'bad'}}]})
    monkeypatch.setattr('backend.extraction.httpx.Client',lambda **kw:original_client(transport=httpx.MockTransport(malformed),**kw))
    with pytest.raises(ValueError):api_extract(snapshot,'fake-key')


def test_empty_analysis_no_false_candidates_and_other_task_selection(system):
    client,app=system;t=task(client)
    assert client.post(f"/api/tasks/{t['id']}/runs",json={'request_id':'empty-no-documents'}).status_code==422
    data(client.post(f"/api/tasks/{t['id']}/texts",json={'title':'短文本','text':'标题'}))
    candidates,_=analyze(client,app,t['id'])
    assert candidates==[]
    other=task(client);add_text(client,other['id']);cs,_=analyze(client,app,other['id'],'other-task-analysis')
    assert client.post(f"/api/tasks/{t['id']}/compare",json={'candidate_ids':[cs[0]['id']]}).status_code==422
