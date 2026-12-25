"""独立解析进程，仅输出文本，限制格式、解压量、页数和正文长度。"""

import io
import json
import sys
import zipfile
from pathlib import PurePosixPath

MAX_TEXT = 120000


def parse(data, name):
    suffix = PurePosixPath(name.lower()).suffix
    warnings = []
    if suffix in {'.txt', '.md', '.csv'}:
        if data.startswith((b'MZ', b'\x7fELF', b'PK\x03\x04', b'%PDF')):
            raise ValueError('文件内容与文本扩展名不一致。')
        text = None
        encodings = ['utf-16'] if data.startswith((b'\xff\xfe', b'\xfe\xff')) else ['utf-8-sig', 'gb18030']
        for encoding in encodings:
            try:
                text = data.decode(encoding)
                break
            except UnicodeError:
                continue
        if text is None or '\x00' in text or sum(ord(c) < 32 and c not in '\n\r\t' for c in text) > 3:
            raise ValueError('文件不是可读取的文本，请使用 UTF-8、GB18030 或 UTF-16。')
        pieces = [{'text': text, 'page': None}]
    elif suffix == '.docx':
        from defusedxml import ElementTree
        try:
            archive = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ValueError('DOCX 文件损坏或格式不正确。') from None
        with archive:
            entries = archive.infolist()
            names = [item.filename for item in entries]
            if len(entries) > 1500 or len(names) != len(set(names)) or sum(i.file_size for i in entries) > 40 * 1024 * 1024:
                raise ValueError('文档解压量或目录项超过安全上限。')
            for item in entries:
                path = PurePosixPath(item.filename.replace('\\', '/'))
                if path.is_absolute() or '..' in path.parts or ':' in item.filename or item.flag_bits & 1:
                    raise ValueError('文档包含不安全路径或加密条目。')
                if item.file_size > 16 * 1024 * 1024 or item.file_size / max(1, item.compress_size) > 100:
                    raise ValueError('文档压缩比超过安全上限。')
            if 'word/document.xml' not in names or '[Content_Types].xml' not in names:
                raise ValueError('请上传真实的 DOCX 文档。')
            types = archive.read('[Content_Types].xml')
            if b'macroEnabled' in types or any('vbaProject' in name for name in names):
                raise ValueError('不支持含宏的 Office 文档。')
            root = ElementTree.fromstring(archive.read('word/document.xml'))
            ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
            paragraphs = []
            omitted = {'txbxContent', 'drawing', 'pict', 'object', 'del', 'textbox'}
            def texts(node):
                if node.tag.rsplit('}', 1)[-1] in omitted:
                    return ''
                if node.tag == ns + 't':
                    return node.text or ''
                if node.tag == ns + 'tab':
                    return '\t'
                if node.tag == ns + 'br':
                    return '\n'
                return ''.join(texts(child) for child in node)
            def collect(node):
                if node.tag.rsplit('}', 1)[-1] in omitted:
                    return
                if node.tag == ns + 'p':
                    paragraphs.append(texts(node))
                    return
                for child in node:
                    collect(child)
            collect(root)
            pieces = [{'text': '\n\n'.join(p for p in paragraphs if p.strip()), 'page': None}]
            warnings = ['DOCX 已解析主文档段落和表格文字，不包括页眉页脚、批注、脚注、图片文字、文本框和嵌入对象。']
    elif suffix == '.pdf':
        from pypdf import PdfReader
        if not data.startswith(b'%PDF'):
            raise ValueError('文件内容与 PDF 扩展名不一致。')
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError('请提供未加密的 PDF。')
        if len(reader.pages) > 40:
            raise ValueError('基础版最多处理 40 页 PDF，请拆分后导入。')
        pieces = [{'text': page.extract_text() or '', 'page': i + 1} for i, page in enumerate(reader.pages)]
        if any(len(p['text'].strip()) < 10 for p in pieces):
            raise ValueError('PDF 包含无法可靠提取文字的页面，基础版尚未提供 OCR，请粘贴文字或上传 DOCX。')
        warnings = ['PDF 逐页提取文字，不保证多栏、表格及复杂排版的阅读顺序，请核对原文件。']
    else:
        raise ValueError('基础版支持 TXT、Markdown、CSV、DOCX 和文字型 PDF，暂不支持其他格式。')
    for piece in pieces:
        piece['text'] = piece['text'].replace('\r\n', '\n').replace('\r', '\n').strip()
    if sum(len(p['text']) for p in pieces) > MAX_TEXT:
        raise ValueError('正文超过 12 万字的基础版上限，请拆分资料后导入。')
    if not any(p['text'] for p in pieces):
        raise ValueError('没有提取到可读取正文。')
    return {'pieces': pieces, 'warnings': warnings, 'parser_version': 'basic-1'}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.platform != 'win32':
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    try:
        name = json.loads(sys.stdin.buffer.readline(4096))
        data = sys.stdin.buffer.read(10 * 1024 * 1024 + 1)
        if not data or len(data) > 10 * 1024 * 1024:
            raise ValueError('文件不能为空，大小不能超过 10 MB。')
        result = parse(data, name)
        print(json.dumps({'result': result}, ensure_ascii=False))
    except Exception as exc:
        message = str(exc) if isinstance(exc, ValueError) else '文档损坏或暂时无法解析，请检查格式。'
        print(json.dumps({'error': message}, ensure_ascii=False))


if __name__ == '__main__':
    main()
