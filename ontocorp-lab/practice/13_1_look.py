# 13.2 규정 DOCX의 구조 살펴보기: 문단의 스타일과 앞부분, 표의 개수를 출력합니다.
from docx import Document

doc = Document('data/docs/OntoCorp_출장내부규정.docx')
for p in doc.paragraphs[:16]:
    if p.text.strip():
        print(f'[{p.style.name}] {p.text.strip()[:38]}')
print('문단 수:', len(doc.paragraphs), '/ 표 수:', len(doc.tables))
