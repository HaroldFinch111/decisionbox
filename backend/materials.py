"""原文件私有保存和稳定的规范化原文片段。"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from fastapi import HTTPException
from .db import encode, event, identifier, now


def parse_file(data: bytes, name: str):
    if not data or len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, '文件不能为空，大小不能超过 10 MB。')
    try:
        process = subprocess.run(
            [sys.executable, '-I', str(Path(__file__).with_name('parser_worker.py'))],
            input=json.dumps(name).encode() + b'\n' + data, capture_output=True, timeout=22,
            env={'PATH': os.defpath, 'PYTHONIOENCODING': 'utf-8', 'SYSTEMROOT': os.environ.get('SYSTEMROOT', '')},
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
        )
        value = json.loads(process.stdout)
        if 'error' in value:
            raise HTTPException(422, value['error'])
        return value['result']
    except (subprocess.TimeoutExpired, ValueError, KeyError):
        raise HTTPException(422, '解析超时或结果不可用，请拆分文档后重试。') from None


def segments_from_pieces(pieces, document_id):
    segments, normalized = [], ''
    for piece in pieces:
        text = piece['text'].replace('\r\n', '\n').replace('\r', '\n').strip()
        if not text:
            continue
        for match in re.finditer(r'[^\n]+(?:\n(?!\n)[^\n]+)*', text):
            paragraph = match.group().strip()
            # 较长段落按长度分段，所有位置均对应规范化文本中的 Unicode 码点。
            for offset in range(0, len(paragraph), 1000):
                chunk = paragraph[offset:offset + 1000]
                if normalized:
                    normalized += '\n\n'
                start = len(normalized)
                normalized += chunk
                segments.append({'id': f'{document_id}:{len(segments) + 1}', 'ordinal': len(segments) + 1,
                                 'page': piece.get('page'), 'text': chunk, 'start': start, 'end': len(normalized)})
    if len(segments) > 400:
        raise HTTPException(422, '段落数量超过 400，请拆分资料后导入。')
    if len(normalized) > 120000:
        raise HTTPException(422, '规范化正文超过 12 万字符，请拆分资料后导入。')
    return normalized, segments


def store_document(database, task_id, title, pieces, original, filename, source='', warnings=None):
    doc_id = identifier()
    normalized, segments = segments_from_pieces(pieces, doc_id)
    if not segments:
        raise HTTPException(422, '资料正文不能为空。')
    filename = re.sub(r'[\x00-\x1f]', '', filename.replace('\\', '/').split('/')[-1])[:160] or '资料.txt'
    data = {'id': doc_id, 'task_id': task_id, 'title': title, 'source': source, 'filename': filename,
            'kind': Path(filename).suffix.lstrip('.') or 'txt', 'size': len(original),
            'hash': hashlib.sha256(original).hexdigest(), 'normalized_hash': hashlib.sha256(normalized.encode()).hexdigest(),
            'text': normalized, 'segments': segments, 'parser_version': 'basic-1', 'created_at': now(),
            'coverage': {'complete': True, 'characters': len(normalized), 'segments': len(segments)},
            'warnings': warnings or []}
    path = database.files / doc_id
    path.write_bytes(original)
    try:
        with database.transaction() as db:
            if not db.execute('SELECT 1 FROM tasks WHERE id=?', (task_id,)).fetchone():
                raise HTTPException(404, '审阅任务不存在。')
            if db.execute('SELECT count(*) FROM documents WHERE task_id=?', (task_id,)).fetchone()[0] >= 10:
                raise HTTPException(422, '一个任务最多导入 10 份资料。')
            db.execute('INSERT INTO documents VALUES(?,?,?)', (doc_id, task_id, encode(data)))
            db.execute('UPDATE tasks SET updated_at=? WHERE id=?', (now(), task_id))
            event(db, task_id, 'document_added', title=title, document_id=doc_id)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return data
