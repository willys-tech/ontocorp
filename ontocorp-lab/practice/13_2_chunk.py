# 13.3 규정 DOCX를 검색 단위(chunk)로 구조화해 workspace/rag/chunks.json에 저장합니다.
import hashlib
import json
import re
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

SRC = Path('data/docs/OntoCorp_출장내부규정.docx')
OUT = Path('workspace/rag/chunks.json')

doc = Document(SRC)
doc_hash = hashlib.sha256(SRC.read_bytes()).hexdigest()   # 원문 파일의 지문
chapter, section = '', '문서 머리'                         # 지금 읽고 있는 장과 조
chunks = []


def add(text):
    """본문 한 덩어리를 출처 정보와 함께 검색 단위로 추가합니다."""
    text = text.strip()
    if not text:
        return
    label = section if chapter == section else f'{chapter} {section}'.strip()
    chunks.append({
        'id': hashlib.sha256(f'{label}\n{text}'.encode()).hexdigest(),
        'source': SRC.name,
        'section': label,
        'text': text,
        'document_hash': doc_hash,
        'effective_date': '미확인',
        'version': '학습용 규정 식별자 PL-01 v1',
    })


for el in doc.element.body:                               # 문단과 표를 문서 순서대로 읽기
    if el.tag.endswith('}p'):
        t = Paragraph(el, doc).text.strip()
        if not t:
            continue
        if re.match(r'^제\d+장', t) or t == '부칙' or t.startswith('별표 '):
            chapter = section = t                         # 장·부칙·별표 제목은 기억만
            continue
        if re.match(r'^제\d+조(?:\s|$)', t):
            section = t                                   # 조 제목도 기억만
            continue
        add(t)                                            # 항·본문 문단 → 검색 단위
    elif el.tag.endswith('}tbl'):
        for i, row in enumerate(Table(el, doc).rows):
            if i == 0:
                continue                                  # 표의 머리행은 건너뜀
            add(' | '.join(c.text.strip().replace('\n', ' / ') for c in row.cells))

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding='utf-8')
print('검색 단위:', len(chunks))
print('원문 해시:', doc_hash[:16], '...')
sample = next(c for c in chunks if '제10조' in c['section'])
print('예시:', sample['section'], '|', sample['text'][:40], '...')
